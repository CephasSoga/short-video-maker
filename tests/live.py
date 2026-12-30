"""One real video with the real service, through the app. Informational: the free queue is sometimes too busy. The key comes from AGNES."""
import json,urllib.request,time,os
r=json.load(open(os.environ['D']+'/running.json'))
def api(p,d=None):
    q=urllib.request.Request(f"http://127.0.0.1:{r['port']}"+p,data=None if d is None else json.dumps(d).encode(),headers={'X-Token':r['token']})
    try:return json.load(urllib.request.urlopen(q))
    except urllib.error.HTTPError as e:return json.load(e)
print('connected:',api('/api/key',{'key':os.environ['AGNES']}).get('connected'))
api('/api/make',{"prompt":"Un boulanger fatigué découvre un petit dragon endormi dans le four à pain. Drôle et tendre.","kind":"film","talk":"light","style":"cartoon3d","shape":"tall","lang":"fr","voice":0,"music":"happy","captions":True,"seconds":30})
e=time.time()+int(os.environ.get('LIMIT','1500'));seen='';j={}
while time.time()<e:
    j=api('/api/state')['job']
    if not j:break
    t=j['stage']+' '+j['detail']
    if t!=seen:print(time.strftime('%X'),t,flush=True);seen=t
    if j['status']!='working':break
    time.sleep(1)
if j:print(j['status'],j['error'],j['result'],j['note']);print('\n'.join(str(x) for x in j['shots']))
api('/api/key',{'remove':True})
