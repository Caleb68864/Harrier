# Harrier roadmap: hardening backlog

Started in the 2026-11-09 hardening pass (branch `harden/2026-11-09`).
C24-C31 were originally completed on branch `harden/open-backlog`; C32-C33
followed on `harden/o1c-render-pinning`. Both batches have since merged, as
recorded below. **Owner decision 2026-11-22:** track this roadmap in git;
`.gitignore` exempts `docs/ROADMAP.md` while keeping other internal docs ignored.
As of 2026-11-21, C24-C36 are all merged into `main` (PRs #1-#5). C37-C44 merged as PRs #6 and #7 (`main` d6ceae9). C45-C49 merged as PR #8 (`main` b859d3f). C50-C51 merged as PR #9 (`main` 8d78ce6). C52-C56 merged as PR #10 (`main` 8e1be58). C57-C61 merged as PR #11 (`main` 8a8ebd8), verified 2026-11-22.
Each item lists the file(s) involved and whether it is open or closed. Constraints for every
item: free public sources only, and the server collects without judging.
Adjudication stays with the analyst and the `/osint` skill.

## Closed (2026-11-09)

| # | Item | Files | Commit |
|---|------|-------|--------|
| C1 | Malformed tool/API output (list payloads, int/dict fields, empty `nameForms`) raised out of adapters | `adapters/court.py`, `adapters/genealogy.py`, `adapters/domain.py`, `adapters/phone.py`, `adapters/__init__.py` (`as_text`) | 8504187 |
| C2 | Non-zero tool exits reported as `ok` with zero findings (a silent false negative) | `adapters/username.py`, `adapters/domain.py`, `adapters/phone.py`, `adapters/__init__.py` (`exit_failure_reason`) | 6f3dd9d |
| C3 | `person_sweep` `sources[]` dropped the cause of failure (bare `error`) | `sweep.py` (`_reason`, `_merge_sources`) | 92579d3 |
| C4 | `email_recon` swallowed holehe/socialscan failures and returned `ok` | `adapters/email.py` | d7ea243 |
| C5 | verify sent `file://` and other non-http URLs to the Playwright render fallback; non-2xx statuses were classified as reachable pages | `verify.py` | 94e49c9 |
| C6 | Argument injection: a selector with a leading `-` (e.g. `--output=x`) reached sherlock/maigret/theHarvester as an option | `adapters/__init__.py` (`validate_selector`) | 301e523 |
| C7 | `investigate(max_rounds)` was unbounded; `generate_candidates(max=0)` returned one item | `investigate.py`, `candidates.py` | c4b454c |
| C8 | Assessor link searched for the literal "None county..."; OpenCorporates jurisdiction was built from full state names | `assist.py` | 287e5a9 |
| C9 | `build_graph(findings=...)` raised on one malformed dict; GraphML could contain XML-illegal control characters | `graph.py` (`parse_findings`, `_xml_escape`) | d6e5e70 |
| C10 | No diagnostics logging (stderr) for degraded sweep jobs | `sweep.py` (`_log_degraded`) | dea1925 |
| C11 | Caller timeouts were not validated (<=0 gave a fake "timed out"; no upper bound) | `adapters/__init__.py` (`clamp_timeout`), `adapters/court.py`, `adapters/genealogy.py` | 6c79c90 |
| C12 | CourtListener failures were reported as "HTTP 0" with no next step | `adapters/court.py` | 979dc17 |
| C13 | Uncapped caller `max_concurrency` (politeness); unknown `engine` silently fell back to sherlock | `runner.py`, `adapters/username.py` | ab91e9f |
| C14 | people_search lost Playwright error detail; MCP payload had no `reason` | `adapters/people_search.py` | b233ac2 |
| C15 (was O4) | holehe rate-limited sites (`rateLimit: True`) were dropped like genuine negatives | `adapters/email.py` | f0199b9 |
| C16 (was O5) | `person_sweep`/`investigate` said they never raise but didn't enforce it | `sweep.py`, `investigate.py` | 0511494 |
| C17 (was O14) | Cypher export split statements on newlines; NaN weights emitted as `nan` | `graph.py` | bc96b8e |
| C18 (was O15) | Case-sensitive spouse-surname comparison in FamilySearch query | `adapters/genealogy.py` | 52c85c5 |
| C19 (was O7) | Unknown `depth` silently ran the quick budget; now returns `warnings[]` | `sweep.py` | 16d643e |
| C20 (was O12) | No MCP-boundary tests; added network-free tool-level tests via `create_app()` | `tests/test_mcp_boundary.py` | 7ca77b1 |
| C21 (was O9) | `username_sweep` wrapper defaulted to 30s (adapter: 60s) and hid `engine`/`sites` | `adapters/username.py` | 1fe25df |
| C22 (was O3) | theHarvester ran with `-b all` (includes API-key and paid modules); now pinned to a free, keyless `FREE_SOURCES` allowlist, and other values are refused | `adapters/domain.py` | d766d12 |
| C23 (was O1) | SSRF: verify fetched and rendered loopback, private, link-local and metadata hosts, and followed redirects unchecked. Resolved addresses must all be public; every redirect hop and every Playwright request is re-checked | `verify.py` | 4e94de7 |

| C24 (was O1b) | DNS-rebinding race: verify resolved, checked, then let http.client resolve again. `_fetch` now follows redirects itself and on every hop connects to the address it checked (pinned HTTP/HTTPS connections; Host/SNI keep the hostname). The render pins its main host with `--host-resolver-rules` | `verify.py` | eb4615e (branch `harden/open-backlog`) |
| C25 (was O2) | Runner timeouts only abandoned the await. Each job carries a deadline + cancel flag (contextvar); `run_subprocess` kills the tool's process group on timeout/cancel; people_search navigation and holehe cap their timeouts to the job budget | `runner.py`, `adapters/__init__.py`, `adapters/people_search.py`, `adapters/email.py` | 61cef1d (branch `harden/open-backlog`) |
| C26 (was O6) | Redirected/deleted profiles counted as reachable. A 2xx that ends at the site root is `false_positive`; one that ends elsewhere without the handle is `unverifiable` (`redirected`, `final_url`), with no render retry | `verify.py` | c477daa (branch `harden/open-backlog`) |
| C27 (was O8) | `court_search(state)` and `people_search(age)` were ignored. Both removed: CourtListener filters by court id, not state; people_search has nothing to filter | `adapters/court.py`, `adapters/people_search.py`, `investigate.py` | 3e936c2 (branch `harden/open-backlog`) |
| C28 (was O10) | PhoneInfoga JSON branch was dead: at v2.11.0 (latest release) `scan` has no output flag and always prints console text (`cmd/scan.go`, `lib/output`). Now parses the console format, one finding per scanner, scanner errors in `reason` | `adapters/phone.py` | aba5540 (branch `harden/open-backlog`) |
| C29 (was O11) | Adapters didn't log. `log_outcome` on every adapter `run()` logs degraded outcomes to `harrier.adapters.<name>` (no selectors; `blocked` not logged) | `adapters/*.py` | 83b6abc (branch `harden/open-backlog`) |
| C30 (was O13) | sherlock+maigret (and holehe+socialscan) agreement earned `high`. Confidence now needs two evidence families | `correlate.py` | f22ef18 (branch `harden/open-backlog`) |
| C31 (was O16) | FastPeopleSearch slug built from raw text. Names/city slugged, state mapped to its 2-letter code; unmappable location omitted | `assist.py` | 8b510e5 (branch `harden/open-backlog`) |
| C32 (was O1c) | Render path was check-then-resolve for every host but the page's own (`_route_guard` checked, then `route.continue_` let Chromium resolve again). `_RenderRouter` now serves every request with a pinned fetch + `route.fulfill` (one checked lookup per host per render; redirects followed in the router hop by hop, the main document's chain before navigating). Chromium is launched with no network of its own: `MAP * ~NOTFOUND`, a closed loopback port as proxy with `<-loopback>`, no non-proxied WebRTC UDP, service workers blocked, WebSockets closed. README documents that verify ignores `HTTP(S)_PROXY`. Residual risk: see O1d | `verify.py`, `tests/test_render_pinning.py`, `tests/test_ssrf.py`, `README.md` | 6a818f9, c77eb89, 6343a1a (branch `harden/o1c-render-pinning`) |
| C33 (was O18) | README badge/Testing said 92 tests. Hard-coded count removed (badge says `pytest`; Testing points at `uv run pytest -q`) | `README.md` | 6343a1a (branch `harden/o1c-render-pinning`) |
| C34 (was O3b) | `FREE_SOURCES` checked against theHarvester 4.11.1 (GitHub release; PyPI has only a stale 0.0.1). `anubis` and `threatminer` no longer exist there, and one unknown name makes theHarvester reject the whole `-b` list ("Invalid source", exit 1), so they were dropped. The remaining six (certspotter, crtsh, hackertarget, otx, rapiddns, urlscan) are supported and keyless (hackertarget's key is optional). `HARVESTER_VERSION_CHECKED` and `test_free_sources_pinned_to_checked_harvester_version` pin the list; README notes the checked version. Done 2026-11-16 on `chore/o3b-free-sources`, merged as PR #4 | `adapters/domain.py`, `tests/test_free_sources.py`, `README.md` | 0de45cd |
| C35 | More keyless sources, checked in theHarvester 4.11.1 source (`discovery/*.py`, `__main__.py` dispatch, `api-keys.yaml`). Added (keyless, third-party dataset only): commoncrawl (Common Crawl CDX, 3 fixed 2023-24 indexes -> hostnames), robtex (freeapi passive DNS -> hostnames + A IPs), subdomaincenter (api.subdomain.center -> subdomains), thc (ip.thc.org -> hostnames), threatcrowd (domain report -> subdomains + IPs; called over plain http, so the target crosses the wire unencrypted), waybackarchive (Wayback CDX -> hostnames). Excluded: shodanInternetDB (keyless, but resolves the target via `getaddrinfo` before querying InternetDB, so not a pure third-party lookup; its mixed-case name also wouldn't pass `_validate_sources`' lowercasing). `FREE_SOURCES` 6 -> 12; pinning test updated (later 11, then 10: C50). Not run against a live domain. Done 2026-11-16 on `feat/more-free-sources`. Later in the same PR (#5, merged as bdb3f72), 27db66d dropped threatcrowd (plain http, may be dead; owner excluded it) and raised `HARVEST_TIMEOUT` to 120 s, so `FREE_SOURCES` is 11. | `adapters/domain.py`, `tests/test_free_sources.py` | 7c4582a, 27db66d |
| C36 (was O19) | `test_timed_out_subprocess_and_its_children_are_killed` flaked (~3/20): a budget-capped subprocess deadline raised `subprocess.TimeoutExpired`, so the sweep said "error" not "timeout". `run_jobs` maps a `TimeoutExpired` raised after the job deadline to `TimeoutError` (original as `__cause__`); a tool's own shorter timeout keeps its type. Flake 4/40 -> 0/100. Merged as PR #3 | `runner.py`, `tests/test_runner.py` | 2bf7fd8 |
| C37 (was O17) | PhoneInfoga parser not run against a real binary. Ran the v2.11.0 GitHub release (`phoneinfoga_Linux_x86_64.tar.gz`, sha256 matched the release checksums, `PhoneInfoga 2.11.0-5f6156f`) on fictional +12025550100, a French number (ovh scanner), a bogus `NUMVERIFY_API_KEY` (error block) and `12345`. Exit 0 in all; stdout piped has no ANSI; nesting is one tab per level. The parser handled all four, but flattened every nested block: googlesearch's 45 dorks under five categories became one `URL` list. Nested fields now stay under their `Header:` (values always lists). `PHONEINFOGA_VERSION_CHECKED = "2.11.0"`; tests use the captured output; README notes the version. Done 2026-11-21 on `fix/o17-phoneinfoga-real-output` (not pushed). The two things it turned up became O20 and O21 (C38, C39) | `adapters/phone.py`, `tests/test_phoneinfoga_real.py`, `tests/test_exit_codes.py`, `README.md` | b260b63 (PR #6/#7) |
| C38 (was O20) | ovh's `Found: false` (number not in OVH Telecom's ranges) was reported as a finding. A scanner result with `Found: false` is now dropped; if only negatives came back the status is `empty`. Checked against `lib/remote/ovh_scanner.go` at v2.11.0 and a real run | `adapters/phone.py`, `tests/test_phoneinfoga_real.py` | 4fd85ab (PR #6/#7) |
| C39 (was O21) | PhoneInfoga skips numverify and googlecse silently when their keys are unset (`DryRun` fails, logged at debug only). A keyed scanner absent from both the results and the error block is now named in `reason` with the env vars it needs (`NUMVERIFY_API_KEY`; `GOOGLECSE_CX` and `GOOGLE_API_KEY`); status stays `ok`, like other adapters' missing-key notes. Detected from the output, not Harrier's env, since PhoneInfoga also reads `.env`. A keyless run now logs one INFO line per call. README lists the vars | `adapters/phone.py`, `tests/test_phoneinfoga_real.py`, `tests/test_hardening.py`, `README.md` | 4fd85ab (PR #6/#7) |
| C40 | Graph: a phone became nodes named after scanner values ("US", carrier) rather than the number. PhoneInfoga findings now place their selector (one number, one node) | `graph.py`, `tests/test_bughunt_2026_11_21.py` | 5ad0488 (PR #6/#7) |
| C41 | Graph: people_search's blocked finding carries the site home page as `url`, so it became a `lead` node despite the comment saying blocked findings are skipped (the old test fixture used `url=None`). Blocked findings are now skipped | `graph.py` | 5ad0488 (PR #6/#7) |
| C42 | Graph: a profile verify proved dead (`exists=False`, `false_positive`) was still drawn as `has_account`. Disproved findings are skipped | `graph.py` | 5ad0488 (PR #6/#7) |
| C43 | CourtListener refuses anonymous API calls (checked 2026-11-21: v4 search 401, v3 403). Without a token the reason said "check COURTLISTENER_TOKEN"; it now says a token is required. Docstring/README no longer say anonymous works | `adapters/court.py`, `README.md` | 5ad0488 (PR #6/#7) |
| C44 | `investigate` dropped every source status (the sweep's `sources[]` and the court call's status and reason): a failed source vanished silently. It now returns `sources[]` (last round's sweep plus `courtlistener`), in the MCP payload too, and runs the court query once rather than every round | `investigate.py` | 5ad0488 (PR #6/#7) |
| C45 (was O27) | theHarvester not run for real. Ran 4.11.1 (GitHub tag tarball, scratch venv; `pip` from source) exactly as the adapter does (`-d kernel.org -b <11 FREE_SOURCES> -f report`): exit 0, every source searched with no error. Report keys: `asns, cmd, hosts, interesting_urls, ips, shodan` (`emails` is left out when empty, per `__main__.py`). Defect: without `-r`, `hosts` mixes bare hostnames with `host:address` pairs (IPv4/IPv6/CNAME), so Harrier made 450 host findings for 299 hosts, some valued `host:1.2.3.4`. Now one finding per host, addresses in `raw["addresses"]` (split on the first colon). Run times 83, >120 (adapter timed out), 139 and 100 s: see O28 | `adapters/domain.py`, `tests/test_harvester_real.py`, `README.md` | 05c03f1 (PR #8) |
| C46 | Driving the real stdio server with an MCP client: `person_sweep("")` ran the people_search job and `investigate("")` also queried CourtListener; both returned manual-assist links searching for an empty string. Blank names are refused up front (`error: "empty name"`, no jobs, no links); `manual_assist_links("")` returns `[]` | `sweep.py`, `investigate.py`, `assist.py`, `tests/test_blank_name.py` | 057e26a (PR #8) |
| C47 | `build_graph` without findings runs `person_sweep` but dropped its `error` and `sources[]`, so a failed collection looked like an empty graph. Payload now has both | `graph.py`, `tests/test_blank_name.py` | 057e26a (PR #8) |
| C48 | A NaN/inf `distinctiveness` on a caller-supplied finding reached the GraphML as `nan` (not an xsd:double; Java readers reject it) and the JSON graph as NaN (not JSON). Edge weight falls back to the confidence weight; the node attr is dropped (Cypher was already fixed in C17) | `graph.py`, `tests/test_graph.py` | 057e26a (PR #8) |
| C49 | `harrier-mcp` ignored argv: `--help`/`--version` started the stdio server and waited on stdin; unknown flags were accepted. Now argparse: `--help`/`--version` exit 0, anything else exits 2, no args starts the server | `server.py`, `tests/test_cli.py` | d148d42 (PR #8) |
| C50 (was O28) | theHarvester overran its 120 s budget about half the time (runs of 83, >120, 139, 100 s), and a timeout returns nothing. Cause: commoncrawl, 109 s alone for 0 hosts (Common Crawl's index answered 504). Owner chose to drop it rather than raise the budget. `FREE_SOURCES` 11 -> 10; budget stays 120 s. Re-run for real via the adapter (theHarvester 4.11.1, 10 sources): kernel.org 86 s and 58 s, python.org 78 s, all `ok` | `adapters/domain.py`, `tests/test_free_sources.py` | 8eaa55a (PR #9) |
| C51 (was O29) | theHarvester's `ips`, `asns` and `interesting_urls` were dropped. Owner: make them findings. Each is now a low-confidence `theHarvester` finding (`raw.type` = `ip`/`asn`/`url`); junk entries skipped, duplicates collapsed. The URL is in `value` only, not `Finding.url`, so verify never fetches the target's own pages. Graph: node types `ip`/`asn`/`url` with `uses_ip`/`in_asn`/`has_url` (before, an IP would have been drawn as an email); Cypher labels `IPAddress`/`ASN`/`URL` | `adapters/domain.py`, `graph.py`, `tests/test_harvester_real.py` | 8eaa55a (PR #9) |
| C52 (was O23) | Decided by agent 2026-11-21 (owner may revisit): with no `COURTLISTENER_TOKEN`, `court_search` makes no request (every anonymous call is refused) and returns `unavailable` with the reason and the manual_assist pointer. Why: the request can only fail. `HARRIER_COURT_ANONYMOUS=1` restores the old try-anyway behaviour; README lists it | `adapters/court.py`, `tests/test_agent_decisions.py` | ac33bb9 (PR #10) |
| C53 (was O24) | Decided by agent 2026-11-21 (owner may revisit): block detection looks for the interstitial (`/cdn-cgi/challenge-platform/`, `_cf_chl_opt`, `cf-error-details`, ...) anywhere, and generic words ("just a moment", "captcha", "access denied", ...) only in `<title>`; 4xx/5xx still blocked. Why: a page served via Cloudflare or with a reCAPTCHA form is not a challenge. Untested against a live site (both still walled) | `adapters/people_search.py` | b0ce476 (PR #10) |
| C54 (was O25) | Decided by agent 2026-11-21 (owner may revisit): `sites` of `None`, `[]` or only blanks means `DEFAULT_SITES`; names are stripped; there is no "all sites" option. Why: the full ~400-site sweep takes about a minute and times out under fan-out, so an empty list should not silently select it | `adapters/username.py` | cd7b939 (PR #10) |
| C55 (was O32) | **Owner confirmed 2026-11-22** (original agent decision 2026-11-21): a tool's own timeout (sherlock, maigret, theHarvester, PhoneInfoga) is `status="timeout"`, not `unavailable`. Why: one word for "ran out of time", the one the sweep already used | `adapters/username.py`, `domain.py`, `phone.py`, `adapters/__init__.py` | 4bf9ded (PR #10) |
| C56 (was O22) | Decided by agent 2026-11-21 (owner may revisit): PhoneInfoga's googlesearch links are `next_steps` ("Search by hand (PhoneInfoga googlesearch, <category>): <url>"), not a finding. `AdapterResult.next_steps`; `phone_lookup`, `person_sweep` and `investigate` pass them on (investigate after its own capped manual/verify steps). Why: the scanner makes no request, so nothing was observed. `HARRIER_PHONE_DORKS_AS_FINDINGS=1` restores the finding | `adapters/phone.py`, `adapters/__init__.py`, `sweep.py`, `investigate.py`, `README.md` | c3bcbd7 (PR #10) |
| C57 (was O26) | Decided by agent 2026-11-21 (owner may revisit): a duplicate is the same tool and the same selector, in both `correlate` and `investigate._dedup`. Why: two emails both registered on one site (holehe value = site name) are two findings; agreement grouping, so confidence, is unchanged | `correlate.py`, `investigate.py`, `tests/test_agent_decisions_2.py` | f858f13 (branch, unpushed) |
| C58 (was O30) | Decided by agent 2026-11-21 (owner may revisit): theHarvester runs with HOME set to a directory inside the run's temp dir. 4.11.1 has no config-dir option and, via `expanduser`, writes `~/.theHarvester/` and a scan history of every domain searched (`~/.local/share/theHarvester/stash.sqlite`). Why: leave no config or search trail in the user's home; keyless sources need no keys file. `HARRIER_HARVESTER_HOME=<dir>` uses and keeps that dir. `run_subprocess` gains `env`. Real run (python.org): ok, 195 findings, 44 s, nothing created in the real home | `adapters/domain.py`, `adapters/__init__.py`, `README.md` | 1503708 (branch, unpushed) |
| C59 (was O31) | Decided by agent 2026-11-21 (owner may revisit): `generate_candidates` keeps the bare list for valid input (backward compatible); bad input (no name, `max` < 1) is a tool error with the reason; `detailed=True` returns `{status, count, candidates, reason}`. Why: an empty list reached the agent as no content and no reason. Checked over the real stdio server | `candidates.py` | 0c7835e (branch, unpushed) |
| C60 | Render failures were silent: on this host Harrier's Playwright wanted `chromium_headless_shell-1228` (not installed), every render raised "Executable doesn't exist", `_render_page` returned None and findings stayed `unverifiable` with no hint. Now `RenderUnavailable` (cause logged at WARNING), `raw.verify.render_error`, a reason note, and a `render_failed` stat. A refused URL still returns None | `verify.py`, `tests/test_render_unavailable.py` | 2cba959 (branch, unpushed) |
| C61 (O1d, partly) | The hostile-DNS render test ran only against the system Chromium, but production launches Playwright's default headless shell. It now runs against every build present, including Playwright's default launch exactly as production does: passes on Arch Chromium 156 and Chrome Headless Shell 149 (Playwright v1228, installed here). A real render of github.com/torvalds worked but printed an asyncio CancelledError traceback (a request in the router at close); `ctx.unroute_all(behavior="ignoreErrors")` before close fixes it | `verify.py`, `tests/test_render_pinning.py`, `README.md` | 01e61ee (branch, unpushed) |

## Open

### High

None.

### Medium

- **O34. No test CI.** No `.github/workflows`; the 260-test suite ran only on the owner's machine. Fix: `.github/workflows/test.yml` runs `uv sync --frozen` and `pytest` on push to main and on PRs. Browser-dependent render tests skip cleanly when no Chromium is installed. Status: **done** (PR below, this branch `agent/1214-ci`).

### O35-O40 landed via PR #14 (2026-12-21, reviewed by Claude, 292 tests pass; spec run logs removed)

O36 note: output cap kills the tool and returns truncated output with a marker in stderr instead of raising `OutputTooLarge` (decided by agent, owner may revisit).

Done in PR #14: O41 (sweep's degraded-job log redacts the sweep's selectors) and O42 (redaction covers repr-escaped, URL-quoted and normalized phone forms, `redact_selectors`). Open: the repr-escape/normalized forms are only matched for the selectors the call knows about.

### Old checkpoint (2026-12-14, superseded)

- Done and merged: PR #12 (test CI, O34), PR #13 (findings O35-O40, docs only).
- O35-O40 implemented by Luna (specs 10-13, `project/specs/`), NOT merged. Pushed as WIP on
  branch `agent/1214-hardening` (commits `35d9506` code+tests, `4ef5759` spec queue files),
  draft PR. Worktree `/home/caleb/Projects/Harrier-wt-1214` is fully committed.
- Spec states: 10 (O35, O36, O40) done, verified by runner, audit UNCLEAN (a pass was in
  progress when stopped); 11 (O37) done, audit not run; 12 (O38) done, audit not run;
  13 (O39) done, audit CLEAN. Full suite on the WIP: 292 passed.
- Implementation note: spec 10 caps subprocess output by killing the tool and returning a
  truncated result with a cap marker in stderr, not an `OutputTooLarge` exception (O36's
  text says exception).
- Resume needs Codex: owner paused it on 2026-12-14. When allowed:
  `python3 /home/caleb/Projects/codex-luna/run_specs.py --repo /home/caleb/Projects/Harrier-wt-1214 --audit 5`,
  read `reports/NN.audit.md`, rerun `uv run --frozen pytest -q`, mark the PR ready, merge on
  green CI, mark O35-O40 done with the PR number, remove the worktree.

### Hardening review, 2026-12-14 (all open; none needs an owner decision)

- **O35. Selectors reach the logs.** `log_outcome` (`adapters/__init__.py`) logs
  the adapter's `reason`, but the validation errors quote the selector (`not a
  valid phone number: '+1555...'`, same for email, domain, username) and
  `exit_failure_reason` quotes a tool's stderr tail, which echoes the selector.
  The docstring promises "selectors are not logged". Confirmed with fakes: a
  bad phone/email logs the full value at WARNING to stderr. Fix: in the
  wrapper, replace every occurrence of the call's selector (first positional
  arg or `selector`/`name`/`first`/`last`/`email` kwarg, when a string) in the
  logged reason with `<selector>`; the returned `reason` is unchanged.
- **O36. Subprocess output is unbounded.** `_run_killable` uses
  `communicate()`, so a runaway tool (or a hostile page echoed by one) can fill
  memory before the timeout. Fix: read stdout/stderr through bounded reader
  threads (cap 5 MB each, constant `MAX_OUTPUT_BYTES`); on exceeding the cap
  kill the process group and raise a new `OutputTooLarge(Exception)` that the
  adapters already degrade on via their generic handlers (map it to
  `status="error"`, reason "output too large").
- **O37. Decompression bomb in the render path.** `verify._decode_body` calls
  `zlib.decompress` with no limit; the 5 MB wire cap (`_RENDER_MAX_BODY`) does
  not bound the inflated size. Fix: `zlib.decompressobj` with `max_length`
  `_RENDER_MAX_BODY`; return `None` (body dropped, as for br/zstd) when the
  output would exceed it.
- **O38. `person_sweep` harvests the email provider's domain.** With
  `email="x@gmail.com"` it runs theHarvester against `gmail.com` (two minutes
  of requests, nothing about the person). Decided by agent (owner may
  revisit): skip the `domain` job when the email's domain is a well-known
  public mail provider (a small constant set: gmail.com, googlemail.com,
  outlook.com, hotmail.com, live.com, msn.com, yahoo.com, ymail.com, aol.com,
  icloud.com, me.com, proton.me, protonmail.com, gmx.com, mail.com,
  zoho.com) and add a `warnings` entry saying why. `sweep.py`.
- **O39. `domain_harvest` accepts non-domains.** `_validate_domain` only needs
  a dot, so IP literals (`10.0.0.1`), `a..b` and `-x.com`-style labels pass
  to theHarvester. Decided by agent: require a hostname (labels of letters,
  digits and inner hyphens, 1-63 chars, final label not all digits), reject IP
  literals and empty labels, with a clear error. `adapters/domain.py`.
- **O40. Harrier credentials leak to child tools.** `run_subprocess(env=None)`
  inherits the whole environment, so sherlock, maigret, theHarvester and
  PhoneInfoga receive `COURTLISTENER_TOKEN` and `FAMILYSEARCH_ACCESS_TOKEN`,
  which only Harrier's own HTTP adapters use. Fix: always drop those two names
  from the environment passed to children (whether `env` is None or given).
  PhoneInfoga's own keys are untouched.

### Needs an owner decision

None (O22-O26 and O30-O32 were decided by the agent on 2026-11-21 under the owner's standing order; see C52-C59).

### Blocked (needs credentials or an account)

- **O33. Paths only checked without credentials.** Never run for real with a
  key/token: PhoneInfoga numverify (seen only as an auth error) and
  googlecse; CourtListener search with `COURTLISTENER_TOKEN` (anonymous
  401/403 confirmed); FamilySearch with `FAMILYSEARCH_ACCESS_TOKEN`. Each
  parser is unit-tested against the documented response shape only. Needs the
  owner to supply free accounts.

### Low

- **O1d. Render residual risk after C32 (accepted for now).** The guarantee
  rests on two layers: Playwright routing (every page request is fulfilled
  by Harrier) and Chromium honouring `--host-resolver-rules=MAP * ~NOTFOUND`
  and the dead `--proxy-server` for anything routing can't see (Chromium's
  own background traffic, DNS prefetch/preconnect, WebRTC). The second layer
  is tested against Arch's Chromium 156 and Playwright 1.61's default headless
  shell (Chrome Headless Shell 149), the browser production launches (C61); a
  Chromium that ignored those flags would leave unrouted traffic free to
  resolve and connect. The test simulates hostile DNS through Chromium's
  resolver rules, not a real DNS server. Render fidelity costs: images,
  media and fonts not fetched; WebSockets closed; service workers blocked;
  HTTP/1.1 only; TLS by Python's default context, not Chromium's; br/zstd
  bodies dropped (identity is requested); cookies set on intermediate
  redirect hops dropped; a sub-frame or in-page navigation that redirects
  keeps its pre-redirect URL as its base; requests are serialised, capped at
  150 per render and 5 MB per response. Still no proxy support (a proxy
  resolves names itself, which would undo the check). `src/harrier/verify.py`
  (`_RenderRouter`, `_render_page`). Status: open (low; revisit if renders
  come back incomplete).


## Owner confirmations — routine recommendations, 2026-11-22

The owner delegated straightforward recommendations for bulk confirmation.
Keep the existing behavior for the items below; this confirms the design choice,
not completion of any outstanding hardware or live-service verification.
Original decision entries remain historical records.

- **Confirmed:** O22: PhoneInfoga Google dorks become "Search by hand" next_steps.
- **Confirmed:** O23: no CourtListener request without a token.
- **Confirmed:** O24: narrower challenge-page detection.
- **Confirmed:** O26: a duplicate means the same tool and the same selector.
- **Confirmed:** O30: theHarvester runs with a private HOME.
- **Confirmed:** O25: an empty sites list means the default set.
- **Confirmed:** O31: `generate_candidates` errors on bad input.

O24 live-site verification and the O1d residual-risk decision remain open.

### 2026-12-21 CI hygiene (Decided by agent, owner may revisit)
- CI skips draft PRs (`ready_for_review` trigger, job `if`, concurrency group) so WIP pushes send no failure emails.
- `tests/test_render_pinning.py::test_real_chromium_never_connects_on_its_own` failed on the runner only (empty `#loc`): the render slept a fixed 1500 ms after `domcontentloaded`. `verify._render_page` now waits (bounded, 4 s) for network idle first. Reproduced as a timing race; not reproducible locally.
- **O43 (open, fix unproven, blocks PR #14 merge):** the real-Chromium render test failed on the runner in about 4 of 6 PR runs (also on a branch with main's source), always the first-launched `with-proxy-killswitch` variant, rendered `#loc` empty. Diagnostics (PR #17/#18, closed): 15 isolated runs, 12 warm full runs and 22 cold unfixed matrix jobs all passed, so the flake was never reproduced. Defect found by reading the code: `_render_page` started the router's fetch budget before `chromium.launch()`, so a slow cold launch could leave no budget and every sub-resource was refused (script never ran). Fixed (budget starts after launch; test `tests/test_render_launch_budget.py` fails without it). Whether this is the runner failure is unproven; next step is mark #14 ready once and watch the real job.

### 2026-12-28 blitz review of PR #14 and O43
- **O43 still unproven.** Tried to reproduce under load: the real-Chromium render test pinned to one core with six busy loops, 5 runs on current code and 8 runs on the pre-fix `verify.py` (8a8ebd8): 13 of 13 passed. CPU starvation does not reproduce the runner failure, so the budget-after-launch fix remains justified by reading only. Not chased further in CI (no experiment PRs).
- Independent review of #14 (fresh reviewer, read-only). Fixed with tests that fail on the old code: `run_subprocess` exception path joined its pipe readers with no timeout (an escaped grandchild hung the timeout); sweep degraded-job log did not redact the email's domain or the city; "render unavailable" log carried the profile URL (username).
- Confirmed, not fixed (low): render budget restarts after launch so worst case is about prefetch + launch + a full budget; `networkidle` wait is swallowed by a fake without that method so no test exercises it; substring redaction over-redacts short selectors ("Tim" in "timed out"); redaction misses tool-normalised forms (trailing dot, national phone formats); public-mail list lacks pm.me, gmx, web.de, yahoo.co.uk and similar; `-signal.SIGKILL` is not Windows-safe; no overall cap on bytes fed to Chromium per render (5 MB x 150).

### 2026-12-28 round two (Decided by agent, owner may revisit)
- **Reader threads** (`run_subprocess`): readers poll with a stop flag and never kill; after the bounded join they are stopped and the pipes closed, so nothing outlives a timed-out call and no late kill can hit a reaped PID.
- **Render byte cap**: `_RENDER_MAX_TOTAL` = 25,000,000 bytes handed to Chromium per render across all responses (5 MB per response and 150 requests were already capped). A response that would exceed what is left is refused, not truncated.
- **Fetch budget after launch**: now `timeout` minus what the main-document prefetch spent, floored at `timeout / 2`. Launch time is still not charged (O43 cold-launch fix intact).
- **Redaction**: forms of 4 characters or fewer match whole tokens only ("Tim" no longer eats "timed out" or `<selector>`); longer forms still match as substrings. A domain given with a trailing dot is also redacted without it; phone numbers also redact national shapes (`5550100100`, `(555) 010-0100`, dashed, dotted, spaced, `+1 ...`).
- **Public mail list**: added pm.me, protonmail.ch, gmx.net, gmx.de, web.de, yahoo.co.uk, hotmail.co.uk, fastmail.com.
- Windows `-signal.SIGKILL`: left; the project does not claim Windows support.
