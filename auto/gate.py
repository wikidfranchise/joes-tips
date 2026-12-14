# Joe's Tips cloud refresh, gate (v2, 2026-12-13: backs off 30 min after a failed run; never runs when the last pull time cannot be read): decides whether this 5-minute tick should pull prices.
# Peak = a game starts within 3 hours -> pull if the last pull is 10+ minutes old.
# Day  = a game started in the last 3.5 hours or starts within 10 hours -> 60 minutes.
# Quiet = anything else -> 180 minutes.  If the schedule cannot be read -> treated as Day (60 minutes), never as Peak.
# The schedule comes from The Odds API events list, which does not use credits. The key comes from ODDS_API_KEY and is never printed.
import json,os,subprocess,sys,time,urllib.request,urllib.parse,datetime as dt
SPORTS=('americanfootball_nfl','basketball_nba','icehockey_nhl')
TOL=2  # minutes of slack for tick jitter
def parse(t): return dt.datetime.strptime(t,'%Y-%m-%dT%H:%M:%SZ').replace(tzinfo=dt.timezone.utc)
BACKOFF_MIN=30
def decide(now,last,starts,force=False,failed_recent=False):
    """now,last: aware datetimes (last may be None); starts: list of aware datetimes or None if unknown. Returns (run,tier,need_min,age_min)."""
    age=None if last is None else (now-last).total_seconds()/60
    if starts is None: tier,need='unknown',60
    else:
        peak=any(dt.timedelta(0)<=s-now<=dt.timedelta(hours=3) for s in starts)
        day=any(dt.timedelta(hours=-3.5)<=s-now<=dt.timedelta(hours=10) for s in starts)
        tier,need=('peak',10) if peak else ('day',60) if day else ('quiet',180)
    if force: return True,tier,need,age
    if failed_recent: return False,'backoff',BACKOFF_MIN,age
    if age is None: return False,'nolast',need,age   # cannot read the last pull time: do nothing rather than risk pulling every tick
    return age>=need-TOL,tier,need,age
def events(key):
    out=[]
    for sp in SPORTS:
        u='https://api.the-odds-api.com/v4/sports/%s/events?%s'%(sp,urllib.parse.urlencode(dict(apiKey=key)))
        for tr in (1,2,3):
            try:
                d=json.loads(urllib.request.urlopen(u,timeout=40).read().decode()); out+= [parse(e['commence_time']) for e in d]; break
            except Exception as e:
                if tr==3: return None
                time.sleep(2)
    return out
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
        v=subprocess.run(['git','log','-1','--format=%ct','--','index.html'],capture_output=True,text=True,timeout=30).stdout.strip()
        return dt.datetime.fromtimestamp(int(v),dt.timezone.utc) if v else None
    except Exception: return None
if __name__=='__main__':
    key=(os.environ.get('ODDS_API_KEY') or '').strip()
    if not key: print('GATE: no odds key available (secret not set)'); run,tier,need,age=False,'nokey',0,None
    else:
        now=dt.datetime.now(dt.timezone.utc); force=os.environ.get('FORCE')=='true'
        run,tier,need,age=decide(now,last_pull(),events(key),force,failed_recently(now))
    msg='GATE: tier=%s need>=%s min, last pull %s min ago -> %s'%(tier,need,'unknown' if age is None else round(age),'RUN' if run else 'skip'); print(msg)
    o=os.environ.get('GITHUB_OUTPUT')
    if o: open(o,'a').write('run=%s\ntier=%s\n'%('true' if run else 'false',tier))
