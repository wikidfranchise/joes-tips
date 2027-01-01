# Daddys.Tips automatic 13-league refresh builder.
# Reads auto/daddys_template.html, pulls all 13 leagues from The Odds API,
# and writes the finished live board directly to index.html (repo root) + auto/report.json.
import json, os, re, sys, time, html, statistics as st, datetime as dt, urllib.request, urllib.parse, urllib.error, subprocess
from zoneinfo import ZoneInfo

PT = ZoneInfo("America/Los_Angeles")
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, ".."))
KEY = (os.environ.get("ODDS_API_KEY") or "").strip()
if not KEY:
    key_file = os.path.abspath(os.path.join(ROOT, "..", "PGD_odds_key.txt"))
    if os.path.exists(key_file):
        KEY = open(key_file, encoding="utf-8").read().strip()
if not KEY:
    print("BUILD FAILED: no ODDS_API_KEY secret found")
    sys.exit(1)

STADIUMS_LIST = [{"team":"Pittsburgh Steelers","stadium":"Acrisure Stadium","lat":40.44672,"lon":-80.01572,"roof":"Open","roof_wikipedia":"Open-air","osm":"Acrisure Stadium, Art Rooney Avenue, North Shore, Pittsburgh, Allegheny County, Pennsylvan"},{"team":"Las Vegas Raiders","stadium":"Allegiant Stadium","lat":36.09074,"lon":-115.18333,"roof":"Fixed","roof_wikipedia":"Skylight","osm":"Allegiant Stadium, 3333, Al Davis Way, Las Vegas, Clark County, Nevada, 89118, United Stat"},{"team":"Kansas City Chiefs","stadium":"Arrowhead Stadium","lat":39.04894,"lon":-94.484,"roof":"Open","roof_wikipedia":"Open-air","osm":"Arrowhead Stadium, 1, Arrowhead Drive, Kansas City, Jackson County, Missouri, 64129, Unite"},{"team":"Dallas Cowboys","stadium":"AT&T Stadium","lat":32.74785,"lon":-97.09283,"roof":"Fixed","roof_wikipedia":"Retractable","osm":"AT&T Stadium, 1, AT&T Way, Arlington, Tarrant County, Texas, 76011, United States"},{"team":"Carolina Panthers","stadium":"Bank of America Stadium","lat":35.22577,"lon":-80.85283,"roof":"Open","roof_wikipedia":"Open-air","osm":"Bank of America Stadium, 800, South Mint Street, Third Ward, Uptown, Charlotte, Mecklenbur"},{"team":"New Orleans Saints","stadium":"Caesars Superdome","lat":29.95105,"lon":-90.08231,"roof":"Fixed","roof_wikipedia":"Dome","osm":"Caesars Superdome, 1500, Sugar Bowl Drive, Storyville, New Orleans, Orleans Parish, Louisi"},{"team":"Denver Broncos","stadium":"Empower Field at Mile High","lat":39.74395,"lon":-105.01922,"roof":"Open","roof_wikipedia":"Open-air","osm":"Empower Field at Mile High, 1701, Mile High Stadium Circle, Jefferson Park, Denver, Colora"},{"team":"Jacksonville Jaguars","stadium":"EverBank Stadium","lat":30.32398,"lon":-81.6373,"roof":"Open","roof_wikipedia":"Open-air","osm":"EverBank Stadium, 1, Haines Street, South Jacksonville, Jacksonville, Duval County, Florid"},{"team":"Detroit Lions","stadium":"Ford Field","lat":42.33996,"lon":-83.04562,"roof":"Fixed","roof_wikipedia":"Dome","osm":"Ford Field, 2000, Brush Street, Greektown, Midtown, Detroit, Wayne County, Michigan, 48226"},{"team":"New England Patriots","stadium":"Gillette Stadium","lat":42.09089,"lon":-71.26417,"roof":"Open","roof_wikipedia":"Open-air","osm":"Gillette Stadium, 1, Patriot Place, Foxborough, Norfolk County, Massachusetts, 02035, Unit"},{"team":"Miami Dolphins","stadium":"Hard Rock Stadium","lat":25.9579,"lon":-80.23885,"roof":"Open","roof_wikipedia":"Open-air","osm":"Hard Rock Stadium, 347, Don Shula Drive, Lake Lucerne, Miami Gardens, Miami-Dade County, F"},{"team":"Buffalo Bills","stadium":"Highmark Stadium","lat":42.77304,"lon":-78.7912,"roof":"Open","roof_wikipedia":"Open-air","osm":"Highmark Stadium, 10, Abbott Road, Town of Orchard Park, Erie County, New York, 14127, Uni"},{"team":"Cleveland Browns","stadium":"Huntington Bank Field","lat":41.50606,"lon":-81.69971,"roof":"Open","roof_wikipedia":"Open-air","osm":"Huntington Bank Field, 100, Alfred Lerner Way, Downtown Cleveland, Cleveland, Cuyahoga Cou"},{"team":"Green Bay Packers","stadium":"Lambeau Field","lat":44.50097,"lon":-88.06197,"roof":"Open","roof_wikipedia":"Open-air","osm":"Lambeau Field, 1265, Lombardi Avenue, Green Bay, Brown County, Wisconsin, 54304, United St"},{"team":"San Francisco 49ers","stadium":"Levi's Stadium","lat":37.40299,"lon":-121.96965,"roof":"Open","roof_wikipedia":"Open-air","osm":"Levi\u2019s Stadium, 4900, Marie P. DeBartolo Way, Agnew, Santa Clara, Santa Clara County, Cali"},{"team":"Philadelphia Eagles","stadium":"Lincoln Financial Field","lat":39.90091,"lon":-75.16749,"roof":"Open","roof_wikipedia":"Open-air","osm":"Lincoln Financial Field, 1, South Darien Street, South Philadelphia, Philadelphia, Philade"},{"team":"Indianapolis Colts","stadium":"Lucas Oil Stadium","lat":39.75906,"lon":-86.16384,"roof":"Fixed","roof_wikipedia":"Retractable","osm":"Lucas Oil Stadium, West Henry Street, Old Southside, Indianapolis, Center Township, Marion"},{"team":"Seattle Seahawks","stadium":"Lumen Field","lat":47.59535,"lon":-122.33164,"roof":"Open","roof_wikipedia":"Open-air","osm":"Lumen Field, 800, Occidental Avenue South, Yesler Terrace, Seattle, King County, Washingto"},{"team":"Baltimore Ravens","stadium":"M&T Bank Stadium","lat":39.27797,"lon":-76.62267,"roof":"Open","roof_wikipedia":"Open-air","osm":"M&T Bank Stadium, Russell Street Service Drive, Sowebo, Baltimore, Maryland, 21230, United"},{"team":"Atlanta Falcons","stadium":"Mercedes-Benz Stadium","lat":33.75541,"lon":-84.40085,"roof":"Fixed","roof_wikipedia":"Retractable","osm":"Mercedes-Benz Stadium, 1414, Andrew Young International Boulevard, Atlanta, Fulton County,"},{"team":"New York Giants","stadium":"MetLife Stadium","lat":40.81351,"lon":-74.07434,"roof":"Open","roof_wikipedia":"Open-air","osm":"MetLife Stadium, 1, MetLife Stadium Drive, East Rutherford, Bergen County, New Jersey, 070"},{"team":"New York Jets","stadium":"MetLife Stadium","lat":40.81351,"lon":-74.07434,"roof":"Open","roof_wikipedia":"Open-air","osm":"MetLife Stadium, 1, MetLife Stadium Drive, East Rutherford, Bergen County, New Jersey, 070"},{"team":"Tennessee Titans","stadium":"Nissan Stadium","lat":36.16652,"lon":-86.77131,"roof":"Open","roof_wikipedia":"Open-air","osm":"Nissan Stadium, 1, Titans Way, East Nashville, Nashville, Davidson County, Middle Tennesse"},{"team":"Washington Commanders","stadium":"Northwest Stadium","lat":38.90767,"lon":-76.86453,"roof":"Open","roof_wikipedia":"Open-air","osm":"Northwest Stadium, 1600, Ring Road, Landover, Prince George's County, Maryland, 20785, Uni"},{"team":"Cincinnati Bengals","stadium":"Paycor Stadium","lat":39.09546,"lon":-84.51605,"roof":"Open","roof_wikipedia":"Open-air","osm":"Paycor Stadium, 1, Elm Street, The Banks, Central Business District, Cincinnati, Hamilton "},{"team":"Tampa Bay Buccaneers","stadium":"Raymond James Stadium","lat":27.97598,"lon":-82.50335,"roof":"Open","roof_wikipedia":"Open-air","osm":"Raymond James Stadium, West Tampa Bay Boulevard, Tampa, Hillsborough County, Florida, 3360"},{"team":"Houston Texans","stadium":"Reliant Stadium","lat":29.68486,"lon":-95.4108,"roof":"Fixed","roof_wikipedia":"Retractable","osm":"Reliant Stadium, 1, Kirby Drive, Houston, Harris County, Texas, 77054, United States"},{"team":"Los Angeles Chargers","stadium":"SoFi Stadium","lat":33.95341,"lon":-118.33901,"roof":"Fixed","roof_wikipedia":"Skylight","osm":"SoFi Stadium, 1001, Champions Way, Hollywood Park, Morningside Park, Inglewood, Los Angele"},{"team":"Los Angeles Rams","stadium":"SoFi Stadium","lat":33.95341,"lon":-118.33901,"roof":"Fixed","roof_wikipedia":"Skylight","osm":"SoFi Stadium, 1001, Champions Way, Hollywood Park, Morningside Park, Inglewood, Los Angele"},{"team":"Chicago Bears","stadium":"Soldier Field","lat":41.86245,"lon":-87.61672,"roof":"Open","roof_wikipedia":"Open-air","osm":"Soldier Field, 1410, South Special Olympics Drive, South Loop, Near South Side, Chicago, S"},{"team":"Arizona Cardinals","stadium":"State Farm Stadium","lat":33.52704,"lon":-112.26171,"roof":"Fixed","roof_wikipedia":"Retractable","osm":"State Farm Stadium, Grand Canal Trail, Glendale, Maricopa County, Arizona, 85305, United S"},{"team":"Minnesota Vikings","stadium":"U.S. Bank Stadium","lat":44.97499,"lon":-93.25987,"roof":"Fixed","roof_wikipedia":"Skylight","osm":"U.S. Bank Stadium, South 4th Street, Downtown East, Mill District, Central, Minneapolis, H"}]
ST = {r["team"]: r for r in STADIUMS_LIST}

OK = {
    "draftkings": "DraftKings",
    "fanduel": "FanDuel",
    "betmgm": "BetMGM",
    "williamhill_us": "Caesars",
    "betrivers": "BetRivers",
    "fanatics": "Fanatics",
}
HOME = {
    "draftkings": "https://sportsbook.draftkings.com",
    "fanduel": "https://sportsbook.fanduel.com",
    "betmgm": "https://sports.betmgm.com",
    "williamhill_us": "https://www.caesars.com/sportsbook-and-casino",
    "betrivers": "https://www.betrivers.com",
    "fanatics": "https://sportsbook.fanatics.com",
}

LEAGUE_MAP = [
    ("NFL", "americanfootball_nfl", "nfl"),
    ("NBA", "basketball_nba", "daily"),
    ("MLB", "baseball_mlb", "daily"),
    ("WNBA", "basketball_wnba", "daily"),
    ("NHL", "icehockey_nhl", "daily"),
    ("CFB", "americanfootball_ncaaf", "weekly"),
    ("NCAAM", "basketball_ncaab", "daily"),
    ("NCAAW", "basketball_wncaab", "daily"),
    ("EPL", "soccer_epl", "weekly"),
    ("La Liga", "soccer_spain_la_liga", "weekly"),
    ("Bundesliga", "soccer_germany_bundesliga", "weekly"),
    ("Serie A", "soccer_italy_serie_a", "weekly"),
    ("Ligue 1", "soccer_france_ligue_one", "weekly"),
]

def die(m):
    print("BUILD FAILED:", m)
    sys.exit(1)

def api(path, optional=False, **q):
    q["apiKey"] = KEY
    u = "https://api.the-odds-api.com/v4/" + path + "?" + urllib.parse.urlencode(q)
    err = ""
    for _tr in (1, 2, 3):
        try:
            r = urllib.request.urlopen(u, timeout=60)
            return json.loads(r.read().decode("utf-8")), r.headers.get("x-requests-remaining")
        except urllib.error.HTTPError as e:
            if e.code == 404 and optional:
                return [], None
            err = f"HTTP {e.code}: {e.reason}"
            time.sleep(2)
        except Exception as e:
            err = str(e).replace(KEY, "***")
            time.sleep(3)
    if optional:
        print(f"WARN: skipping {path} ({err})")
        return [], None
    die("odds feed " + path + ": " + err)

def tz(s):
    return dt.datetime.fromisoformat(s.replace("Z", "+00:00"))

def priced(g):
    return bool(g.get("bookmakers"))

def collect(g):
    d = {}
    for b in g.get("bookmakers", []):
        if b["key"] not in OK:
            continue
        for m in b.get("markets", []):
            for o in m.get("outcomes", []):
                d.setdefault((m["key"], o["name"]), []).append(
                    dict(book=b["key"], point=o.get("point"), price=o["price"], link=b.get("link"))
                )
    return d

def med(dd, key):
    v = [r["point"] for r in dd.get(key, []) if r["point"] is not None]
    return st.median(v) if v else None

def medp(dd, key):
    v = [r["price"] for r in dd.get(key, [])]
    return st.median(v) if v else None

def fmt(x):
    s = "%g" % x
    return ("+" + s) if x > 0 else s

def mkm(d, h, a):
    MK = [
        ("sa", ("spreads", a)),
        ("sh", ("spreads", h)),
        ("ma", ("h2h", a)),
        ("mh", ("h2h", h)),
        ("ov", ("totals", "Over")),
        ("un", ("totals", "Under")),
    ]
    return {
        k: [
            [
                r["book"],
                r["point"],
                r["price"],
                (r["link"] if (r["link"] and "{" not in r["link"]) else HOME[r["book"]]),
            ]
            for r in d.get(key, [])
        ]
        for k, key in MK
    }

def get_wx(u):
    err = None
    for _tr in (1, 2):
        try:
            req = urllib.request.Request(
                u, headers={"User-Agent": "daddys-tips-weather", "Accept": "application/geo+json"}
            )
            return json.load(urllib.request.urlopen(req, timeout=25))
        except Exception as e:
            err = e
            time.sleep(2)
    raise err

def stamp(x):
    t = x.astimezone(PT)
    return t.strftime("%a %b ") + str(t.day) + ", " + str(int(t.strftime("%I"))) + t.strftime(":%M %p PT")

def short_time(x):
    t = x.astimezone(PT)
    return str(int(t.strftime("%I"))) + t.strftime(":%M %p")

def main():
    now = dt.datetime.now(dt.timezone.utc).replace(microsecond=0)
    pulled = now
    base = dict(regions="us", markets="h2h,spreads,totals", oddsFormat="american", includeLinks="true")

    live = {}
    rem = None
    for _lg, sp, _mode in LEAGUE_MAP:
        data, r = api("sports/%s/odds" % sp, optional=True, **base)
        live[sp] = data if isinstance(data, list) else []
        if r is not None:
            rem = r

    out = {lg: [] for lg, _, _ in LEAGUE_MAP}
    wxupd = []
    wxfail = []
    snap_ts_used = None

    # --- NFL ---
    nfl_up = sorted([g for g in live["americanfootball_nfl"] if priced(g)], key=lambda g: g["commence_time"])
    nfl_games = []
    mon_snap = None
    if nfl_up:
        first = tz(nfl_up[0]["commence_time"]).astimezone(PT)
        d0 = first.date()
        k = (1 - d0.weekday()) % 7 or 7
        end = dt.datetime.combine(d0 + dt.timedelta(days=k), dt.time(0, 0), tzinfo=PT)
        nfl_games = [g for g in nfl_up if tz(g["commence_time"]) < end]
        m = pulled
        while not (m.weekday() == 0 and m.replace(hour=17, minute=0, second=0) <= pulled):
            m = m - dt.timedelta(days=1)
        mon_ts = m.replace(hour=17, minute=0, second=0).strftime("%Y-%m-%dT%H:%M:%SZ")
        mon_snap, r = api("historical/sports/americanfootball_nfl/odds", optional=True, date=mon_ts, **base)
        if r is not None:
            rem = r

    mon = {g["id"]: g for g in (mon_snap.get("data", []) if isinstance(mon_snap, dict) else [])}
    SHORT = lambda n: n.split(" ")[-1] if n not in ("Washington Commanders",) else "Commanders"
    for g in nfl_games:
        t = tz(g["commence_time"])
        h, a = g["home_team"], g["away_team"]
        d = collect(g)
        sc = 0
        why = ""
        old = None if t <= pulled else mon.get(g["id"])
        s = ST.get(h) or dict(stadium=h, lat=39.5, lon=-95.5, roof="Fixed")
        if old:
            od = collect(old)
            s0, s1 = med(od, ("spreads", h)), med(d, ("spreads", h))
            t0, t1 = med(od, ("totals", "Over")), med(d, ("totals", "Over"))
            parts = []
            if s0 is not None and s1 is not None and abs(s1 - s0) >= 0.75:
                parts.append("Spread %s %s to %s" % (SHORT(h), fmt(s0), fmt(s1)))
                sc += abs(s1 - s0)
            if t0 is not None and t1 is not None and abs(t1 - t0) >= 1.25:
                parts.append("Total %g to %g" % (t0, t1))
                sc += abs(t1 - t0)
            if parts:
                why = "<b>Moved since Mon:</b> " + html.escape("; ".join(parts)) + '. <span class="nr">Reason not confirmed.</span>'
        if s["roof"] == "Open":
            wx = dict(stad=s["stadium"], lat=s["lat"], lon=s["lon"], roof="Open")
            try:
                p = get_wx("https://api.weather.gov/points/%.4f,%.4f" % (s["lat"], s["lon"]))["properties"]
                hp = get_wx(p["forecastHourly"])["properties"]
                best = None
                for per in hp["periods"]:
                    if dt.datetime.fromisoformat(per["startTime"]) <= t < dt.datetime.fromisoformat(per["endTime"]):
                        best = per
                if not best:
                    raise ValueError("kickoff hour not in forecast")
                upd = hp.get("updateTime") or hp.get("generatedAt")
                wx.update(
                    temp=best["temperature"],
                    wind=best["windSpeed"],
                    dir=best["windDirection"],
                    pop=(best.get("probabilityOfPrecipitation") or {}).get("value"),
                    sf=best["shortForecast"],
                    upd=upd,
                )
                wxupd.append(tz(upd))
            except Exception:
                wxfail.append(h)
            time.sleep(0.4)
        else:
            wx = dict(stad=s["stadium"], lat=s["lat"], lon=s["lon"], roof="Fixed")
        kt = t.astimezone(PT)
        ko = kt.strftime("%a ") + str(int(kt.strftime("%I"))) + kt.strftime(":%M %p PT")
        e = dict(wx=wx, a=SHORT(a), h=SHORT(h), ko=ko, why=why, sc=sc, t=t.isoformat(), m=mkm(d, h, a))
        if not old:
            e["cmp"] = 0
        out["NFL"].append(e)
    out["NFL"].sort(key=lambda x: (-x["sc"], x["t"]))

    # --- All other 12 leagues ---
    past_dt = pulled - dt.timedelta(hours=24)
    past = past_dt.strftime("%Y-%m-%dT%H:%M:%SZ")
    today_pt = pulled.astimezone(PT).date()
    day_lo = today_pt - dt.timedelta(days=1)
    day_hi_daily = today_pt + dt.timedelta(days=1)
    day_hi_weekly = today_pt + dt.timedelta(days=7)

    for lg, sp, mode in LEAGUE_MAP:
        if lg == "NFL":
            continue
        hi = day_hi_daily if mode == "daily" else day_hi_weekly
        cand = [
            g
            for g in sorted(live[sp], key=lambda g: g["commence_time"])
            if priced(g) and day_lo <= tz(g["commence_time"]).astimezone(PT).date() <= hi
        ]
        if not cand:
            continue
        hresp, r = api("historical/sports/%s/odds" % sp, optional=True, date=past, **base)
        if r is not None:
            rem = r
        snapmap = {}
        if isinstance(hresp, dict):
            if not snap_ts_used and hresp.get("timestamp"):
                snap_ts_used = tz(hresp["timestamp"])
            for g in hresp.get("data", []):
                snapmap[g["id"]] = g

        for g in cand:
            t = tz(g["commence_time"])
            h, a = g["home_team"], g["away_team"]
            d = collect(g)
            old = None if t <= pulled else snapmap.get(g["id"])
            parts = []
            if old:
                od = collect(old)
                t0, t1 = med(od, ("totals", "Over")), med(d, ("totals", "Over"))
                if lg in ("NBA", "WNBA", "NCAAM", "NCAAW"):
                    s0, s1 = med(od, ("spreads", h)), med(d, ("spreads", h))
                    if s0 is not None and s1 is not None and abs(s1 - s0) >= 1.5:
                        parts.append("Spread %s %s to %s" % (h, fmt(s0), fmt(s1)))
                    if t0 is not None and t1 is not None and abs(t1 - t0) >= 2.5:
                        parts.append("Total %g to %g" % (t0, t1))
                elif lg == "CFB":
                    s0, s1 = med(od, ("spreads", h)), med(d, ("spreads", h))
                    if s0 is not None and s1 is not None and abs(s1 - s0) >= 1.0:
                        parts.append("Spread %s %s to %s" % (h, fmt(s0), fmt(s1)))
                    if t0 is not None and t1 is not None and abs(t1 - t0) >= 1.5:
                        parts.append("Total %g to %g" % (t0, t1))
                else:
                    if t0 is not None and t1 is not None and abs(t1 - t0) >= 0.5:
                        parts.append("Total %g to %g" % (t0, t1))
                    for team in (a, h):
                        m0, m1 = medp(od, ("h2h", team)), medp(d, ("h2h", team))
                        if m0 is not None and m1 is not None and abs(m1 - m0) >= 25:
                            parts.append("%s moneyline %s to %s" % (team, "%+d" % m0, "%+d" % m1))
            why = (
                "<b>Moved since yesterday:</b> "
                + html.escape("; ".join(parts))
                + '. <span class="nr">Reason not confirmed.</span>'
            ) if parts else None
            e = dict(wx={"roof": "Indoors"}, a=a, h=h, ko="", why=why, sc=0, t=t.isoformat(), m=mkm(d, h, a))
            if not old:
                e["cmp"] = 0
            out[lg].append(e)

    # --- Patch auto/daddys_template.html -> index.html ---
    tpl_path = os.path.join(HERE, "daddys_template.html")
    if not os.path.exists(tpl_path):
        die("missing auto/daddys_template.html")
    pg = open(tpl_path, encoding="utf-8").read()
    dec = json.JSONDecoder()

    def swap_tok(text, start_tok, arr):
        i = text.index(start_tok) + len(start_tok)
        _, e = dec.raw_decode(text[i:])
        return text[:i] + json.dumps(arr, separators=(",", ":")) + text[i + e :]

    pg = swap_tok(pg, "const NFLDATA=", out["NFL"])

    lg_i = pg.index("const LGS=")
    pos = lg_i
    for lg, _, _ in LEAGUE_MAP:
        if lg == "NFL":
            continue
        tok = f'"{lg}":['
        idx = pg.index(tok, pos) + len(tok) - 1
        _, e = dec.raw_decode(pg[idx:])
        pg = pg[:idx] + json.dumps(out[lg], separators=(",", ":")) + pg[idx + e :]
        pos = idx

    PS = stamp(pulled)
    pg, n_ps = re.subn(
        r"([Pp]rices pulled )[A-Z][a-z]{2} [A-Z][a-z]{2} \d{1,2}, \d{1,2}:\d{2} [AP]M PT",
        lambda m: m.group(1) + PS,
        pg,
    )
    if n_ps < 15:
        die("expected >=15 price stamps in template, found %d" % n_ps)

    SN = stamp(snap_ts_used or past_dt)
    pg, _ = re.subn(
        r"(saved snapshot from )[A-Z][a-z]{2} [A-Z][a-z]{2} \d{1,2}, \d{1,2}:\d{2} [AP]M PT",
        lambda m: m.group(1) + SN,
        pg,
    )

    if wxupd:
        t1, t2 = short_time(min(wxupd)), short_time(max(wxupd))
        wtxt = "pulled %s; the weather service last updated these forecasts %s (it changes; this page shows that pull)" % (
            PS,
            ("at " + t1 + " PT") if t1 == t2 else "between %s and %s PT" % (t1, t2),
        )
    else:
        wtxt = "pulled %s; no kickoff forecast was available for the open-air games on this pull, so none is shown (it changes; this page shows that pull)" % PS
    pg, _ = re.subn(
        r"(kickoff hour, )pulled [^()]*? \(it changes; this page shows that pull\)",
        lambda m: m.group(1) + wtxt,
        pg,
    )

    # Check JavaScript syntax if node is installed
    scripts = re.findall(r"<script[^>]*>(.*?)</script>", pg, re.S)
    js_tmp = os.path.join(HERE, "_dt_check.js")
    with open(js_tmp, "w", encoding="utf-8") as f:
        f.write("\n;\n".join(scripts))
    try:
        r = subprocess.run(["node", "--check", js_tmp], capture_output=True, text=True)
        if r.returncode != 0:
            die("JavaScript syntax error: " + r.stderr[:300])
    except FileNotFoundError:
        pass
    finally:
        if os.path.exists(js_tmp):
            os.remove(js_tmp)

    out_index = os.path.join(ROOT, "index.html")
    with open(out_index, "w", encoding="utf-8") as f:
        f.write(pg)

    rep = dict(
        pulled_at=pulled.strftime("%Y-%m-%dT%H:%M:%SZ"),
        stamp=PS,
        counts={k: len(v) for k, v in out.items()},
        weather_failed=wxfail,
        credits_left=rem,
    )
    with open(os.path.join(HERE, "report.json"), "w", encoding="utf-8") as f:
        json.dump(rep, f, indent=1)
    print("BUILD OK", json.dumps(rep))

if __name__ == "__main__":
    main()
