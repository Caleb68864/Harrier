"""People-search adapter — consent-gated headless-browser scrape (SS-04).

The SS-04 spike (``docs/ss04-spike-evidence.md``) found both candidate free
sites (truepeoplesearch / fastpeoplesearch) sit behind a Cloudflare 403
challenge that headless Playwright does not bypass. So this adapter is built to
**degrade honestly**:

  * ``consent=False`` (default) → ``status="blocked"``, a ``blocked`` Finding
    explaining consent is required, and **no network call at all**.
  * ``consent=True`` → attempt the scrape; on 403 / CAPTCHA / Cloudflare
    challenge (the expected case today) → a ``blocked`` Finding whose ``reason``
    is the manual step (open in a real browser). It never raises, never
    fabricates a scraped record.

Rate-limited with jitter to avoid hammering the host IP. Playwright is imported
lazily so a missing browser degrades to ``unavailable`` rather than crashing.
"""

from __future__ import annotations

import random
import re
import time
from typing import Optional
from urllib.parse import quote, urlencode

from harrier.adapters import log_outcome
from harrier.schema import Finding

TOOL = "people_search"

# Default free target chosen by the spike. Both known free sites are Cloudflare-
# gated; this is the one whose challenge we detect and surface a manual step for.
DEFAULT_SITE = "truepeoplesearch.com"

_UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
       "(KHTML, like Gecko) Chrome/120.0 Safari/537.36")

# Decided by agent 2026-11-21 (roadmap O24): look for an anti-bot wall, not
# for the word "cloudflare". A page served through Cloudflare (cdnjs, the
# insights beacon, a "Protected by Cloudflare" footer) or carrying a reCAPTCHA
# form is not a challenge. Markers of the interstitial itself go anywhere in
# the page; generic words only count in the <title>, where an interstitial
# puts them and a results page does not.
_CHALLENGE_MARKERS = (
    "/cdn-cgi/challenge-platform/",  # Cloudflare challenge scripts
    "_cf_chl_opt", "cf-chl-", "cf-error-details",
    "challenge-error-text", "cf-browser-verification",
    "unusual traffic",  # Google-style "unusual traffic from your network"
)
_TITLE_MARKERS = ("just a moment", "attention required", "access denied",
                  "captcha", "are you a robot", "security check",
                  "verify you are human", "checking your browser")
_TITLE_RE = re.compile(r"<title[^>]*>(.*?)</title>", re.I | re.S)

# Minimum seconds between real requests, plus jitter, to stay polite.
_MIN_INTERVAL = 3.0
_JITTER = 2.0


def _manual_step(name: str, site: str) -> str:
    return (
        f"Blocked by {site} (anti-bot / Cloudflare 403). Manual step: open "
        f"https://www.{site}/ in a real browser, search '{name}', and read the "
        f"record by hand. Automated free scraping is not available for this "
        f"site (see docs/ss04-spike-evidence.md)."
    )


def _blocked_finding(name: str, site: str, reason: Optional[str] = None) -> Finding:
    return Finding(
        selector=name,
        source_tool=TOOL,
        url=f"https://www.{site}/",
        value=None,
        exists=None,
        confidence="low",
        tier="blocked",
        reason=reason or _manual_step(name, site),
        raw={"site": site},
    )


def _looks_blocked(status: Optional[int], html: str) -> bool:
    if status is not None and status >= 400:
        return True
    low = (html or "").lower()
    if any(m in low for m in _CHALLENGE_MARKERS):
        return True
    title = _TITLE_RE.search(low)
    return bool(title) and any(m in title.group(1) for m in _TITLE_MARKERS)


@log_outcome
def run(
    name: str,
    city_or_state: Optional[str] = None,
    consent: bool = False,
    site: str = DEFAULT_SITE,
    _sleep: bool = True,
) -> dict:
    """Look up a person on a free people-search site (consent-gated).

    Returns ``{"findings": [Finding...], "status": str}``. Never raises.

    With ``consent=False`` no network call is made and the result is
    ``blocked``. With ``consent=True`` the scrape is attempted; the expected
    outcome today is a ``blocked`` Finding carrying a manual step.

    There is no ``age`` filter: nothing would use it (the query is name +
    city/state, and results aren't parsed yet), so accepting it misled the
    calling agent (roadmap O8).
    """
    name = (name or "").strip()
    if not name:
        return {"findings": [], "status": "error"}

    if not consent:
        # Consent gate: refuse, emit a blocked Finding, make NO network call.
        return {
            "findings": [
                _blocked_finding(
                    name,
                    site,
                    reason="consent=False: scrape tier refused. Pass "
                    "consent=True to attempt the (ToS-sensitive) lookup.",
                )
            ],
            "status": "blocked",
        }

    # consent=True → attempt the real fetch.
    try:
        from playwright.sync_api import sync_playwright
    except Exception:  # noqa: BLE001 — browser lib absent
        return {
            "findings": [
                _blocked_finding(
                    name, site,
                    reason="playwright/chromium unavailable; install to attempt "
                    "the scrape, or perform the lookup manually.",
                )
            ],
            "status": "unavailable",
        }

    # Politeness: rate-limit + jitter before any real request.
    if _sleep:
        time.sleep(_MIN_INTERVAL + random.random() * _JITTER)

    status_code, html = _fetch(sync_playwright, name, city_or_state, site)

    if status_code == "ERROR":
        # On ERROR, _fetch puts the exception summary in the html slot.
        detail = f" ({html})" if html else ""
        return {
            "findings": [
                _blocked_finding(
                    name, site,
                    reason=f"browser error during fetch{detail}; perform the "
                    "lookup manually (see docs/ss04-spike-evidence.md).",
                )
            ],
            "status": "unavailable",
        }

    if _looks_blocked(status_code if isinstance(status_code, int) else None, html):
        # Expected path per the spike: 403 / Cloudflare challenge.
        return {"findings": [_blocked_finding(name, site)], "status": "blocked"}

    # Unblocked path (not observed in the spike): parse records.
    findings = _parse(html, name, site)
    return {"findings": findings, "status": "ok" if findings else "empty"}


def _fetch(sync_playwright, name, city_or_state, site):
    """Perform the headless fetch. Returns (status_code|'ERROR', html)."""
    params = {"name": name}
    if city_or_state:
        params["citystatezip"] = city_or_state
    # Real URL-encoding (quote_via=quote keeps spaces as %20 as before) so a
    # name/city containing &, #, + or non-ASCII can't break the query string.
    url = f"https://www.{site}/results?" + urlencode(params, quote_via=quote)

    # Inside a person_sweep job, never navigate past the job's own deadline:
    # the runner can't kill this thread, so the browser must stop by itself.
    from harrier.runner import job_remaining
    nav_ms = int(job_remaining(30) * 1000)
    if nav_ms <= 0:
        return "ERROR", "runner job budget exhausted before the fetch"

    def _do():
        with sync_playwright() as p:
            browser = p.chromium.launch(headless=True)
            ctx = browser.new_context(user_agent=_UA)
            page = ctx.new_page()
            try:
                resp = page.goto(url, timeout=nav_ms, wait_until="domcontentloaded")
                status = resp.status if resp else None
                html = page.content()
            finally:
                browser.close()
            return status, html

    try:
        # Offload off any running asyncio loop — Playwright's sync API refuses to
        # run inside one, which would otherwise disable the scrape in the server.
        from harrier.runner import run_in_thread
        return run_in_thread(_do)
    except Exception as exc:  # noqa: BLE001
        msg = str(exc).strip().splitlines()[0][:200] if str(exc).strip() else ""
        msg = re.sub(r"https?://\S+", "<url>", msg)  # the URL carries name and city
        return "ERROR", f"{type(exc).__name__}: {msg}" if msg else type(exc).__name__


def _parse(html: str, name: str, site: str) -> list[Finding]:
    """Parse a successful results page. Placeholder — site is Cloudflare-gated,
    so this path is not exercised today; kept minimal and honest."""
    # If we ever get an unblocked page, emit a single scrape-tier Finding
    # pointing at it; structured extraction is deferred until a site is
    # actually reachable.
    return [
        Finding(
            selector=name,
            source_tool=TOOL,
            url=f"https://www.{site}/",
            value="results page reachable",
            exists=None,
            confidence="low",
            tier="scrape",
            raw={"site": site, "html_len": len(html or "")},
        )
    ]


def _result_reason(res: dict) -> str | None:
    """Top-level reason for the MCP payload (parity with the other tools)."""
    if res.get("status") == "error":
        return "empty name"
    for f in res.get("findings") or []:
        if f.reason:
            return f.reason
    return None


def register(app) -> None:
    """Register the `people_search` MCP tool."""

    @app.tool(name="people_search")
    def people_search(
        name: str,
        city_or_state: str | None = None,
        consent: bool = False,
    ) -> dict:
        """Look up a person on a free people-search site (consent-gated scrape)."""
        res = run(name, city_or_state=city_or_state, consent=consent)
        return {
            "status": res["status"],
            "count": len(res["findings"]),
            "findings": [f.model_dump() for f in res["findings"]],
            "reason": _result_reason(res),
        }
