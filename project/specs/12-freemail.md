# Spec 12 - person_sweep skips the domain harvest for public mail providers (O38)

Task: L12
Depends: none
Verify: tests/test_hardening_1214_sweep.py tests/test_sweep.py tests/test_investigate.py
Requires: tests/test_hardening_1214_sweep.py

Allowed files: `src/harrier/sweep.py`, `tests/test_hardening_1214_sweep.py` (new).
Read first: `_person_sweep` in `src/harrier/sweep.py` and how `tests/test_sweep.py` fakes the
adapters (follow that technique; no real tool runs).

In `_person_sweep`, an `email` makes a `domain` job for the part after `@`. Add a module
constant `PUBLIC_MAIL_DOMAINS` (frozenset: gmail.com, googlemail.com, outlook.com, hotmail.com,
live.com, msn.com, yahoo.com, ymail.com, aol.com, icloud.com, me.com, proton.me,
protonmail.com, gmx.com, mail.com, zoho.com). When the lower-cased, stripped domain is in it,
do not add the `domain` job and append to `warnings`:
`domain harvest skipped: <domain> is a public mail provider, not the person's own domain`.
The `email` job still runs. Other domains, and an email with no `@`, behave as before (an
email with no `@` still adds no domain job).
Tests (fake adapters via monkeypatch, `permute=False`, never real tools): 
1. `Alex@Example.test`-style own domain (`alex@home.example.test`) still creates a domain job.
2. `alex.example@gmail.com` and `x@GMAIL.COM` create no domain job, the email job still runs, the
   warning text is present.
3. no email: no warning.
Out of scope: investigate.py, adapters.
