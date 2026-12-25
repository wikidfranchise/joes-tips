"""Tamper tests for .github/scripts/outside_watch.py. A stand-in server plants one defect at a time; each must turn the watch RED.
Run: python -m pytest -q tests/test_outside_watch.py"""
import datetime as dt
import json
import os
import subprocess
import sys
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import pytest

SCRIPT = str(Path(__file__).resolve().parent.parent / ".github" / "scripts" / "outside_watch.py")


def fresh_stamp(minutes_ago=3, weekday_ok=True):
    from zoneinfo import ZoneInfo
    t = dt.datetime.now(ZoneInfo("America/Los_Angeles")) - dt.timedelta(minutes=minutes_ago)
    s = f"{t.strftime('%a %b')} {t.day}, {int(t.strftime('%I'))}:{t.strftime('%M %p')} PT"
    if not weekday_ok:
        s = ("Mon " if not s.startswith("Mon") else "Tue ") + s[4:]
    return s


def receipts(hours_ago=0.2, items=3):
    g = (dt.datetime.now(dt.timezone.utc) - dt.timedelta(hours=hours_ago)).strftime("%Y-%m-%dT%H:%M:%SZ")
    return json.dumps({"generated_at": g, "items": [{"id": i} for i in range(items)]})


def healthy():
    return {"home": (200, '<html>Start my 14 free days</html>', {}), "d1": "ok", "d2": "ok", "gate": (401, '{"error":"login","message":"x"}', {}),
            "prices": (401, '{"ok":false,"error":"Sign in to see prices."}', {}), "pull": (200, fresh_stamp(), {}),
            "receipts": (200, receipts(), {}), "daddys_title": "Daddys.Tips: the paid side (coming soon)", "sleep": 0}


class H(BaseHTTPRequestHandler):
    mode: dict = {}

    def log_message(self, *a):
        pass

    def _s(self, code, body="", headers=None):
        b = body.encode()
        self.send_response(code)
        for k, v in (headers or {}).items():
            self.send_header(k, v)
        self.send_header("Content-Length", str(len(b)))
        self.end_headers()
        self.wfile.write(b)

    def do_GET(self):  # noqa: N802
        m, p = self.mode, self.path.split("?")[0]
        if m.get("sleep") and p.startswith("/site/static"):
            time.sleep(m["sleep"])
        if p == "/site/":
            return self._s(*m["home"][:2])
        if p in ("/d1", "/d2"):
            v = m["d1" if p == "/d1" else "d2"]
            if v == "ok":
                return self._s(302, "", {"Location": "/site/daddys.html"})
            if isinstance(v, tuple):
                return self._s(*v[:2], v[2] if len(v) > 2 else {})
            return self._s(200, "x")
        if p == "/site/daddys.html":
            return self._s(302, "", {"Location": "/site/daddys"})
        if p == "/site/daddys":
            return self._s(200, f"<html><title>{m['daddys_title']}</title></html>")
        if p == "/gate/api/sports":
            return self._s(*m["gate"][:2])
        if p == "/prices/data":
            return self._s(*m["prices"][:2])
        if p == "/pull":
            return self._s(*m["pull"][:2])
        if p == "/site/static/top3_receipts.json":
            return self._s(*m["receipts"][:2])
        return self._s(404, "no")


@pytest.fixture()
def stub():
    mode = healthy()
    srv = ThreadingHTTPServer(("127.0.0.1", 0), type("HH", (H,), {"mode": mode}))
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    yield mode, f"http://127.0.0.1:{srv.server_address[1]}"
    srv.shutdown()


def run(base, tmp_path, **extra):
    env = dict(os.environ, OW_SITE=base + "/site", OW_DADDYS=f"{base}/d1,{base}/d2", OW_DADDYS_FINAL=base + "/site/daddys", OW_GATE=base + "/gate",
               OW_PRICES=base + "/prices", OW_PULL=base + "/pull", OW_PACE="0", OW_TIMEOUT="2", OW_OUT=str(tmp_path))
    env.update(extra)
    r = subprocess.run([sys.executable, SCRIPT], env=env, capture_output=True, text=True, timeout=60)
    try:
        d = json.loads((tmp_path / "latest.json").read_text())
    except Exception:  # noqa: BLE001
        d = None
    return r.returncode, d, r.stdout


def level(d, cid):
    return next(r["level"] for r in d["results"] if r["id"] == cid)


def test_healthy_is_all_good(stub, tmp_path):
    mode, base = stub
    rc, d, out = run(base, tmp_path)
    assert rc == 0 and d["verdict"] == "ALL GOOD", out


@pytest.mark.parametrize("which", ["d1", "d2"])
def test_522_on_daddys_is_red(stub, tmp_path, which):
    mode, base = stub
    mode[which] = (522, "origin timed out", {})
    rc, d, out = run(base, tmp_path)
    assert rc == 1 and any(r["level"] == "RED" and r["id"].startswith("daddys") for r in d["results"]), out


def test_daddys_redirect_to_wrong_place_is_red(stub, tmp_path):
    mode, base = stub
    mode["d1"] = (302, "", {"Location": "http://127.0.0.1:1/elsewhere"})
    rc, d, out = run(base, tmp_path)
    assert rc == 1


def test_daddys_wrong_page_title_is_red(stub, tmp_path):
    mode, base = stub
    mode["daddys_title"] = "Some other page"
    rc, d, out = run(base, tmp_path)
    assert rc == 1


def test_403_on_home_is_red(stub, tmp_path):
    mode, base = stub
    mode["home"] = (403, "blocked", {})
    rc, d, out = run(base, tmp_path)
    assert rc == 1 and level(d, "joes-tips") == "RED"


def test_home_without_signup_wording_is_red(stub, tmp_path):
    mode, base = stub
    mode["home"] = (200, "<html>nothing here</html>", {})
    rc, d, out = run(base, tmp_path)
    assert level(d, "joes-tips") == "RED"


def test_open_gate_is_red(stub, tmp_path):
    mode, base = stub
    mode["gate"] = (200, '{"ready":["nfl"]}', {})
    rc, d, out = run(base, tmp_path)
    assert rc == 1 and level(d, "franchise-gate") == "RED" and "DATA" in next(r["detail"] for r in d["results"] if r["id"] == "franchise-gate")


@pytest.mark.parametrize("code", [502, 530, 522])
def test_pc_down_behind_tunnel_is_red(stub, tmp_path, code):
    mode, base = stub
    mode["gate"] = (code, "tunnel down", {})
    rc, d, out = run(base, tmp_path)
    assert rc == 1 and level(d, "franchise-gate") == "RED"


def test_gate_401_from_something_else_is_red(stub, tmp_path):
    mode, base = stub
    mode["gate"] = (401, "Unauthorized by some proxy", {})
    rc, d, out = run(base, tmp_path)
    assert level(d, "franchise-gate") == "RED"


def test_prices_open_to_public_is_red(stub, tmp_path):
    mode, base = stub
    mode["prices"] = (200, '{"ok":true,"data":[1]}', {})
    rc, d, out = run(base, tmp_path)
    assert rc == 1 and level(d, "prices-locked") == "RED"


@pytest.mark.parametrize("hours,want", [(0.2, "OK"), (3, "WATCH"), (7, "RED"), (47.6, "RED")])
def test_receipts_age(stub, tmp_path, hours, want):
    mode, base = stub
    mode["receipts"] = (200, receipts(hours), {})
    rc, d, out = run(base, tmp_path)
    assert level(d, "receipts") == want


def test_receipts_empty_is_red(stub, tmp_path):
    mode, base = stub
    mode["receipts"] = (200, receipts(0.1, items=0), {})
    rc, d, out = run(base, tmp_path)
    assert level(d, "receipts") == "RED"


def test_receipts_future_time_is_red(stub, tmp_path):
    mode, base = stub
    mode["receipts"] = (200, receipts(-5), {})
    rc, d, out = run(base, tmp_path)
    assert level(d, "receipts") == "RED"


def test_receipts_404_and_garbage_are_red(stub, tmp_path):
    mode, base = stub
    mode["receipts"] = (404, "nope", {})
    assert level(run(base, tmp_path)[1], "receipts") == "RED"
    mode["receipts"] = (200, "not json", {})
    assert level(run(base, tmp_path)[1], "receipts") == "RED"


@pytest.mark.parametrize("minutes,want", [(3, "OK"), (250, "WATCH"), (400, "RED")])
def test_price_pull_age(stub, tmp_path, minutes, want):
    mode, base = stub
    mode["pull"] = (200, fresh_stamp(minutes), {})
    rc, d, out = run(base, tmp_path)
    assert level(d, "price-pull-age") == want


def test_price_pull_missing_or_wrong_weekday_is_red(stub, tmp_path):
    mode, base = stub
    mode["pull"] = (404, "x", {})
    assert level(run(base, tmp_path)[1], "price-pull-age") == "RED"
    mode["pull"] = (200, fresh_stamp(3, weekday_ok=False), {})
    assert level(run(base, tmp_path)[1], "price-pull-age") == "RED"
    mode["pull"] = (200, "garbage", {})
    assert level(run(base, tmp_path)[1], "price-pull-age") == "RED"


def test_timeout_is_red_not_a_pass(stub, tmp_path):
    mode, base = stub
    mode["sleep"] = 4
    rc, d, out = run(base, tmp_path, OW_TIMEOUT="1")
    assert rc == 1 and level(d, "receipts") == "RED"


def test_site_unreachable_is_red(stub, tmp_path):
    mode, base = stub
    rc, d, out = run(base, tmp_path, OW_SITE="http://127.0.0.1:1")
    assert rc == 1 and level(d, "joes-tips") == "RED"


def test_broken_setting_never_passes(stub, tmp_path):
    mode, base = stub
    rc, d, out = run(base, tmp_path, OW_RECEIPTS_RED_H="abc")
    assert rc != 0


def test_requests_use_a_browser_name(stub, tmp_path, monkeypatch):
    seen = []
    orig = H.do_GET

    def spy(self):
        seen.append(self.headers.get("User-Agent", ""))
        return orig(self)
    monkeypatch.setattr(H, "do_GET", spy)
    mode, base = stub
    run(base, tmp_path)
    assert seen and all(u.startswith("Mozilla/5.0") for u in seen) and not any("python" in u.lower() for u in seen)
