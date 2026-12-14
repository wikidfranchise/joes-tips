# v2 (2026-12-13): empty-NBA crash fixed; checks team names, start time and link domains. Joe's Tips automatic refresh, step 2: independent check. Does NOT import the builder. Reads index_new.html, report.json and the raw feed
# it names, recomputes what the page must contain, and exits 1 (with the reasons) if anything is off. Publish only when this exits 0.
import json,os,re,subprocess,sys,datetime as dt,statistics as st
from zoneinfo import ZoneInfo
PT=ZoneInfo('America/Los_Angeles'); H=os.path.dirname(os.path.abspath(__file__))
fails=[]; checks=0
def chk(ok,msg):
    global checks; checks+=1
    if not ok: fails.append(msg)
rep=json.load(open(H+'/report.json')); raw=json.load(open(H+'/'+rep['raw'])); page=open(H+'/index_new.html').read()
stad={r['team']:r for r in json.load(open(H+'/../PGD_stadiums_2026-12-13_v1.json'))}
SIX={'draftkings','fanduel','betmgm','williamhill_us','betrivers','fanatics'}
tz=lambda s:dt.datetime.fromisoformat(s.replace('Z','+00:00'))
pulled=tz(raw['pulled_at']); GRACE=dt.timedelta(hours=4); dec=json.JSONDecoder()
def arr(tok,frm=0):
    i=page.index(tok,frm)+len(tok); v,e=dec.raw_decode(page[i:]); return v,i+e
NFL,_=arr('const NFLDATA='); j=page.index('const LGS=')
# NBA/NHL arrays are decoded below starting at the '[' (v2: stray first decode removed, it crashed on an empty NBA list)
def arr2(tok,frm):
    i=page.index(tok,frm)+len(tok)-1; v,e=dec.raw_decode(page[i:]); return v,i+e
NBA,e1=arr2('NBA:[',j); NHL,e2=arr2('NHL:[',e1)
# --- rebuild expected game lists from the raw feed
def games(sp): return raw['live'][sp]
exp_nfl=[]
up=sorted([g for g in games('americanfootball_nfl') if tz(g['commence_time'])>pulled-GRACE],key=lambda g:g['commence_time'])
if up:
    f=tz(up[0]['commence_time']).astimezone(PT).date(); k=(1-f.weekday())%7 or 7
    end=dt.datetime.combine(f+dt.timedelta(days=k),dt.time(0,0),tzinfo=PT)
    exp_nfl=[g for g in up if tz(g['commence_time'])<end]
today=(pulled-GRACE).astimezone(PT).date(); tomorrow=pulled.astimezone(PT).date()+dt.timedelta(days=1)
def exp_day(sp): return [g for g in games(sp) if tz(g['commence_time'])>pulled-GRACE and today<=tz(g['commence_time']).astimezone(PT).date()<=tomorrow]
def key(g): return (g['commence_time'])
def pkey(e): return e['t'].replace('+00:00','Z')
chk(len(NFL)==len(exp_nfl),'NFL game count page %d expected %d'%(len(NFL),len(exp_nfl)))
chk(len(NBA)==len(exp_day('basketball_nba')),'NBA game count page %d expected %d'%(len(NBA),len(exp_day('basketball_nba'))))
chk(len(NHL)==len(exp_day('icehockey_nhl')),'NHL game count page %d expected %d'%(len(NHL),len(exp_day('icehockey_nhl'))))
def cells(g):
    c={}
    for b in g['bookmakers']:
        if b['key'] not in SIX: continue
        for m in b['markets']:
            for o in m['outcomes']: c[(m['key'],o['name'],b['key'])]=(o.get('point'),o['price'])
    return c
MKS=[('sa','spreads','a'),('sh','spreads','h'),('ma','h2h','a'),('mh','h2h','h'),('ov','totals','Over'),('un','totals','Under')]
BOOKDOM=('draftkings.com','fanduel.com','betmgm.com','caesars.com','betrivers.com','fanatics.com')
def check_game(label,e,g):
    c=cells(g); seen=set()
    chk(g['away_team'].endswith(e['a']) and g['home_team'].endswith(e['h']),label+' team names differ from the feed: '+g['away_team']+' / '+g['home_team'])
    chk(e['t'].replace('+00:00','Z')==g['commence_time'],label+' start time differs from the feed')
    if label.startswith('NFL'):
        kt=tz(g['commence_time']).astimezone(PT); chk(e['ko']==kt.strftime('%a ')+str(int(kt.strftime('%I')))+kt.strftime(':%M %p')+' PT',label+' kickoff text %s does not match start time'%e['ko'])
    for k,mk,who in MKS:
        name={'a':g['away_team'],'h':g['home_team']}.get(who,who)
        for row in e['m'][k]:
            book,pt,pr,link=row; chk(book in SIX,label+' extra book '+book)
            want=c.get((mk,name,book)); chk(want is not None and want[0]==pt and want[1]==pr,'%s %s %s page %s/%s raw %s'%(label,k,book,pt,pr,want)); seen.add((mk,name,book))
            chk(isinstance(link,str) and link.startswith('https://') and '{' not in link,label+' bad link '+str(link)[:40])
            chk(isinstance(link,str) and link.startswith('https://') and any((link.split('/')[2]==d or link.split('/')[2].endswith('.'+d)) for d in BOOKDOM),label+' link goes to an unexpected site '+str(link)[:50])
    for kk in c: chk(kk in seen,label+' raw has %s but the page lacks it'%(kk,))
med=lambda v:st.median(v) if v else None
def md(cs,mk,name,idx): return med([v[idx] for (m,n,b),v in cs.items() if m==mk and n==name and v[idx] is not None])
def moved(lg,g,old):
    if not old: return None
    a,h=g['away_team'],g['home_team']; n,o=cells(g),cells(old); out=[]
    if lg=='NFL':
        s0,s1=md(o,'spreads',h,0),md(n,'spreads',h,0); t0,t1=md(o,'totals','Over',0),md(n,'totals','Over',0)
        if s0 is not None and s1 is not None and abs(s1-s0)>=0.75: out.append('spread')
        if t0 is not None and t1 is not None and abs(t1-t0)>=1.25: out.append('total')
    elif lg=='NBA':
        s0,s1=md(o,'spreads',h,0),md(n,'spreads',h,0); t0,t1=md(o,'totals','Over',0),md(n,'totals','Over',0)
        if s0 is not None and s1 is not None and abs(s1-s0)>=1.5: out.append('spread')
        if t0 is not None and t1 is not None and abs(t1-t0)>=2.5: out.append('total')
    else:
        t0,t1=md(o,'totals','Over',0),md(n,'totals','Over',0)
        if t0 is not None and t1 is not None and abs(t1-t0)>=0.5: out.append('total')
        for team in (a,h):
            m0,m1=md(o,'h2h',team,1),md(n,'h2h',team,1)
            if m0 is not None and m1 is not None and abs(m1-m0)>=25: out.append('ml')
    return out
monmap={g['id']:g for g in (raw.get('mon_snap') or {}).get('data',[])}
def hmap(sp): return {g['id']:g for g in raw['hist'][sp]['data']}
for lg,L,exp,old_of in (('NFL',NFL,exp_nfl,lambda g:monmap.get(g['id'])),('NBA',NBA,exp_day('basketball_nba'),lambda g:hmap('basketball_nba').get(g['id'])),('NHL',NHL,exp_day('icehockey_nhl'),lambda g:hmap('icehockey_nhl').get(g['id']))):
    byt={}
    for g in exp: byt[(tz(g['commence_time']).isoformat(),g['home_team'].split(' ')[-1] if lg=='NFL' else g['home_team'])]=g
    for e in L:
        g=byt.get((e['t'],e['h']))
        chk(g is not None,'%s %s at %s is not an expected game'%(lg,e['a'],e['h']))
        if g is None: continue
        lab='%s %s@%s'%(lg,e['a'],e['h']); check_game(lab,e,g)
        old=None if tz(g['commence_time'])<=pulled else old_of(g); mv=moved(lg,g,old)
        chk(bool(e['why'])==bool(mv),'%s moved flag page %s expected %s'%(lab,bool(e['why']),mv))
        chk((e.get('cmp')==0)==(old is None),'%s cmp flag wrong'%lab)
        if lg=='NFL':
            s=stad[g['home_team']]; w=e['wx']; chk(w['lat']==s['lat'] and w['lon']==s['lon'] and w['stad']==s['stadium'],lab+' stadium mismatch')
            chk((w['roof']=='Open')==(s['roof']=='Open'),lab+' roof mismatch')
            if w['roof']=='Open' and 'temp' in w: chk(-30<=w['temp']<=125 and w['sf'] and w['upd'] and tz(w['upd'])<=pulled+dt.timedelta(minutes=5) and tz(w['upd'])>pulled-dt.timedelta(days=2),lab+' weather out of range or stale: %s'%w)
        else: chk(e['wx']=={'roof':'Indoors'},lab+' wx should be indoors only')
        chk(e['ko']=='' if lg!='NFL' else bool(e['ko']),lab+' ko field')
# --- page text
PS=pulled.astimezone(PT).strftime('%a %b %-d, %-I:%M %p PT')
chk(len(re.findall(r'[Pp]rices pulled '+re.escape(PS),page))==6,'pull stamp not in all 6 places')
for m in re.findall(r'[Pp]rices pulled ([A-Z][a-z]{2} [A-Z][a-z]{2} \d{1,2}, \d{1,2}:\d{2} [AP]M PT)',page): chk(m==PS,'stale stamp '+m)
chk(rep['stamp']==PS,'report stamp differs')
chk('NFL week 14' not in page,'old hard-coded week label still present')
# --- JavaScript still valid
scripts=re.findall(r'<script[^>]*>(.*?)</script>',page,re.S); open('/tmp/_auto_all.js','w').write('\n;\n'.join(scripts))
r=subprocess.run(['node','--check','/tmp/_auto_all.js'],capture_output=True,text=True); chk(r.returncode==0,'JavaScript syntax error: '+r.stderr[:200])
chk(150000<len(page)<400000,'page size %d outside normal range'%len(page))
chk(page.count('<!-- OPEN-DURING-CONSTRUCTION SIGN BEGIN')==1 or 'ucSign' in page,'construction sign missing')
print('VERIFY',('FAILED: '+str(len(fails))+' problems out of '+str(checks)+' checks') if fails else 'PASSED: %d checks'%checks)
for f in fails[:25]: print('  -',f)
sys.exit(1 if fails else 0)
