"""Outside watch (v1, 2026-12-25): runs on GitHub's servers, NOT on John's PC, so it still works when the PC or his home internet is down.

What it does, in plain words
  * Loads the public sites one request at a time, 1 second apart, with a normal browser-style name
    (joes.tips answers HTTP 403 to the default Python name, which is why the old monitor kept failing).
  * Any server error (5xx, including Cloudflare's 522), any 403, a timeout or a wrong destination is RED.
    There is no "not checked" for public sites: if we cannot get a good answer, a visitor cannot either.
  * Writes a short plain-English result and exits red (job fails, GitHub emails the repo owner) when anything is red.
  * Changes nothing on any site. It only reads.

Settings can be moved by environment variables so the tests can point it at stand-in servers.
Thresholds marked GUESS are guesses until a week of real history confirms them.
"""
from __future__ import annotations

import datetime as dt
import json
import os
import re
import sys
import time
import urllib.error
import urllib.request

UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 Safari/537.36"
SITE = os.environ.get("OW_SITE", "https://joes.tips")
DADDYS = [h for h in os.environ.get("OW_DADDYS", "https://daddys.tips/,https://www.daddys.tips/").split(",") if h]
DADDYS_FINAL = os.environ.get("OW_DADDYS_FINAL", "https://joes.tips/daddys")
GATE = os.environ.get("OW_GATE", "https://pregamedata.com")
PRICES = os.environ.get("OW_PRICES", "https://api.joes.tips")
PULL_URL = os.environ.get("OW_PULL", "https://raw.githubusercontent.com/wikidfranchise/joes-tips/main/auto/last_pull.txt")
TIMEOUT = float(os.environ.get("OW_TIMEOUT", 25))
PACE = float(os.environ.get("OW_PACE", 1.0))
RECEIPTS_WATCH_H = float(os.environ.get("OW_RECEIPTS_WATCH_H", 2))     # GUESS: the generator is said to run every 15-30 minutes
RECEIPTS_RED_H = float(os.environ.get("OW_RECEIPTS_RED_H", 6))         # GUESS
PULL_WATCH_MIN = float(os.environ.get("OW_PULL_WATCH_MIN", 200))       # GUESS: quiet-hours gate pulls every 180 minutes
PULL_RED_MIN = float(os.environ.get("OW_PULL_RED_MIN", 360))           # GUESS
RED, WATCH, OK, INFO = "RED", "WATCH", "OK", "INFO"

_last = [0.0]


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *a, **k):
        return None


def fetch(url: str, follow: bool = True):
    """(status, text, final_url, hops, error). One request at a time, paced."""
    wait = PACE - (time.time() - _last[0])
    if wait > 0:
        time.sleep(wait)
    hops, cur, status, text, err = 0, url, None, "", None
    try:
        for _ in range(8):
            opener = urllib.request.build_opener(_NoRedirect)
            req = urllib.request.Request(cur, headers={"User-Agent": UA, "Cache-Control": "no-cache", "Accept": "text/html,application/json,*/*"})
            try:
                with opener.open(req, timeout=TIMEOUT) as r:
                    status, text = r.status, r.read(2_000_000).decode("utf-8", "replace")
            except urllib.error.HTTPError as e:
                status = e.code
                text = e.read(200_000).decode("utf-8", "replace") if e.fp else ""
                loc = e.headers.get("Location")
                if follow and status in (301, 302, 303, 307, 308) and loc:
                    cur = urllib.request.urljoin(cur, loc)
                    hops += 1
                    continue
            break
    except Exception as e:  # noqa: BLE001
        err = f"{type(e).__name__}: {str(e)[:100]}"
    _last[0] = time.time()
    return status, text, cur, hops, err


def check_all() -> list[dict]:
    out: list[dict] = []

    def add(cid, level, detail):
        out.append({"id": cid, "level": level, "detail": detail})

    def bad_answer(cid, st, err):
        """Public-site rule: no answer, a server error (5xx, 522...), or 403 is RED."""
        if err:
            add(cid, RED, f"no answer ({err})")
            return True
        if st is None or st >= 500 or st == 403:
            add(cid, RED, f"the site answered HTTP {st}")
            return True
        return False

    # O1 joes.tips front page
    st, text, final, hops, err = fetch(SITE + "/")
    if not bad_answer("joes-tips", st, err):
        m = re.search(r"Start my (\d+) free days", text)
        if st == 200 and m:
            add("joes-tips", OK, "sign-up page loads")
            add("free-days-button", INFO, f"the button says {m.group(1)} free days")
        else:
            add("joes-tips", RED, f"HTTP {st}; the sign-up button wording was not found")

    # O3 daddys.tips and www.daddys.tips
    for url in DADDYS:
        cid = "daddys-" + re.sub(r"https?://|/", "", url)
        st, text, final, hops, err = fetch(url)
        if bad_answer(cid, st, err):
            continue
        ok_title = re.search(r"<title>[^<]*daddys\.tips", text, re.I) is not None
        if st == 200 and final.split("?")[0].rstrip("/") == DADDYS_FINAL and ok_title:
            add(cid, OK, f"forwards to {final} ({hops} redirects)")
        else:
            add(cid, RED, f"HTTP {st}, ended on {final}")

    # O2 the Franchise gate on pregamedata.com (also the off-PC alarm for "the PC or its connection is down")
    st, text, final, hops, err = fetch(GATE + "/api/sports", follow=False)
    if not bad_answer("franchise-gate", st, err):
        if st == 401 and '"error":"login"' in text.replace(" ", ""):
            add("franchise-gate", OK, "the app answers and refuses visitors who are not signed in")
        elif st == 200:
            add("franchise-gate", RED, "visitors who are not signed in got DATA (HTTP 200). The gate is open.")
        else:
            add("franchise-gate", RED, f"HTTP {st}; expected the app's own 401 login refusal")

    # O4 the price server stays locked
    st, text, final, hops, err = fetch(PRICES + "/data", follow=False)
    if not bad_answer("prices-locked", st, err):
        if st == 401 and "Sign in to see prices" in text:
            add("prices-locked", OK, "price server refuses the public")
        elif st == 200:
            add("prices-locked", RED, "the price server answered the public with data (HTTP 200)")
        else:
            add("prices-locked", RED, f"HTTP {st}; expected 401 'Sign in to see prices'")

    # O5 price pull stamp age
    st, text, final, hops, err = fetch(PULL_URL + "?cb=" + str(int(time.time())))
    age = _stamp_age_min(text.strip()) if st == 200 else None
    if bad_answer("price-pull-age", st, err) or st == 404:
        if st == 404:
            add("price-pull-age", RED, "the last-price-pull file is missing (404)")
    elif age is None:
        add("price-pull-age", RED, f"could not read the stamp '{text.strip()[:40]}'")
    elif age < -5:
        add("price-pull-age", RED, "the stamp is in the future; not trusted")
    elif age >= PULL_RED_MIN:
        add("price-pull-age", RED, f"last price pull was {age / 60:.1f} hours ago (the stamp is the only evidence checked)")
    elif age >= PULL_WATCH_MIN:
        add("price-pull-age", WATCH, f"last price pull was {age / 60:.1f} hours ago")
    else:
        add("price-pull-age", OK, f"last price pull was {int(age)} minutes ago")

    # O7 receipts file: present, has items, and not frozen
    st, text, final, hops, err = fetch(SITE + "/static/top3_receipts.json?cb=" + str(int(time.time())))
    if not bad_answer("receipts", st, err):
        try:
            if st != 200:
                raise ValueError("not 200")
            data = json.loads(text)
            gen = dt.datetime.fromisoformat(data["generated_at"].replace("Z", "+00:00"))
            hrs = (dt.datetime.now(dt.timezone.utc) - gen).total_seconds() / 3600
            n = len(data.get("items") or [])
            if n == 0:
                add("receipts", RED, "the receipts file has no items")
            elif hrs < -0.1:
                add("receipts", RED, "the receipts file's time is in the future; not trusted")
            elif hrs >= RECEIPTS_RED_H:
                add("receipts", RED, f"the receipts file was generated {hrs:.1f} hours ago, so it has stopped updating")
            elif hrs >= RECEIPTS_WATCH_H:
                add("receipts", WATCH, f"the receipts file was generated {hrs:.1f} hours ago")
            else:
                add("receipts", OK, f"{n} receipts, generated {hrs:.1f} hours ago")
        except Exception:  # noqa: BLE001
            add("receipts", RED, f"the receipts file could not be read (HTTP {st})")
    return out


def _stamp_age_min(stamp: str):
    """'Fri Dec 25, 7:34 AM PT' -> minutes old (weekday must match the date), or None."""
    m = re.match(r"^(\w{3}) (\w{3}) (\d{1,2}), (\d{1,2}):(\d{2}) (AM|PM) PT$", stamp)
    if not m:
        return None
    try:
        from zoneinfo import ZoneInfo
        tz = ZoneInfo("America/Los_Angeles")
        now = dt.datetime.now(tz)
        h = int(m.group(4)) % 12 + (12 if m.group(6) == "PM" else 0)
        for yr in (now.year, now.year - 1, now.year - 2):
            try:
                when = dt.datetime.strptime(f"{yr} {m.group(2)} {m.group(3)}", "%Y %b %d").replace(hour=h, minute=int(m.group(5)), tzinfo=tz)
            except ValueError:
                continue
            if when.strftime("%a") == m.group(1) and when - now <= dt.timedelta(days=2):
                return (now - when).total_seconds() / 60
    except Exception:  # noqa: BLE001
        return None
    return None


def verdict(results: list[dict]) -> str:
    lv = [r["level"] for r in results]
    return "PROBLEM" if RED in lv else "WATCH" if WATCH in lv else "ALL GOOD"


def text_summary(results: list[dict], v: str) -> str:
    now = dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    lines = [f"Outside watch {now}: {v}"]
    for r in results:
        if r["level"] in (RED, WATCH):
            lines.append(f"- {r['level']}: {r['id']}: {r['detail']}")
    for r in results:
        if r["level"] in (OK, INFO):
            lines.append(f"- {r['level'].lower()}: {r['id']}: {r['detail']}")
    return "\n".join(lines) + "\n"


def main() -> int:
    try:
        results = check_all()
    except Exception as e:  # noqa: BLE001  (the watch itself broke: that is red too, never a silent pass)
        results = [{"id": "outside-watch", "level": RED, "detail": f"the watch itself crashed: {type(e).__name__}: {str(e)[:150]}"}]
    v = verdict(results)
    body = {"when": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"), "verdict": v, "results": results}
    out_dir = os.environ.get("OW_OUT", "")
    if out_dir:
        os.makedirs(out_dir, exist_ok=True)
        with open(os.path.join(out_dir, "latest.json"), "w", encoding="utf-8") as f:
            json.dump(body, f, indent=1)
        with open(os.path.join(out_dir, "latest.txt"), "w", encoding="utf-8") as f:
            f.write(text_summary(results, v))
    txt = text_summary(results, v)
    print(txt)
    summ = os.environ.get("GITHUB_STEP_SUMMARY")
    if summ:
        with open(summ, "a", encoding="utf-8") as f:
            f.write("```\n" + txt + "```\n")
    return 1 if v == "PROBLEM" else 0


if __name__ == "__main__":
    sys.exit(main())
