"""The render's fetch budget must not be spent by a slow (cold) browser launch.

On a cold first Chromium launch (CI runner, first render after boot) launching
can take many seconds. The router's deadline used to start before the launch,
so sub-resources were refused as "out of time" and scripts never ran.
"""

from __future__ import annotations

import socket
import sys
import types

from harrier import verify

sys.path.insert(0, __file__.rsplit("/", 1)[0])
from test_render_pinning import _FakeSock, _Route, _fake_playwright  # noqa: E402


def test_slow_browser_launch_does_not_consume_the_fetch_budget(monkeypatch):
    offset = [0.0]
    real_monotonic = verify.time.monotonic
    shim = types.SimpleNamespace(
        monotonic=lambda: real_monotonic() + offset[0], sleep=verify.time.sleep,
        time=verify.time.time)
    monkeypatch.setattr(verify, "time", shim)

    monkeypatch.setattr(socket, "getaddrinfo", lambda host, *a, **k: [
        (socket.AF_INET, socket.SOCK_STREAM, 6, "", ("93.184.216.34", 0))])

    def fake_create_connection(address, *a, **k):
        body = b"<html>page</html>"
        return _FakeSock(b"HTTP/1.1 200 OK\r\nContent-Type: text/plain\r\n"
                         b"Content-Length: %d\r\n\r\n" % len(body) + body)

    monkeypatch.setattr(socket, "create_connection", fake_create_connection)

    script = _Route("http://site.example/app.js", resource_type="script")
    seen = _fake_playwright(monkeypatch, [script])
    chromium_cls = type(sys.modules["playwright.sync_api"].sync_playwright.chromium)
    real_launch = chromium_cls.launch

    def slow_launch(self, **kw):
        offset[0] += 60  # a cold launch far longer than the 15 s render budget
        return real_launch(self, **kw)

    monkeypatch.setattr(chromium_cls, "launch", slow_launch)

    html = verify._render_page("http://site.example/p", timeout=15)
    assert html is not None
    assert script.action == "fulfill", "sub-resource refused: launch time ate the budget"
    assert seen["launch"] is not None
