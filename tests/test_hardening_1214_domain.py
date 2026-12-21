from __future__ import annotations

import pytest

from harrier.adapters import domain


@pytest.mark.parametrize("selector", [
    "10.0.0.1",
    "a..b.test",
    "-x.example.test",
    "x-.example.test",
    "localhost",
    "a.123",
    f"{'a' * 64}.example.test",
    f"{'a' * 63}.{'b' * 63}.{'c' * 63}.{'d' * 62}",
])
def test_invalid_domains_are_rejected_before_binary_lookup(monkeypatch, selector):
    def binary_must_not_be_checked(_binary):
        pytest.fail("binary lookup happened before domain validation")

    monkeypatch.setattr(domain, "binary_available", binary_must_not_be_checked)

    result = domain.run(selector)

    assert result.status == "error"
    assert result.reason.startswith("not a valid domain:")


@pytest.mark.parametrize("selector", [
    "home.example.test",
    "EXAMPLE.test",
    "xn--bcher-kva.example.test",
    "home.example.test.",
])
def test_valid_domains_return_unavailable_when_binary_missing(monkeypatch, selector):
    monkeypatch.setattr(domain, "binary_available", lambda _binary: False)

    result = domain.run(selector)

    assert result.status == "unavailable"


def test_validate_domain_strips_trailing_dot_and_lowercases():
    assert domain._validate_domain("EXAMPLE.test.") == "example.test"
