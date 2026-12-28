from __future__ import annotations

import time
import zlib

from harrier.verify import _RENDER_MAX_BODY, _decode_body


def _compressed(data: bytes, wbits: int) -> bytes:
    compressor = zlib.compressobj(wbits=wbits)
    return compressor.compress(data) + compressor.flush()


def test_decode_gzip_and_deflate_variants() -> None:
    body = b"A" * 1024
    assert _decode_body(_compressed(body, 16 + zlib.MAX_WBITS), "gzip") == body
    assert _decode_body(_compressed(body, zlib.MAX_WBITS), "deflate") == body
    assert _decode_body(_compressed(body, -zlib.MAX_WBITS), "deflate") == body


def test_decode_rejects_bodies_over_limit_quickly() -> None:
    body = _compressed(b"\0" * (_RENDER_MAX_BODY + 10), 16 + zlib.MAX_WBITS)
    started = time.monotonic()
    assert _decode_body(body, "gzip") is None
    assert time.monotonic() - started < 5


def test_decode_accepts_body_exactly_at_limit() -> None:
    expected = b"\0" * _RENDER_MAX_BODY
    assert _decode_body(_compressed(expected, 16 + zlib.MAX_WBITS), "gzip") == expected


def test_decode_rejects_corrupt_and_unknown_encodings() -> None:
    assert _decode_body(b"garbage", "gzip") is None
    assert _decode_body(b"compressed", "br") is None


def test_decode_identity_returns_original_body() -> None:
    body = b"in-memory identity body"
    assert _decode_body(body, None) == body
    assert _decode_body(body, "identity") == body


def test_decode_rejects_truncated_gzip() -> None:
    body = _compressed(b"truncated stream", 16 + zlib.MAX_WBITS)[:-4]
    assert _decode_body(body, "gzip") is None


def test_render_unavailable_log_hides_url(monkeypatch, caplog):
    import logging

    from harrier import runner, verify

    def boom(fn):
        raise RuntimeError("net::ERR_FAILED at https://site.example/u/alice-secret")

    monkeypatch.setattr(verify, "_pinned_target",
                        lambda url: ("https", "site.example", 443, "93.184.216.34"))
    monkeypatch.setattr(runner, "run_in_thread", boom)
    with caplog.at_level(logging.WARNING):
        try:
            verify._render_page("https://site.example/u/alice-secret")
        except verify.RenderUnavailable:
            pass
    assert "alice-secret" not in caplog.text
    assert "net::ERR_FAILED" in caplog.text
