# Joe's Tips automatic refresh, step 1: pull -> build data -> patch the page. Writes auto/index_new.html and auto/report.json.
# Usage: python3 PGD_auto_build_v1.py   (run from anywhere; paths are relative to this file)
# v2 (2026-12-13): key comes from the ODDS_API_KEY environment variable (GitHub secret) or, on the PC, ../../PGD_odds_key.txt. Never printed or written anywhere.
import json,os,re,sys,time,html,statistics as st,datetime as dt,urllib.request,urllib.parse
from zoneinfo import ZoneInfo
PT=ZoneInfo('America/Los_Angeles'); HERE=os.path.dirname(os.path.abspath(__file__)); JR=os.path.abspath(HERE+'/../..')
RAW=HERE+'/raw'; os.makedirs(RAW,exist_ok=True); KEY=(os.environ.get('ODDS_API_KEY') or open(JR+'/PGD_odds_key.txt').read()).strip()
if not KEY: print('BUILD FAILED: no odds key'); sys.exit(1)
ST={r['team']:r for r in json.load(open(HERE+'/../PGD_stadiums_2026-12-13_v1.json'))}
OK={'draftkings':'DraftKings','fanduel':'FanDuel','betmgm':'BetMGM','williamhill_us':'Caesars','betrivers':'BetRivers','fanatics':'Fanatics'}
HOME={'draftkings':'https://sportsbook.draftkings.com','fanduel':'https://sportsbook.fanduel.com','betmgm':'https://sports.betmgm.com','williamhill_us':'https://www.caesars.com/sportsbook-and-casino','betrivers':'https://www.betrivers.com','fanatics':'https://sportsbook.fanatics.com'}
def die(m): print('BUILD FAILED:',m); sys.exit(1)
def api(path,**q):
    q['apiKey']=KEY; u='https://api.the-odds-api.com/v4/'+path+'?'+urllib.parse.urlencode(q)
    for tr in (1,2,3):
        try:
            r=urllib.request.urlopen(u,timeout=90); return json.loads(r.read().decode()),r.headers.get('x-requests-remaining')
        except Exception as e:
            err=str(e).replace(KEY,'***'); time.sleep(3)
    die('odds feed '+path+': '+err)
now=dt.datetime.now(dt.timezone.utc).replace(microsecond=0); pulled=now
# owner rule 2026-12-13: a game stays listed while the odds feed still carries prices for it (from first price until the books take it down); no clock cutoff
def priced(g): return bool(g.get('bookmakers'))
tag=now.strftime('%Y%m%dT%H%M%SZ'); base=dict(regions='us',markets='h2h,spreads,totals',oddsFormat='american',includeLinks='true')
live={}
for sp in ('americanfootball_nfl','basketball_nba','icehockey_nhl'):
    live[sp],rem=api('sports/%s/odds'%sp,**base)
def tz(s): return dt.datetime.fromisoformat(s.replace('Z','+00:00'))
# NFL window: from the first game still priced in the feed through Monday night of that game week
nfl_up=sorted([g for g in live['americanfootball_nfl'] if priced(g)],key=lambda g:g['commence_time'])
nfl_games=[]; mon_snap=None
if nfl_up:
    first=tz(nfl_up[0]['commence_time']).astimezone(PT); d=first.date(); k=(1-d.weekday())%7 or 7
    end=dt.datetime.combine(d+dt.timedelta(days=k),dt.time(0,0),tzinfo=PT)
    nfl_games=[g for g in nfl_up if tz(g['commence_time'])<end]
    m=pulled
    while not (m.weekday()==0 and m.replace(hour=17,minute=0,second=0)<=pulled): m=m-dt.timedelta(days=1)
    mon_ts=m.replace(hour=17,minute=0,second=0).strftime('%Y-%m-%dT%H:%M:%SZ')
    mon_snap,_=api('historical/sports/americanfootball_nfl/odds',date=mon_ts,**base)
past=(pulled-dt.timedelta(hours=24)).strftime('%Y-%m-%dT%H:%M:%SZ'); hist={}
for sp in ('basketball_nba','icehockey_nhl'): hist[sp],rem=api('historical/sports/%s/odds'%sp,date=past,**base)
json.dump(dict(pulled_at=pulled.strftime('%Y-%m-%dT%H:%M:%SZ'),live=live,hist=hist,mon_snap=mon_snap),open(RAW+'/raw_%s.json'%tag,'w'))
def collect(g):
    d={}
    for b in g['bookmakers']:
        if b['key'] not in OK: continue
        for m in b['markets']:
            for o in m['outcomes']: d.setdefault((m['key'],o['name']),[]).append(dict(book=b['key'],point=o.get('point'),price=o['price'],link=b.get('link')))
    return d
def med(dd,key):
    v=[r['point'] for r in dd.get(key,[]) if r['point'] is not None]; return st.median(v) if v else None
def medp(dd,key):
    v=[r['price'] for r in dd.get(key,[])]; return st.median(v) if v else None
def fmt(x): s='%g'%x; return ('+'+s) if x>0 else s
def mkm(g,d,h,a):
    MK=[('sa',('spreads',a)),('sh',('spreads',h)),('ma',('h2h',a)),('mh',('h2h',h)),('ov',('totals','Over')),('un',('totals','Under'))]
    return {k:[[r['book'],r['point'],r['price'],(r['link'] if (r['link'] and '{' not in r['link']) else HOME[r['book']])] for r in d.get(key,[])] for k,key in MK}
def get(u):
    for tr in (1,2):
        try: return json.load(urllib.request.urlopen(urllib.request.Request(u,headers={'User-Agent':'joes-tips-weather','Accept':'application/geo+json'}),timeout=25))
        except Exception as e: err=e; time.sleep(2)
    raise err
out={'NFL':[],'NBA':[],'NHL':[]}; wxupd=[]; wxfail=[]
mon={g['id']:g for g in (mon_snap or {}).get('data',[])}
SHORT=lambda n:n.split(' ')[-1] if n not in('Washington Commanders',) else 'Commanders'
for g in nfl_games:
    t=tz(g['commence_time']); h,a=g['home_team'],g['away_team']; d=collect(g); sc=0; why=''; old=None if t<=pulled else mon.get(g['id'])  # live game: no 'moved' flag (live prices are not comparable)
    s=ST.get(h)
    if not s: die('no stadium for '+h)
    if old:
        od=collect(old); s0,s1=med(od,('spreads',h)),med(d,('spreads',h)); t0,t1=med(od,('totals','Over')),med(d,('totals','Over')); parts=[]
        if s0 is not None and s1 is not None and abs(s1-s0)>=0.75: parts.append('Spread %s %s to %s'%(SHORT(h),fmt(s0),fmt(s1))); sc+=abs(s1-s0)
        if t0 is not None and t1 is not None and abs(t1-t0)>=1.25: parts.append('Total %g to %g'%(t0,t1)); sc+=abs(t1-t0)
        if parts: why='<b>Moved since Mon:</b> '+html.escape('; '.join(parts))+'. <span class="nr">Reason not confirmed.</span>'
    if s['roof']=='Open':
        wx=dict(stad=s['stadium'],lat=s['lat'],lon=s['lon'],roof='Open')
        try:
            p=get('https://api.weather.gov/points/%.4f,%.4f'%(s['lat'],s['lon']))['properties']; hp=get(p['forecastHourly'])['properties']; best=None
            for per in hp['periods']:
                if dt.datetime.fromisoformat(per['startTime'])<=t<dt.datetime.fromisoformat(per['endTime']): best=per
            if not best: raise ValueError('kickoff hour not in forecast')
            upd=hp.get('updateTime') or hp.get('generatedAt')
            wx.update(temp=best['temperature'],wind=best['windSpeed'],dir=best['windDirection'],pop=(best.get('probabilityOfPrecipitation') or {}).get('value'),sf=best['shortForecast'],upd=upd); wxupd.append(tz(upd))
        except Exception as e: wxfail.append(h)   # no weather shown for this game; nothing is invented
        time.sleep(0.5)
    else: wx=dict(stad=s['stadium'],lat=s['lat'],lon=s['lon'],roof='Fixed')
    e=dict(wx=wx,a=SHORT(a),h=SHORT(h),ko=t.astimezone(PT).strftime('%a %-I:%M %p PT'),why=why,sc=sc,t=t.isoformat(),m=mkm(g,d,h,a))
    if not old: e['cmp']=0
    out['NFL'].append(e)
out['NFL'].sort(key=lambda x:(-x['sc'],x['t']))
snapmap={}
for sp,hh in hist.items():
    for g in hh['data']: snapmap[g['id']]=g
today=pulled.astimezone(PT).date()-dt.timedelta(days=1); last=pulled.astimezone(PT).date()+dt.timedelta(days=1)
for sp,lg in (('basketball_nba','NBA'),('icehockey_nhl','NHL')):
    for g in sorted(live[sp],key=lambda g:g['commence_time']):
        t=tz(g['commence_time'])
        if not priced(g) or not (today<=t.astimezone(PT).date()<=last): continue
        h,a=g['home_team'],g['away_team']; d=collect(g); old=None if t<=pulled else snapmap.get(g['id']); parts=[]
        if old:
            od=collect(old); t0,t1=med(od,('totals','Over')),med(d,('totals','Over'))
            if lg=='NBA':
                s0,s1=med(od,('spreads',h)),med(d,('spreads',h))
                if s0 is not None and s1 is not None and abs(s1-s0)>=1.5: parts.append('Spread %s %s to %s'%(h,fmt(s0),fmt(s1)))
                if t0 is not None and t1 is not None and abs(t1-t0)>=2.5: parts.append('Total %g to %g'%(t0,t1))
            else:
                if t0 is not None and t1 is not None and abs(t1-t0)>=0.5: parts.append('Total %g to %g'%(t0,t1))
                for team in (a,h):
                    m0,m1=medp(od,('h2h',team)),medp(d,('h2h',team))
                    if m0 is not None and m1 is not None and abs(m1-m0)>=25: parts.append('%s moneyline %s to %s'%(team,'%+d'%m0,'%+d'%m1))
        why=('<b>Moved since yesterday:</b> '+html.escape('; '.join(parts))+'. <span class="nr">Reason not confirmed.</span>') if parts else None
        e=dict(wx={'roof':'Indoors'},a=a,h=h,ko='',why=why,sc=0,t=t.isoformat(),m=mkm(g,d,h,a))
        if not old: e['cmp']=0
        out[lg].append(e)
# ---- patch the page
pg=open(HERE+'/base_index.html').read(); dec=json.JSONDecoder()
def swap(pg,start_tok,arr):
    i=pg.index(start_tok)+len(start_tok); _,e=dec.raw_decode(pg[i:]); return pg[:i]+json.dumps(arr,separators=(',',':'))+pg[i+e:]
pg=swap(pg,'const NFLDATA=',out['NFL']); lg_i=pg.index('const LGS=')
i=pg.index('NBA:[',lg_i)+4; _,e=dec.raw_decode(pg[i:]); pg=pg[:i]+json.dumps(out['NBA'],separators=(',',':'))+pg[i+e:]
i=pg.index('NHL:[',i)+4; _,e=dec.raw_decode(pg[i:]); pg=pg[:i]+json.dumps(out['NHL'],separators=(',',':'))+pg[i+e:]
def stamp(x): return x.astimezone(PT).strftime('%a %b %-d, %-I:%M %p PT')
PS=stamp(pulled); ts=lambda x:x.astimezone(PT).strftime('%-I:%M %p')
pg,n=re.subn(r'([Pp]rices pulled )[A-Z][a-z]{2} [A-Z][a-z]{2} \d{1,2}, \d{1,2}:\d{2} [AP]M PT',lambda m:m.group(1)+PS,pg)
if n!=6: die('expected 6 price stamps in the page, found %d'%n)
SN=stamp(tz(list(hist.values())[0]['timestamp']))
pg,n=re.subn(r'(saved snapshot from )[A-Z][a-z]{2} [A-Z][a-z]{2} \d{1,2}, \d{1,2}:\d{2} [AP]M PT',lambda m:m.group(1)+SN,pg)
if n!=1: die('snapshot stamp count %d'%n)
if wxupd: wtxt='pulled %s; the weather service last updated these forecasts %s (it changes; this page shows that pull)'%(PS,('at '+ts(min(wxupd))+' PT') if ts(min(wxupd))==ts(max(wxupd)) else 'between %s and %s PT'%(ts(min(wxupd)),ts(max(wxupd))))
else: wtxt='pulled %s; no kickoff forecast was available for the open-air games on this pull, so none is shown (it changes; this page shows that pull)'%PS
pg,n=re.subn(r'(kickoff hour, )pulled [^()]*? \(it changes; this page shows that pull\)',lambda m:m.group(1)+wtxt,pg)
if n!=1: die('weather note count %d'%n)
open(HERE+'/index_new.html','w').write(pg)
rep=dict(pulled_at=pulled.strftime('%Y-%m-%dT%H:%M:%SZ'),stamp=PS,raw='raw/raw_%s.json'%tag,counts={k:len(v) for k,v in out.items()},weather_failed=wxfail,credits_left=rem)
json.dump(rep,open(HERE+'/report.json','w'),indent=1); print('BUILD OK',json.dumps(rep))
