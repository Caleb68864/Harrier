"""Spec 12 regressions for public email provider domain harvests."""

from __future__ import annotations

from harrier import sweep
from harrier.adapters import AdapterResult


def _capture_sweep(monkeypatch, email=None):
    calls = []

    def email_run(value):
        calls.append(("email", value))
        return AdapterResult(status="empty", tool="email")

    def domain_run(value):
        calls.append(("domain", value))
        return AdapterResult(status="empty", tool="domain")

    def people_run(*args, **kwargs):
        return {"findings": [], "status": "blocked"}

    def run_jobs(jobs, **kwargs):
        return [(tool, job()) for tool, job in jobs]

    monkeypatch.setattr(sweep.email_mod, "run", email_run)
    monkeypatch.setattr(sweep.domain_mod, "run", domain_run)
    monkeypatch.setattr(sweep.people_mod, "run", people_run)
    monkeypatch.setattr(sweep, "run_jobs_sync", run_jobs)
    result = sweep.person_sweep("Alex Example", email=email, permute=False)
    return result, calls


def test_own_email_domain_is_harvested(monkeypatch):
    result, calls = _capture_sweep(monkeypatch, "alex@home.example.test")

    assert ("email", "alex@home.example.test") in calls
    assert ("domain", "home.example.test") in calls
    assert not result["warnings"]


def test_public_email_domains_skip_harvest_but_run_email(monkeypatch):
    for address, domain in (("alex.example@gmail.com", "gmail.com"),
                            ("x@GMAIL.COM", "gmail.com")):
        result, calls = _capture_sweep(monkeypatch, address)

        assert ("email", address) in calls
        assert not any(tool == "domain" for tool, _ in calls)
        assert (
            f"domain harvest skipped: {domain} is a public mail provider, "
            "not the person's own domain"
        ) in result["warnings"]


def test_missing_email_has_no_domain_warning(monkeypatch):
    result, calls = _capture_sweep(monkeypatch)

    assert not calls
    assert not result["warnings"]


def test_email_without_at_sign_has_no_domain_job(monkeypatch):
    result, calls = _capture_sweep(monkeypatch, "alex-example")

    assert ("email", "alex-example") in calls
    assert not any(tool == "domain" for tool, _ in calls)
    assert not result["warnings"]


def test_degraded_log_redacts_email_domain_and_city(monkeypatch, caplog):
    import logging

    def domain_run(value):
        return AdapterResult(status="error", tool="domain",
                             reason="harvester failed for home.example.test near Springfield")

    def run_jobs(jobs, **kwargs):
        return [(tool, job()) for tool, job in jobs]

    monkeypatch.setattr(sweep.email_mod, "run",
                        lambda v: AdapterResult(status="empty", tool="email"))
    monkeypatch.setattr(sweep.domain_mod, "run", domain_run)
    monkeypatch.setattr(sweep.people_mod, "run", lambda *a, **k: {"findings": [], "status": "blocked"})
    monkeypatch.setattr(sweep, "run_jobs_sync", run_jobs)
    with caplog.at_level(logging.WARNING):
        sweep.person_sweep("Alex Example", email="alex@home.example.test",
                           city="Springfield", permute=False)
    assert "home.example.test" not in caplog.text
    assert "Springfield" not in caplog.text
    assert "harvester failed" in caplog.text
