"""Read pytest output, write one pass/fail line for the render test."""
import os
import sys

variant, n, log = sys.argv[1], sys.argv[2], sys.argv[3]
text = open(log, errors="replace").read()
failed = [ln for ln in text.splitlines()
          if ln.startswith("FAILED") and "test_real_chromium_never_connects" in ln]
tail = text.strip().splitlines()[-1] if text.strip() else "(no output)"
status = "FAIL" if failed else "pass"
line = f"{variant} job {n}: real-chromium test {status} | {tail}"
print(line)
for ln in failed:
    print("   ", ln[:300])
summary = os.environ.get("GITHUB_STEP_SUMMARY")
if summary:
    with open(summary, "a") as fh:
        fh.write(line + "\n\n")
