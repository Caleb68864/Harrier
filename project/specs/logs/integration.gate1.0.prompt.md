# Standing rules for every Luna spec run

You implement exactly one spec (below the divider) in the Harrier repository (this working
directory), a Python OSINT MCP server. You run unattended; nobody can answer questions. When
something is ambiguous choose the smaller, safer reading and record the choice in your report.

## Hard limits
- Other agents edit this same directory on other specs. Edit/create only the paths under
  "Allowed files" plus your report `project/specs/reports/NN.md` (NN = your spec number; write a
  `## Result` section starting with `done` or `partial`). Never touch other files.
- Do not edit `docs/ROADMAP.md`, `README.md`, `pyproject.toml`, `uv.lock`, or `.github/`.
- No network access, no new dependencies, no git commands that write.
- Tests must use fakes only. Never run a real OSINT lookup (no sherlock/maigret/theHarvester/
  PhoneInfoga/holehe runs, no real people, domains, emails or phone numbers). Use obviously fake
  data: names like "Alex Example", domains ending `.example.test`, phone `+15550100`.
- Never weaken, skip, xfail or delete an existing test. If an existing test fails because of your
  change, fix your change (or, if the old behaviour is deliberately replaced by the spec, update
  only that assertion and say so in the report).
- Every fix needs a new test that FAILS on the old code. Put new tests in the file the spec names.
- Do not start work that belongs to another spec.

## Running tests
`uv run --frozen pytest <paths> -q --tb=short -p no:cacheprovider`. Run focused tests while
developing; run the complete suite once before finishing (take a baseline first; the suite is
about 260 tests and takes ~40 s).

## Style
Python >=3.11, `from __future__ import annotations`, match neighbouring code, small functions,
no speculative abstractions.


---

# Integration repair (no numbered spec)

No other agent is running. The complete test suite fails after several specs landed. Read `project/specs/README.md` (shared design) and the failing tests, find the real cause, and fix it with the smallest change. You may edit src/harrier/ and tests/test_hardening_1214_*.py. Do not weaken or delete tests. Do not edit project state files; write what you changed to `project/specs/reports/integration-gate1-0.md`.

```
........................................................................ [ 24%]
........................................................................ [ 49%]
....................................................................F... [ 74%]
........................................................................ [ 98%]
...                                                                      [100%]
=================================== FAILURES ===================================
_ test_real_chromium_never_connects_on_its_own[with-proxy-killswitch-local-chromium] _
tests/test_render_pinning.py:501: in test_real_chromium_never_connects_on_its_own
    assert "Lives in Springfield" in html
E   assert 'Lives in Springfield' in '<html><head><title>Alice Wademan</title><script src="http://cdn.example/app.js"></script></head><body><h1>Alice Wademan</h1><div id="loc"></div></body></html>'
=========================== short test summary info ============================
FAILED tests/test_render_pinning.py::test_real_chromium_never_connects_on_its_own[with-proxy-killswitch-local-chromium]
1 failed, 290 passed in 106.84s (0:01:46)
```
