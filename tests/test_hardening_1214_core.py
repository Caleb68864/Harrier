from __future__ import annotations

import logging
import os
import subprocess
import sys
import time

import pytest

from harrier import adapters
from harrier.adapters import log_outcome


def test_log_outcome_redacts_positional_selector_and_preserves_result(caplog):
    @log_outcome
    def fake(selector):
        return adapters.AdapterResult(status="error", tool="fake",
                                      reason=f"bad selector {selector}")

    with caplog.at_level(logging.WARNING):
        result = fake("Alex Example")
    assert "Alex Example" not in caplog.text
    assert "bad selector <selector>" in caplog.text
    assert "Alex Example" in result.reason


def test_log_outcome_redacts_kwarg_selector(caplog):
    @log_outcome
    def fake(*, selector):
        return adapters.AdapterResult(status="error", tool="fake",
                                      reason=f"bad {selector}")

    with caplog.at_level(logging.WARNING):
        fake(selector="fake-selector")
    assert "bad <selector>" in caplog.text
    assert "fake-selector" not in caplog.text


def test_log_outcome_redacts_selector_from_info_log(caplog):
    @log_outcome
    def fake(selector):
        return adapters.AdapterResult(status="ok", tool="fake",
                                      reason=f"partial result for {selector}")

    with caplog.at_level(logging.INFO):
        fake("fake-selector")
    assert "partial result for <selector>" in caplog.text
    assert "fake-selector" not in caplog.text


def test_log_outcome_leaves_reason_without_selector_and_ignores_nonstrings(caplog):
    @log_outcome
    def fake(selector, count):
        return adapters.AdapterResult(status="error", tool="fake", reason="tool failed")

    with caplog.at_level(logging.WARNING):
        result = fake(None, 4)
    assert "reason=tool failed" in caplog.text
    assert result.reason == "tool failed"


def test_phone_invalid_selector_is_redacted_from_log(caplog):
    from harrier.adapters import phone

    with caplog.at_level(logging.WARNING):
        result = phone.run("+15550100x")
    assert "+15550100x" not in caplog.text
    assert "<selector>" in caplog.text
    assert "+15550100x" in result.reason


def test_run_subprocess_caps_output(monkeypatch):
    monkeypatch.setattr(adapters, "MAX_OUTPUT_BYTES", 10_000)
    started = time.monotonic()
    proc = adapters.run_subprocess(
        [sys.executable, "-c", "import sys; sys.stdout.write('x'*200000); sys.stdout.flush()"],
        timeout=5,
    )
    assert time.monotonic() - started < 10
    assert len(proc.stdout) <= 10_000
    assert proc.stderr.rstrip().endswith("[harrier: output cap reached; process killed]")
    assert proc.returncode < 0


def test_run_subprocess_small_output_and_separate_streams():
    proc = adapters.run_subprocess(
        [sys.executable, "-c", "import sys; print('out'); print('err', file=sys.stderr)"]
    )
    assert proc.returncode == 0
    assert proc.stdout == "out\n"
    assert proc.stderr == "err\n"


def test_run_subprocess_timeout_still_raises():
    with pytest.raises(subprocess.TimeoutExpired):
        adapters.run_subprocess([sys.executable, "-c", "import time; time.sleep(30)"], timeout=1)


def test_run_subprocess_removes_harrier_secrets_from_inherited_and_explicit_env(monkeypatch):
    for key in adapters.HARRIER_SECRET_ENV:
        monkeypatch.setenv(key, "fake-secret")
    monkeypatch.setenv("HARRIER_TEST_VISIBLE", "1")
    code = "import os; print(sorted(k for k in os.environ if k in ('COURTLISTENER_TOKEN','FAMILYSEARCH_ACCESS_TOKEN','HARRIER_TEST_VISIBLE')))"
    inherited = adapters.run_subprocess([sys.executable, "-c", code])
    assert inherited.stdout.strip() == "['HARRIER_TEST_VISIBLE']"

    explicit = {"COURTLISTENER_TOKEN": "fake-secret", "HARRIER_TEST_VISIBLE": "1"}
    supplied = adapters.run_subprocess([sys.executable, "-c", code], env=explicit)
    assert supplied.stdout.strip() == "['HARRIER_TEST_VISIBLE']"
