import sys,os,datetime as dt
sys.path.insert(0,os.path.join(os.path.dirname(__file__),'..','auto'))
from gate import decide
U=dt.timezone.utc; N=dt.datetime(2026,12,13,20,0,tzinfo=U); H=lambda h:dt.timedelta(hours=h); M=lambda m:dt.timedelta(minutes=m)
def t(name,got,want): assert got==want,(name,got,want); print('ok',name)
t('peak 12min old runs',decide(N,N-M(12),[N+H(2)])[:2],(True,'peak'))
t('peak 5min old skips',decide(N,N-M(5),[N+H(2)])[0],False)
t('peak 8min old runs (tolerance)',decide(N,N-M(8),[N+H(2)])[0],True)
t('peak edge 3h',decide(N,N-M(30),[N+H(3)])[1],'peak')
t('just past 3h is day',decide(N,N-M(30),[N+H(3.1)])[1],'day')
t('day 50min skips',decide(N,N-M(50),[N+H(6)])[0],False)
t('day 59min runs',decide(N,N-M(59),[N+H(6)])[0],True)
t('quiet 100min skips',decide(N,N-M(100),[N+H(30)])[0],False)
t('quiet 179 runs',decide(N,N-M(179),[N+H(30)])[0],True)
t('no games at all quiet',decide(N,N-M(10),[])[1],'quiet')
t('game started 1h ago is day',decide(N,N-M(30),[N-H(1)])[1],'day')
t('game started 4h ago is quiet',decide(N,N-M(30),[N-H(4)])[1],'quiet')
t('unknown schedule never peak',decide(N,N-M(30),None)[:2],(False,'unknown'))
t('unknown schedule runs at 60',decide(N,N-M(61),None)[0],True)
t('unreadable last pull never runs',decide(N,None,[N+H(2)])[:2],(False,'nolast'))
t('force runs',decide(N,N-M(1),[N+H(30)],True)[0],True)
t('failed recently backs off even at peak',decide(N,N-M(60),[N+H(2)],False,True)[:2],(False,'backoff'))
t('force beats backoff',decide(N,N-M(60),[N+H(2)],True,True)[0],True)
t('-3.5h edge is day',decide(N,N-M(40),[N-H(3.5)])[1],'day')
t('just past -3.5h is quiet',decide(N,N-M(40),[N-H(3.5)-dt.timedelta(seconds=1)])[1],'quiet')
t('+10h edge is day',decide(N,N-M(40),[N+H(10)])[1],'day')
t('just past +10h is quiet',decide(N,N-M(40),[N+H(10)+dt.timedelta(seconds=1)])[1],'quiet')
t('start exactly now is peak',decide(N,N-M(40),[N])[1],'peak')
t('quiet needs 178',decide(N,N-M(177),[N+H(30)])[0],False)
t('quiet runs at 178',decide(N,N-M(178),[N+H(30)])[0],True)
t('quiet need is 180',decide(N,N-M(10),[N+H(30)])[2],180)
t('day need is 60',decide(N,N-M(10),[N+H(6)])[2],60)
t('peak need is 10',decide(N,N-M(10),[N+H(1)])[2],10)
t('last pull in the future skips',decide(N,N+H(1),[N+H(2)])[0],False)

import subprocess,json,gate
class R:
    def __init__(s,rc,out): s.returncode=rc; s.stdout=out
def fake(by_status,rc=0):
    # by_status: {'failure':[minutes ago...],'timed_out':[...]}
    def run(cmd,**k):
        st=cmd[cmd.index('--status')+1]
        return R(rc,json.dumps([{'createdAt':iso(m)} for m in by_status.get(st,[])]))
    gate.subprocess.run=run
iso=lambda m:(N-M(m)).strftime('%Y-%m-%dT%H:%M:%SZ')
fake({'failure':[5]}); t('failure 5 min ago backs off',gate.failed_recently(N),True)
fake({'timed_out':[5]}); t('timeout 5 min ago backs off',gate.failed_recently(N),True)
fake({'failure':[29]}); t('failure 29 min ago backs off',gate.failed_recently(N),True)
fake({'failure':[45],'timed_out':[90]}); t('old failures do not',gate.failed_recently(N),False)
fake({}); t('no failures',gate.failed_recently(N),False)
fake({},rc=1); t('gh error backs off (fail closed)',gate.failed_recently(N),True)
def boom(cmd,**k): raise FileNotFoundError('gh')
gate.subprocess.run=boom; t('gh missing backs off (fail closed)',gate.failed_recently(N),True)
t('backoff length is 30',gate.BACKOFF_MIN,30)
t('unknown schedule need is 60',decide(N,N-M(10),None)[2],60)
