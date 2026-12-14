# Spec 13 - domain_harvest rejects non-hostnames (O39)

Task: L13
Depends: none
Verify: tests/test_hardening_1214_domain.py tests/test_harvester_real.py tests/test_adapters.py
Requires: tests/test_hardening_1214_domain.py

Allowed files: `src/harrier/adapters/domain.py`, `tests/test_hardening_1214_domain.py` (new).
Read first: `_validate_domain` and `run` in `src/harrier/adapters/domain.py`.

`_validate_domain` only requires a dot after `validate_selector`. Tighten it, keeping its
behaviour of lower-casing and returning the domain, and raising `SelectorError` with a clear
message (`not a valid domain: ...`). Accept only: total length <= 253 after dropping one
optional trailing dot (which is stripped from the returned value); at least two labels; each
label 1-63 chars of ASCII letters, digits or hyphens, not starting or ending with a hyphen;
final label not all digits (this rejects IPv4 literals like `10.0.0.1`). Reject empty labels
(`a..b`), and IPv6 (colons are already rejected). Internationalised names must be given in
punycode (`xn--`), which already satisfies the rule.
Tests (call `domain.run` with fakes; no theHarvester run: make sure rejection happens before
the binary lookup, and for accepted inputs monkeypatch `binary_available` to False so the result
is `unavailable`, not a run):
1. rejected with status `error`: `10.0.0.1`, `a..b.test`, `-x.example.test`, `x-.example.test`,
   `localhost`, `a.123`, a 64-char label, a 254-char name.
2. accepted (status `unavailable` when binary missing): `home.example.test`, `EXAMPLE.test`,
   `xn--bcher-kva.example.test`, `home.example.test.` (trailing dot).
3. `_validate_domain("EXAMPLE.test.")` returns `"example.test"`.
Out of scope: sources validation, the harvester run, other adapters.
