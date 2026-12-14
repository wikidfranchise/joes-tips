# Joe's Tips cloud refresh, gate (v2, 2026-12-13: backs off 30 min after a failed run; never runs when the last pull time cannot be read): decides whether this 5-minute tick should pull prices.
# Peak = a game starts within 3 hours OR started in the last 3.5 hours (live) -> pull if the last pull is 5+ minutes old (owner rule 2026-12-13: 5-minute pace; was 10). (owner rule 2026-12-13: live games refresh as fast as pre-game)
# Day  = a game starts in 3 to 10 hours -> 60 minutes.
# Credit guard (owner rule 2026-12-13: do not overspend until revenue): below RESERVE credits the fast tier is capped at 60 minutes; below FLOOR credits nothing is pulled.
# Quiet = anything else -> 180 minutes.  If the schedule cannot be read -> treated as Day (60 minutes), never as Peak.
# The schedule comes from The Odds API events list, which does not use credits. The key comes from ODDS_API_KEY and is never printed.
import json,os,subprocess,sys,time,urllib.request,urllib.parse,datetime as dt
SPORTS=('americanfootball_nfl','basketball_nba','icehockey_nhl')
TOL=2  # minutes of slack for tick jitter
def parse(t): return dt.datetime.strptime(t,'%Y-%m-%dT%H:%M:%SZ').replace(tzinfo=dt.timezone.utc)
BACKOFF_MIN=30
RESERVE=250000  # credits; below this, never faster than hourly
FLOOR=1000      # credits; below this, no pulls at all (a full pull costs about 105)
def decide(now,last,starts,force=False,failed_recent=False,credits=None):
    """now,last: aware datetimes (last may be None); starts: list of aware datetimes or None if unknown. Returns (run,tier,need_min,age_min)."""
    age=None if last is None else (now-last).total_seconds()/60
    if starts is None: tier,need='unknown',60
    else:
        peak=any(dt.timedelta(hours=-3.5)<=s-now<=dt.timedelta(hours=3) for s in starts)
        day=any(dt.timedelta(hours=-3.5)<=s-now<=dt.timedelta(hours=10) for s in starts)  # (peak already covers the live window)
        tier,need=('peak',5) if peak else ('day',60) if day else ('quiet',180)
    if credits is not None and credits<RESERVE and tier=='peak': tier,need='peak-capped',60
    if force: return True,tier,need,age
    if credits is not None and credits<FLOOR: return False,'nocredits',need,age
    if failed_recent: return False,'backoff',BACKOFF_MIN,age
    if age is None: return False,'nolast',need,age   # cannot read the last pull time: do nothing rather than risk pulling every tick
    return age>=need-TOL,tier,need,age
def events(key):
    out=[]; rem=[]
    for sp in SPORTS:
        u='https://api.the-odds-api.com/v4/sports/%s/events?%s'%(sp,urllib.parse.urlencode(dict(apiKey=key)))
        for tr in (1,2,3):
            try:
                r=urllib.request.urlopen(u,timeout=40); d=json.loads(r.read().decode()); out+= [parse(e['commence_time']) for e in d]
                try: rem.append(int(r.headers.get('x-requests-remaining')))
                except Exception: pass
                break
            except Exception as e:
                if tr==3: return None,None
                time.sleep(2)
    return out,(min(rem) if rem else None)
def failed_recently(now):
    # Any failed or timed-out run of this workflow in the last 30 minutes -> back off. Needs GH_TOKEN.
    # If the run list cannot be read at all we back off too (fail closed): better a stale page than a pull loop.
    try:
        for st in ('failure','timed_out'):
            v=subprocess.run(['gh','run','list','--workflow','refresh.yml','--status',st,'--limit','5','--json','createdAt'],capture_output=True,text=True,timeout=30)
            if v.returncode!=0: return True
            for r in json.loads(v.stdout):
                if (now-parse(r['createdAt'])).total_seconds()<BACKOFF_MIN*60: return True
    except Exception: return True
    return False
def last_pull():
    try:
        v=subprocess.run(['git','log','-1','--format=%ct','--','auto/last_pull.txt'],capture_output=True,text=True,timeout=30).stdout.strip()
        return dt.datetime.fromtimestamp(int(v),dt.timezone.utc) if v else None
    except Exception: return None
if __name__=='__main__':
    key=(os.environ.get('ODDS_API_KEY') or '').strip()
    if not key: print('GATE: no odds key available (secret not set)'); run,tier,need,age=False,'nokey',0,None
    else:
        now=dt.datetime.now(dt.timezone.utc); force=os.environ.get('FORCE')=='true'
        starts,credits=events(key)
        run,tier,need,age=decide(now,last_pull(),starts,force,failed_recently(now),credits)
        print('GATE: credits left %s'%('unknown' if credits is None else credits))
    msg='GATE: tier=%s need>=%s min, last pull %s min ago -> %s'%(tier,need,'unknown' if age is None else round(age),'RUN' if run else 'skip'); print(msg)
    o=os.environ.get('GITHUB_OUTPUT')
    if o: open(o,'a').write('run=%s\ntier=%s\n'%('true' if run else 'false',tier))
