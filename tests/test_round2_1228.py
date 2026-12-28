"""Blitz 12-28 round two: reader-thread leaks, render byte cap, fetch budget,
redaction forms, public mail list, and the networkidle wait."""

from __future__ import annotations

import socket
import subprocess
import sys
import threading
import time
import tracemalloc
import types
import zlib

import pytest

from harrier import adapters, sweep, verify
from harrier.adapters import redact_selectors

sys.path.insert(0, __file__.rsplit("/", 1)[0])
from test_render_pinning import _fake_playwright, _FakeSock


def _new_threads(before):
    return [t for t in threading.enumerate() if t not in before and t.is_alive()]


# 1. reader threads and stale kills -------------------------------------------

_ESCAPEE = ("import subprocess,sys,time;"
            "subprocess.Popen([sys.executable,'-c',%r],start_new_session=True);"
            "time.sleep(30)")


def test_reader_threads_do_not_outlive_a_timed_out_call():
    code = _ESCAPEE % "import time;time.sleep(10)"
    before = set(threading.enumerate())
    with pytest.raises(subprocess.TimeoutExpired):
        adapters.run_subprocess([sys.executable, "-c", code], timeout=1)
    deadline = time.monotonic() + 2
    while _new_threads(before) and time.monotonic() < deadline:
        time.sleep(0.05)
    assert _new_threads(before) == []


def test_abandoned_reader_never_kills_after_the_call_returned(monkeypatch):
    kills = []
    real = adapters._kill_tree
    monkeypatch.setattr(adapters, "_kill_tree", lambda p: (kills.append(p.pid), real(p)))
    # The escaped grandchild floods the inherited pipe after we have returned.
    flood = ("import sys,time;time.sleep(5);"
             f"sys.stdout.write('x'*{adapters.MAX_OUTPUT_BYTES + 10});sys.stdout.flush()")
    with pytest.raises(subprocess.TimeoutExpired):
        adapters.run_subprocess([sys.executable, "-c", _ESCAPEE % flood], timeout=1)
    seen = len(kills)
    time.sleep(5)
    assert len(kills) == seen


# 2. total bytes per render ---------------------------------------------------

class _Req:
    resource_type = "script"
    method = "GET"
    post_data_buffer = None

    def __init__(self, url):
        self.url = url

    def all_headers(self):
        return {}


class _RouteStub:
    def __init__(self, url):
        self.request = _Req(url)
        self.action = None

    def abort(self, code=None):
        self.action = "abort"

    def fulfill(self, **kw):
        self.action = "fulfill"


def test_render_total_byte_cap_refuses_once_spent(monkeypatch):
    router = verify._RenderRouter({}, deadline=None, max_total_bytes=1000)
    monkeypatch.setattr(router, "fetch", lambda m, u, h, b: (200, {}, b"x" * 600, u))
    first, second = _RouteStub("http://a.example/1"), _RouteStub("http://a.example/2")
    router(first)
    router(second)
    assert (first.action, second.action) == ("fulfill", "abort")


def test_render_total_byte_cap_stops_fetching_once_spent(monkeypatch):
    router = verify._RenderRouter({}, deadline=None, max_total_bytes=500)
    fetched = []

    def fetch(m, u, h, b):
        fetched.append(u)
        return 200, {}, b"x" * 500, u

    monkeypatch.setattr(router, "fetch", fetch)
    for n in range(3):
        router(_RouteStub(f"http://a.example/{n}"))
    assert len(fetched) == 1


def test_reader_uses_poll_not_select_for_high_fd_numbers():
    import os
    import resource
    soft, hard = resource.getrlimit(resource.RLIMIT_NOFILE)
    if hard != resource.RLIM_INFINITY and hard < 1100:
        pytest.skip("fd limit too low")
    resource.setrlimit(resource.RLIMIT_NOFILE, (max(soft, 1100), hard))
    held = [os.open("/dev/null", os.O_RDONLY) for _ in range(1030 - 3)]
    try:
        # Burn fds until the subprocess pipes land above 1023.
        while True:
            fd = os.dup(0)
            held.append(fd)
            if fd > 1030:
                break
        proc = adapters.run_subprocess([sys.executable, "-c", "print('hello')"])
    finally:
        for fd in held:
            os.close(fd)
    assert proc.stdout == "hello\n"


def test_render_total_default_is_sane():
    assert verify._RENDER_MAX_BODY < verify._RENDER_MAX_TOTAL <= 50_000_000


# 3. fetch budget -------------------------------------------------------------

def _clocked(monkeypatch, prefetch_cost, launch_cost):
    offset = [0.0]
    real = verify.time.monotonic
    monkeypatch.setattr(verify, "time", types.SimpleNamespace(
        monotonic=lambda: real() + offset[0], sleep=verify.time.sleep, time=verify.time.time))
    monkeypatch.setattr(socket, "getaddrinfo", lambda host, *a, **k: [
        (socket.AF_INET, socket.SOCK_STREAM, 6, "", ("93.184.216.34", 0))])

    def conn(address, *a, **k):
        offset[0] += prefetch_cost
        body = b"<html>page</html>"
        return _FakeSock(b"HTTP/1.1 200 OK\r\nContent-Type: text/plain\r\n"
                         b"Content-Length: %d\r\n\r\n" % len(body) + body)

    monkeypatch.setattr(socket, "create_connection", conn)
    seen = _fake_playwright(monkeypatch, [])
    cls = type(sys.modules["playwright.sync_api"].sync_playwright.chromium)
    real_launch = cls.launch

    def launch(self, **kw):
        offset[0] += launch_cost
        seen["launched_at"] = verify.time.monotonic()
        return real_launch(self, **kw)

    monkeypatch.setattr(cls, "launch", launch)
    routers = []
    init = verify._RenderRouter.__init__
    monkeypatch.setattr(verify._RenderRouter, "__init__",
                        lambda self, *a, **k: (init(self, *a, **k), routers.append(self))[0])
    return seen, routers


def test_fetch_budget_after_launch_is_net_of_the_prefetch(monkeypatch):
    seen, routers = _clocked(monkeypatch, prefetch_cost=6, launch_cost=60)
    verify._render_page("http://site.example/p", timeout=20)
    left = routers[0].deadline - seen["launched_at"]
    assert 13 <= left <= 14.5  # 20 - 6 spent; launch time itself is not charged


def test_fetch_budget_keeps_at_least_half_after_a_slow_prefetch(monkeypatch):
    seen, routers = _clocked(monkeypatch, prefetch_cost=19, launch_cost=60)
    verify._render_page("http://site.example/p", timeout=20)
    left = routers[0].deadline - seen["launched_at"]
    assert 9.5 <= left <= 11  # floor of timeout / 2


# 4. redaction ------------------------------------------------------------------

def test_short_selector_does_not_eat_ordinary_words():
    assert redact_selectors("sherlock timed out for Tim", ["Tim"]) == \
        "sherlock timed out for <selector>"
    assert redact_selectors("bad <selector> in channel", ["Ann", "tor"]) == \
        "bad <selector> in channel"


def test_long_value_still_redacted_inside_longer_text():
    assert redact_selectors("x alice-secret99 y", ["alice-secret"]) == "x <selector>99 y"


def test_domain_with_trailing_dot_redacted_when_tool_drops_the_dot():
    out = redact_selectors("harvest failed for harbor-lane.test now", ["harbor-lane.test."])
    assert "harbor-lane" not in out


@pytest.mark.parametrize("echo", ["5550100100", "(555) 010-0100", "555-010-0100",
                                  "555.010.0100", "555 010 0100", "+1 555 010 0100"])
def test_phone_national_forms_are_redacted(echo):
    out = redact_selectors(f"lookup {echo} failed", ["+15550100100"])
    assert "010" not in out and "<selector>" in out


# 5. public mail ----------------------------------------------------------------

@pytest.mark.parametrize("dom", ["pm.me", "gmx.net", "gmx.de", "web.de", "yahoo.co.uk"])
def test_more_public_mail_domains_are_skipped(dom):
    assert dom in sweep.PUBLIC_MAIL_DOMAINS


# 6. stronger #14 tests ---------------------------------------------------------

@pytest.mark.parametrize("wbits,enc", [(16 + zlib.MAX_WBITS, "gzip"), (zlib.MAX_WBITS, "deflate"),
                                       (-zlib.MAX_WBITS, "deflate")])
def test_decode_never_inflates_a_bomb_past_the_limit(wbits, enc):
    comp = zlib.compressobj(wbits=wbits)
    bomb = comp.compress(b"\0" * (verify._RENDER_MAX_BODY * 8)) + comp.flush()
    tracemalloc.start()
    try:
        assert verify._decode_body(bomb, enc) is None
        peak = tracemalloc.get_traced_memory()[1]
    finally:
        tracemalloc.stop()
    assert peak < verify._RENDER_MAX_BODY * 3


def test_render_waits_for_network_idle_then_a_grace_period(monkeypatch):
    monkeypatch.setattr(verify, "_pinned_target",
                        lambda url: ("https", "site.example", 443, "93.184.216.34"))
    monkeypatch.setattr(verify._RenderRouter, "fetch",
                        lambda self, m, url, h, b: (200, {}, b"<html></html>", url))
    seen = _fake_playwright(monkeypatch, [])
    assert verify._render_page("https://site.example/p", timeout=20) == "<html>ok</html>"
    assert seen["calls"][0] == ("load_state", "networkidle", 4000)
    assert seen["calls"][1][0] == "sleep"


def test_render_survives_a_page_that_never_goes_idle(monkeypatch):
    monkeypatch.setattr(verify, "_pinned_target",
                        lambda url: ("https", "site.example", 443, "93.184.216.34"))
    monkeypatch.setattr(verify._RenderRouter, "fetch",
                        lambda self, m, url, h, b: (200, {}, b"<html></html>", url))
    seen = _fake_playwright(monkeypatch, [])
    seen["idle_raises"] = True
    assert verify._render_page("https://site.example/p", timeout=20) == "<html>ok</html>"
    assert seen["calls"][-1][0] == "sleep"
