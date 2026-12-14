# Joe's Tips: sends the freshly built page to the members-only server (so the prices are never published in the public repo).
# Reads auto/index_new.html and auto/report.json. The admin key comes from the JT_ADMIN_TOKEN environment variable (GitHub secret) and is never printed.
import json,os,sys,urllib.request
H=os.path.dirname(os.path.abspath(__file__))
tok=(os.environ.get('JT_ADMIN_TOKEN') or '').strip()
if not tok: print('PUSH FAILED: no admin key'); sys.exit(1)
page=open(H+'/index_new.html').read(); rep=json.load(open(H+'/report.json'))
if len(page)<100000 or 'const NFLDATA=' not in page: print('PUSH FAILED: the built page looks wrong; not sending'); sys.exit(1)
body=json.dumps(dict(stamp=rep['stamp'],pulled_at=rep['pulled_at'],html=page)).encode()
req=urllib.request.Request('https://api.joes.tips/admin/data',data=body,method='PUT',headers={'Authorization':'Bearer '+tok,'Content-Type':'application/json','User-Agent':'pgd-refresh'})
for i in (1,2,3):
    try:
        r=urllib.request.urlopen(req,timeout=60); j=json.loads(r.read().decode())
        if j.get('ok'): print('PUSH OK',len(body),'bytes',rep['stamp']); sys.exit(0)
    except Exception as e: err=type(e).__name__+' '+str(getattr(e,'code',''))
    import time; time.sleep(4)
print('PUSH FAILED:',err); sys.exit(1)
