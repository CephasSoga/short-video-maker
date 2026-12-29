"""One real video using only the live free services, no key. Informational: the free queue is sometimes too busy."""
import json,urllib.request,time,os
r=json.load(open(os.environ['D']+'/running.json'))
def api(p,d=None):
    q=urllib.request.Request(f"http://127.0.0.1:{r['port']}"+p,data=None if d is None else json.dumps(d).encode(),headers={'X-Token':r['token']})
    try:return json.load(urllib.request.urlopen(q))
    except urllib.error.HTTPError as e:return json.load(e)
api('/api/make',{"prompt":"A tired baker finds a dragon asleep in the bread oven. Funny and warm.","style":"cartoon3d","shape":"tall","lang":"en","voice":0,"music":"happy","captions":True,"seconds":15})
e=time.time()+int(os.environ.get('LIMIT','840'));seen=''
while time.time()<e:
    j=api('/api/state')['job'];t=j['stage']+' '+j['detail']
    if t!=seen:print(time.strftime('%X'),t,flush=True);seen=t
    if j['status']!='working':break
    time.sleep(1)
print(j['status'],j['error'],j['result']);print('\n'.join(j['scenes']))
