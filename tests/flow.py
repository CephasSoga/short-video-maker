"""Failure, retry, cancel, key and shape checks against the running app."""
import json,urllib.request,time,sys,os,subprocess
r=json.load(open(os.environ['D']+'/running.json'));B=f"http://127.0.0.1:{r['port']}"
def api(p,d=None):
    q=urllib.request.Request(B+p,data=None if d is None else json.dumps(d).encode(),headers={'X-Token':r['token']})
    try:return json.load(urllib.request.urlopen(q))
    except urllib.error.HTTPError as e:return json.load(e)
def mode(m):urllib.request.urlopen('http://127.0.0.1:8901/mode/'+m).read()
def wait(t=240):
    e=time.time()+t
    while time.time()<e:
        j=api('/api/state')['job']
        if j['status']!='working':return j
        time.sleep(.3)
    return j
O={"prompt":"This is one sentence about the sea and the sky. Here is another about the wind, slow and warm.","own":True,"style":"anime","shape":"square","lang":"en","voice":2,"music":"calm","captions":True,"seconds":30}
api('/api/make',{**O,"prompt":"word "*400});j=wait();print('too long:',j['error'])
mode('down');api('/api/make',O);j=wait();print('service down:',j['status'],'|',j['error']);jid=j['id']
mode('ok');api('/api/retry',{});print('busy while working:',api('/api/make',O).get('error'));j=wait();print('retry:',j['status'],j['id']==jid,j['result'])
api('/api/make',{**O,"own":False,"seconds":60,"shape":"wide"});time.sleep(6);api('/api/cancel',{});j=wait(10);print('cancel:',j['status'],os.listdir(os.environ['D']+'/jobs'))
print('key:',api('/api/key',{"account":"a"*32,"token":"goodgoodgoodgoodgoodgood"}).get('key'))
api('/api/make',{**O,"own":False,"seconds":15,"shape":"wide","lang":"fr","voice":0,"music":"epic"});j=wait();print('keyed:',j['status'],j['error'],j['result'],open(os.environ['D']+'/usage.json').read())
print('path escape:',api('/video/..%2F..%2Fd3%2Fsettings.json?t='+r['token']))
for f in os.listdir(os.environ['V']):
    if f.endswith('mp4'):print(f,[l.strip()[:110] for l in subprocess.run([os.environ['F'],'-i',os.path.join(os.environ['V'],f)],capture_output=True,encoding='utf-8',errors='replace').stderr.splitlines() if 'Video:' in l or 'Duration' in l])
api('/api/key',{'remove':True})
assert j['status']=='done',j
