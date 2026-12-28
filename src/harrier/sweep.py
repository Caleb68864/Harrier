"""`person_sweep` orchestrator (SS-05) — the integration seam.

Wires the whole pipeline: generate ranked candidates → fan them out across the
registered adapters under a concurrency cap → correlate for cross-source
confidence → return a merged, tier-tagged result plus a per-source status
report and the candidates used.

Graceful degradation is the contract: if every adapter is ``unavailable`` the
sweep returns an empty ``findings`` list with all ``sources[]`` marked
``unavailable`` — never an exception, never a silent-empty with no explanation.
"""

from __future__ import annotations

import asyncio
import logging
from typing import Any, Iterable

from harrier import assist
from harrier import candidates as candidates_mod
from harrier import tradecraft
from harrier.adapters import AdapterResult, redact_selectors
from harrier.adapters import domain as domain_mod
from harrier.adapters import email as email_mod
from harrier.adapters import people_search as people_mod
from harrier.adapters import phone as phone_mod
from harrier.adapters import username as username_mod
from harrier.correlate import correlate
from harrier.distinct import distinctiveness
from harrier.runner import run_jobs_sync
from harrier.schema import Finding
from harrier.verify import verify_findings

# Candidate budget per depth level (keeps the fan-out bounded).
_BUDGET = {"quick": 8, "deep": 25}
PUBLIC_MAIL_DOMAINS = frozenset({
    "gmail.com", "googlemail.com", "outlook.com", "hotmail.com", "live.com",
    "msn.com", "yahoo.com", "ymail.com", "aol.com", "icloud.com", "me.com",
    "proton.me", "protonmail.com", "gmx.com", "mail.com", "zoho.com",
    "pm.me", "protonmail.ch", "gmx.net", "gmx.de", "web.de", "yahoo.co.uk",
    "hotmail.co.uk", "fastmail.com",
})

# Username existence hits below this distinctiveness are generic noise (a common
# handle being "taken" is near-zero identity evidence) and are suppressed from
# findings — reported as a count so nothing vanishes silently.
_MIN_DISTINCTIVENESS = 0.5
_EXISTENCE_TOOLS = {"sherlock", "maigret"}


def _gate_by_distinctiveness(
    findings: list[Finding], anchor_surnames: list[str]
) -> tuple[list[Finding], int]:
    """Surface distinctive leads; suppress generic existence-only noise.

    Only single-source username *existence* hits are gated — cross-source
    ``high`` findings, blocked/manual items, and non-username findings pass
    through untouched. A distinctive existence hit is capped at ``medium`` (an
    unverified lead), never ``high``; that is reserved for corroboration.
    """
    kept: list[Finding] = []
    suppressed = 0
    for f in findings:
        # Always attach the distinctiveness prior to any existence-tool finding —
        # even a cross-source "high" one — so the identity signal is never lost.
        if f.source_tool in _EXISTENCE_TOOLS and f.selector:
            f.distinctiveness = round(distinctiveness(f.selector, anchor_surnames), 2)
        gate = (
            f.source_tool in _EXISTENCE_TOOLS
            and f.tier == "free"
            and f.confidence != "high"
        )
        if not gate:
            kept.append(f)
            continue
        d = f.distinctiveness if f.distinctiveness is not None else \
            distinctiveness(f.selector or "", anchor_surnames)
        if d < _MIN_DISTINCTIVENESS:
            suppressed += 1
            continue
        f.confidence = "medium" if d >= 0.6 else "low"
        kept.append(f)
    return kept, suppressed


def _split_name(name: str) -> tuple[str, str]:
    parts = (name or "").split()
    if not parts:
        return "", ""
    if len(parts) == 1:
        return parts[0], ""
    return parts[0], parts[-1]


def _normalize(tool: str, result: Any) -> tuple[str, str, list[Finding]]:
    """Coerce any adapter return into ``(tool, status, findings)``."""
    # A genuine timeout is honest degradation, not a code error — classify it as
    # such rather than lumping it in with "error" (nested-timeout misclassification).
    if isinstance(result, (asyncio.TimeoutError, TimeoutError)):
        return tool, "timeout", []
    if isinstance(result, Exception):
        return tool, "error", []
    if isinstance(result, AdapterResult):
        return tool, result.status, list(result)
    if isinstance(result, dict):  # people_search shape
        return tool, result.get("status", "unknown"), list(result.get("findings", []))
    if isinstance(result, (list, tuple)):
        return tool, "ok", list(result)
    return tool, "unknown", []


_MAX_REASONS_PER_TOOL = 3

# Stdio MCP: stdout is the protocol channel, so diagnostics go through logging
# (stderr) only — never print().
log = logging.getLogger("harrier.sweep")

_HEALTHY = {"ok", "empty", "blocked"}


def _log_degraded(rows: list[tuple[str, str, list[Finding]]],
                  reasons: list[str | None], selectors: Iterable[str] = ()) -> None:
    """Log one structured line per degraded job (tool, status, cause)."""
    for (tool, status, _), why in zip(rows, reasons):
        if status not in _HEALTHY:
            log.warning("sweep job degraded tool=%s status=%s reason=%s",
                        tool, status, redact_selectors(why, selectors) or "unspecified")


def _reason(result: Any) -> str | None:
    """Why a job degraded, in a form the calling agent can act on.

    Exceptions keep their type (``TimeoutError``, ``KeyError: 'x'``) instead of
    collapsing to a bare ``"error"``; adapter results pass their ``reason``.
    """
    if isinstance(result, (asyncio.TimeoutError, TimeoutError)):
        return "job exceeded the runner time budget"
    if isinstance(result, Exception):
        msg = str(result).strip()
        name = type(result).__name__
        return f"{name}: {msg[:300]}" if msg else name
    if isinstance(result, AdapterResult):
        return result.reason
    if isinstance(result, dict):
        r = result.get("reason")
        return r if isinstance(r, str) else None
    return None


def _merge_sources(rows: list[tuple[str, str, list[Finding]]],
                   reasons: list[str | None] | None = None) -> list[dict]:
    """Aggregate per-tool status + finding counts for the ``sources[]`` report.

    When ``reasons`` (parallel to ``rows``) is given, each tool entry gains a
    ``reasons`` list of up to a few distinct degradation causes, so the agent
    sees *why* a source came back empty/error/unavailable.
    """
    agg: dict[str, dict] = {}
    reasons = reasons or [None] * len(rows)
    for (tool, status, findings), why in zip(rows, reasons):
        entry = agg.setdefault(tool, {"tool": tool, "status": status, "count": 0})
        entry["count"] += len(findings)
        if why:
            bucket = entry.setdefault("reasons", [])
            if why not in bucket and len(bucket) < _MAX_REASONS_PER_TOOL:
                bucket.append(why)
        # Prefer a positive/informative status if any job for the tool got one.
        rank = {"ok": 3, "empty": 2, "blocked": 1}
        if rank.get(status, 0) > rank.get(entry["status"], 0):
            entry["status"] = status
    return list(agg.values())


def person_sweep(name: str, *args, **kwargs) -> dict:
    """Run a full multi-source sweep for a person (see :func:`_person_sweep`).

    Enforces the never-raises contract at the boundary: an unexpected exception
    in any stage (correlate / verify / tradecraft) returns a well-formed, empty
    result whose ``error`` and ``sources[]`` say what failed, instead of
    crashing the MCP tool call.
    """
    if not isinstance(name, str) or not name.strip():
        # Nothing to search for: don't run jobs or build links for "".
        return {"findings": [], "candidates": [], "suppressed": 0, "verify": None,
                "manual_assist": [], "warnings": [], "next_steps": [],
                "error": "empty name",
                "sources": [{"tool": "person_sweep", "status": "error",
                             "count": 0, "reasons": ["empty name"]}]}
    try:
        return _person_sweep(name, *args, **kwargs)
    except Exception as exc:  # noqa: BLE001 — boundary guard
        log.exception("person_sweep failed")
        why = _reason(exc)
        try:
            links = assist.manual_assist_links(
                name, city=kwargs.get("city"), state=kwargs.get("state"),
                maiden=kwargs.get("maiden"), married=kwargs.get("married"))
        except Exception:  # noqa: BLE001
            links = []
        return {
            "findings": [],
            "sources": [{"tool": "person_sweep", "status": "error", "count": 0,
                         "reasons": [why]}],
            "candidates": [],
            "suppressed": 0,
            "verify": None,
            "manual_assist": links,
            "next_steps": [],
            "error": f"person_sweep internal error: {why}",
        }


def _person_sweep(
    name: str,
    city: str | None = None,
    state: str | None = None,
    maiden: str | None = None,
    married: str | None = None,
    nicknames: list[str] | None = None,
    email: str | None = None,
    phone: str | None = None,
    permute: bool = True,
    depth: str = "quick",
    consent: bool = False,
    verify: bool = False,
    engine: str = "sherlock",
    max_concurrency: int = 5,
) -> dict:
    """Run a full multi-source sweep for a person.

    Returns ``{"findings": [Finding...], "sources": [{tool,status,count}...],
    "candidates": [str...]}``. Never raises.
    """
    nicknames = nicknames or []
    first, last = _split_name(name)
    warnings: list[str] = []
    if depth not in _BUDGET:
        warnings.append(f"unknown depth {depth!r}; used 'quick' "
                        f"(valid: {', '.join(sorted(_BUDGET))})")
    budget = _BUDGET.get(depth, _BUDGET["quick"])
    anchor_surnames = [s for s in (last, maiden, married) if s]

    # 1) Candidate permutations. Generate a generous pool, then rank by
    #    DISTINCTIVENESS and keep the top `budget` — so rare, identity-bearing
    #    maiden-name handles (amandawademan) are actually swept instead of being
    #    truncated behind common-shape handles (amanda.bennett) that the plain
    #    likelihood ordering puts first.
    cands: list[str] = []
    if permute and first and last:
        pool = candidates_mod.generate_candidates(
            first, last, maiden=maiden, married=married, nicknames=nicknames,
            max=max(budget * 3, 24),
        )
        pool.sort(key=lambda c: distinctiveness(c, anchor_surnames), reverse=True)
        cands = pool[:budget]

    # 2) Build the job list (tool, zero-arg callable).
    jobs: list[tuple[str, Any]] = []
    for c in cands:
        jobs.append(("username", (lambda c=c: username_mod.run(c, engine=engine))))
    if email:
        jobs.append(("email", (lambda: email_mod.run(email))))
        dom = email.split("@")[-1] if "@" in email else None
        if dom:
            normalized_dom = dom.strip().lower().rstrip(".")
            if normalized_dom in PUBLIC_MAIL_DOMAINS:
                warnings.append(
                    f"domain harvest skipped: {normalized_dom} is a public mail provider, "
                    "not the person's own domain"
                )
            else:
                jobs.append(("domain", (lambda d=dom: domain_mod.run(d))))
    if phone:
        jobs.append(("phone", (lambda: phone_mod.run(phone))))
    # People-search always participates (consent-gated inside the adapter).
    city_or_state = city or state
    jobs.append(
        ("people_search",
         (lambda: people_mod.run(name, city_or_state=city_or_state, consent=consent)))
    )

    # 3) Fan out under the concurrency cap + jitter. The runner's per-job budget
    #    must exceed each adapter's own timeout (username overall = 60s) so a
    #    completing tool isn't killed early and surfaced as a spurious error
    #    (username overall budget = 90s; domain harvest = 120s, so the runner
    #    allows 135s).
    raw = run_jobs_sync(jobs, max_concurrency=max_concurrency, timeout=135)
    rows = [_normalize(tool, result) for tool, result in raw]
    reasons = [_reason(result) for _, result in raw]
    _log_degraded(rows, reasons, [name, first, last, email, phone, maiden, married,
                                  city_or_state, email.split("@")[-1] if email and "@" in email else None,
                                  *nicknames, *cands])

    # 4) Merge + correlate.
    all_findings: list[Finding] = []
    for _, _, findings in rows:
        all_findings.extend(findings)
    correlated = correlate(all_findings)
    surfaced, suppressed = _gate_by_distinctiveness(correlated, anchor_surnames)

    # 5) Optional verification stage: fetch surfaced profiles and score them
    #    against the anchor — drops enumeration false positives (dead URLs),
    #    corroborates distinctive matches. Deterministic; the skill still adjudicates.
    verify_stats = None
    if verify:
        anchor = {
            "name": name, "first": first, "last": last,
            "maiden": maiden, "married": married, "city": city, "state": state,
        }
        surfaced, verify_stats = verify_findings(surfaced, anchor)

    # ICS 206-01: stamp a source ledger (url/time/method/hash) on every surfaced
    # finding, so each is citable and validatable rather than merely asserted.
    tradecraft.stamp_all(surfaced)

    sources = _merge_sources(rows, reasons)
    # Hand-work the adapters suggested (e.g. PhoneInfoga's Google searches).
    next_steps: list[str] = []
    for _, result in raw:
        for step in getattr(result, "next_steps", None) or []:
            if step not in next_steps:
                next_steps.append(step)

    return {
        "findings": surfaced,
        "sources": sources,
        "candidates": cands,
        "suppressed": suppressed,
        "verify": verify_stats,
        "warnings": warnings,
        "next_steps": next_steps,
        # Always hand back pre-filled links to the walled/gated free sources — the
        # honest replacement for the blocked people-search (Phase 4).
        "manual_assist": assist.manual_assist_links(
            name, city=city, state=state, maiden=maiden, married=married),
    }


def register(app) -> None:
    """Register the `person_sweep` MCP tool."""

    @app.tool(name="person_sweep")
    def person_sweep_tool(
        name: str,
        city: str | None = None,
        state: str | None = None,
        maiden: str | None = None,
        married: str | None = None,
        nicknames: list[str] | None = None,
        email: str | None = None,
        phone: str | None = None,
        permute: bool = True,
        depth: str = "quick",
        consent: bool = False,
        verify: bool = False,
        engine: str = "sherlock",
    ) -> dict:
        """Fan a person out across free OSINT sources; return tier-tagged findings."""
        res = person_sweep(
            name, city=city, state=state, maiden=maiden, married=married,
            nicknames=nicknames, email=email, phone=phone, permute=permute,
            depth=depth, consent=consent, verify=verify, engine=engine,
        )
        return {
            "findings": [f.model_dump() for f in res["findings"]],
            "sources": res["sources"],
            "candidates": res["candidates"],
            "suppressed": res["suppressed"],
            "verify": res["verify"],
            "manual_assist": res["manual_assist"],
            "error": res.get("error"),
            "warnings": res.get("warnings", []),
            "next_steps": res.get("next_steps", []),
        }
