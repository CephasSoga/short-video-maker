"""Every kind of video, plus failures, continuing, cancelling, keys, languages and updates, against the running app and mock.py."""
import json,urllib.request,urllib.error,time,sys,os,subprocess
r=json.load(open(os.environ['D']+'/running.json'));B=f"http://127.0.0.1:{r['port']}";M='http://127.0.0.1:8901'
def api(p,d=None):
    q=urllib.request.Request(B+p,data=None if d is None else json.dumps(d).encode(),headers={'X-Token':r['token']})
    try:return json.load(urllib.request.urlopen(q))
    except urllib.error.HTTPError as e:return json.load(e)
def mode(m):urllib.request.urlopen(M+'/mode/'+m).read()
def wait(t=420):
    e=time.time()+t
    while time.time()<e:
        j=api('/api/state')['job']
        if j['status']!='working':return j
        time.sleep(.3)
    raise SystemExit('too slow: %s'%j)
def ok(what,c,*x):
    print('ok  ' if c else 'BAD ',what,*x,flush=True)
    if not c:sys.exit(1)
KEY='sk-goodgoodgoodgoodgood'
O={"prompt":"This is one sentence about the sea and the sky. Here is another about the wind, slow and warm.","kind":"film","talk":"light","style":"anime","shape":"tall","lang":"en","voice":2,"music":"calm","captions":True,"seconds":15}
def film(**k):api('/api/make',{**O,**k});return wait()
def media(n):
    t=subprocess.run([os.environ['F'],'-i',os.path.join(os.environ['V'],n)],capture_output=True,encoding='utf-8',errors='replace').stderr;d=t.split('Duration: ')[1][:11];h,m,s=d.split(':');v=[l for l in t.splitlines() if 'Video:' in l][0];return float(m)*60+float(s),v,'Audio:' in t
api('/api/lang',{'lang':'en'});api('/api/key',{'remove':True});P=set(sys.argv[1:])
def part(n):return not P or n in P
if part('limits'):
    ok('film without an account',api('/api/make',O).get('code')=='e_connect')
    ok('bad key',api('/api/key',{'key':'sk-wrongwrongwrongwrong'}).get('code')=='e_keybad');ok('half key',api('/api/key',{'key':'sk'}).get('code')=='e_keyform')
    ok('french',"Agnes n’a pas" in (api('/api/lang',{'lang':'fr'}),api('/api/key',{'key':'sk-wrongwrongwrongwrong'}))[1]['error']);api('/api/lang',{'lang':'en'})
    ok('path escape',api('/video/..%2F..%2Fsettings.json?t='+r['token']).get('error'))
    j=film(kind='pictures',talk='own',prompt='word '*400);ok('too long',j['code']=='e_long',j['error'])
    ok('no update',api('/api/update',{'check':1})['update'] is None);mode('newer');u=api('/api/update',{'check':1})['update'];ok('update found',u['version']=='9.1.0' and u['notes'][0]=='Longer scenes',u)
    api('/api/lang',{'lang':'fr'});ok('french notes',api('/api/state')['update']['notes'][0]=='Des scènes plus longues');api('/api/lang',{'lang':'en'});mode('ok');api('/api/update',{'check':1})
if part('pictures'):
    mode('down');j=film(kind='pictures',talk='own');ok('service down',j['status']=='failed',j['error']);jid=j['id'];mode('ok');api('/api/retry',{});ok('busy',api('/api/make',O).get('error'));j=wait();ok('continue',j['status']=='done' and j['id']==jid,j['result'])
ok('key',api('/api/key',{'key':' "'+KEY+'" '}).get('connected'))
if part('film'):
    j=film();d,v,a=media(j['result']);ok('vertical film',j['status']=='done' and not j['note'] and '1080x1920' in v and a and abs(d-15)<.6,d)
    j=film(shape='wide',lang='fr',voice=0,talk='none',music='none');d,v,a=media(j['result']);ok('wide, no narrator, no music',j['status']=='done' and '1920x1080' in v and abs(d-15)<.6,d,j['error'])
    j=film(shape='square',talk='own',prompt='The lamp is lit. Nobody sees it but the whale.');d,v,a=media(j['result']);ok('square, own words',j['status']=='done' and '1080x1080' in v and d>=14.8,d)
if part('stubborn'):
    mode('nofilm');j=film(talk='full',seconds=15);ok('scenes that cannot be filmed',j['status']=='done' and j['note'],j['note'],j['error']);mode('ok');api('/api/retry',{});j=wait();ok('film them again',j['status']=='done' and not j['note'],j['result'])
if part('full'):
    mode('full');api('/api/make',O);e=time.time()+60
    while not api('/api/state')['job']['full'] and time.time()<e:time.sleep(.3)
    ok('queue full is shown',api('/api/state')['job']['full']);api('/api/finish',{});j=wait();ok('finish with pictures',j['status']=='done' and j['note'],j['note']);mode('ok')
if part('fast'):
    mode('full');api('/api/make',O);e=time.time()+60
    while not api('/api/state')['job']['full'] and time.time()<e:time.sleep(.3)
    s=api('/api/state')['job'];ok('price is known',0<s['cost']<1 and not s['fast'],s['cost']);api('/api/pace',{'fast':True});j=wait();ok('fast filming passes a full queue',j['status']=='done' and not j['note'] and j['fast'])
    mode('poor');j=film(fast=True);ok('no credit',j['code']=='e_balance',j['error']);api('/api/retry',{'fast':False});j=wait();ok('carry on for free',j['status']=='done' and not j['fast'],j['error']);mode('ok')
if part('cancel'):
    api('/api/make',{**O,"seconds":60});time.sleep(4);api('/api/cancel',{});ok('cancel',api('/api/state')['job']['status']=='cancelled');j=film(kind='words',talk='own');ok('words, right after',j['status']=='done',media(j['result'])[0]);ok('nothing left behind',not os.listdir(os.environ['D']+'/jobs'),os.listdir(os.environ['D']+'/jobs'))
    j=film(kind='pictures',talk='light',shape='wide');ok('pictures with an account',j['status']=='done',j['error'])
print('flow passed')
