# Spec 10 - adapter core: selector-free logs, bounded subprocess output, credential scrub

Task: L10
Depends: none
Verify: tests/test_hardening_1214_core.py tests/test_adapters.py tests/test_hardening.py tests/test_runner.py
Requires: tests/test_hardening_1214_core.py

Allowed files: `src/harrier/adapters/__init__.py`, `tests/test_hardening_1214_core.py` (new).
Read first: `src/harrier/adapters/__init__.py`, `tests/test_hardening.py`, `tests/test_runner.py`.

## A. Selectors out of logs (O35)
`log_outcome` logs the adapter `reason`, but reasons quote the selector (`not a valid phone
number: '+15550100x'`) or a tool's stderr tail. In `log_outcome`'s wrapper, find the call's
selector: the first positional arg if it is a `str`, else the first string among kwargs
`selector`, `name`, `email`, `first`. (For adapters whose run() takes several name-like args,
also redact the other `str` positional args and `last`.) Before logging, replace every
occurrence of each such string (stripped, length >= 3, case-insensitive) in the reason with
`<selector>`. The result object's own `reason` must stay unchanged. Apply it to both the WARNING
and the INFO log lines.
Example: `phone.run("+15550100x")` logs `reason=not a valid phone number: '<selector>'`.
Tests (use `caplog`, a fake adapter decorated with `log_outcome`, and one real
`phone.run("+15550100x")` which makes no subprocess call):
1. reason containing the selector is logged without it, and the returned reason still has it.
2. a kwarg selector is redacted too.
3. reason without the selector is logged unchanged.
4. non-str args (None, int) don't crash.

## B. Bounded subprocess output (O36)
`_run_killable` uses `communicate()`, which buffers without limit. Add module constant
`MAX_OUTPUT_BYTES = 5_000_000`. Read stdout and stderr in two daemon reader threads that stop
storing after the cap (keep draining so the child never blocks, discarding the rest; set a
shared flag when the cap was exceeded). When the flag is set, kill the process group
(`_kill_tree`), reap it, and return `CompletedProcess` with the (truncated) text, the real
returncode (it will be negative from the kill), and stderr ending with the line
`[harrier: output cap reached; process killed]`. Keep text decoding (`text=True` behaviour:
decode with `errors="replace"`), the timeout, the job-cancel kill, and the existing
`TimeoutExpired` behaviour exactly as they are. Keep the `Popen` call keyword arguments tests
may rely on (list args, shell=False, env, start_new_session).
Tests (real tiny subprocesses using `sys.executable -c`, no network): 
1. a child printing 200 KB under a monkeypatched `MAX_OUTPUT_BYTES = 10_000` returns <= 10_000
   chars of stdout and a stderr containing the cap marker, quickly (< 10 s).
2. a child printing a small string returns it unchanged and returncode 0.
3. a child that sleeps 30 s with timeout 1 still raises `subprocess.TimeoutExpired`.
4. stderr is captured separately from stdout.

## C. Harrier credentials not passed to children (O40)
In `run_subprocess`, build the child environment as: the given `env` if not None, else a copy of
`os.environ`; then remove the keys `COURTLISTENER_TOKEN` and `FAMILYSEARCH_ACCESS_TOKEN`. Pass
the result to `_run_killable` (so `env` is now never None there). Define the names as a module
tuple `HARRIER_SECRET_ENV`.
Tests: monkeypatch both vars into `os.environ`, run a child `python -c` that prints
`sorted(k for k in os.environ if k in (...))` and assert neither is visible, while an unrelated
fake var (`HARRIER_TEST_VISIBLE=1`) still is; also when an explicit `env` containing the secret
is passed, it is dropped.

Out of scope: any adapter module, `verify.py`, `sweep.py`.
