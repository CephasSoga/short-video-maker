"""Stand-in for the online services, including their failures. Usage: mock.py port gap ffmpeg"""
import http.server,json,time,io,urllib.parse,sys,re,base64,subprocess,tempfile,os,hashlib
import numpy as np
from PIL import Image,ImageDraw
PORT,GAP,FF=int(sys.argv[1]),float(sys.argv[2]),sys.argv[3];ME=f'http://127.0.0.1:{PORT}'
last={'i':0,'v':0};n={'i':0,'t':0,'v':0,'s':0};MODE={'m':'ok'};FILES={};CLIPS={};SETUP=open(os.environ['SETUP'],'rb').read() if os.environ.get('SETUP') else b'not a real installer'*1000
BASE="The old keeper lights the lamp again tonight, and far below the waves something enormous begins to sing back to him softly through the dark".split()
def picture(w,h,seed):
    r=np.random.default_rng(seed);im=Image.new('RGB',(w,h));d=ImageDraw.Draw(im)
    for y in range(h): d.line([0,y,w,y],fill=(int(250-150*y/h),int(140+40*y/h),int(90+130*y/h)))
    d.ellipse([w*.55,h*.1,w*.85,h*.1+w*.3],fill=(255,240,190))
    for k in range(4):
        c=(40+k*5,70-k*12,90-k*15);pts=[(0,h)]+[(x,h*(.45+.12*k)+r.uniform(-.07,.07)*h) for x in range(0,w+90,90)]+[(w,h)];d.polygon(pts,fill=c)
    x=w*r.uniform(.3,.6);d.ellipse([x-60,h*.6,x+60,h*.6+120],fill=(230,190,150));d.rectangle([x-80,h*.6+120,x+80,h],fill=(180,40,50))
    b=io.BytesIO();im.save(b,'JPEG');return b.getvalue()
def clip(still,w,h,secs,side,sound):
    d=tempfile.mkdtemp();open(d+'/a.jpg','wb').write(still);vf=f"scale={int(w*1.2)}:-2,crop={w}:{h}:'(iw-ow)*t/{secs}':'(ih-oh)/2'"+(',transpose=1' if side else '')
    a=[FF,'-loglevel','error','-loop','1','-framerate','24','-i',d+'/a.jpg']+(['-f','lavfi','-i','sine=330'] if sound else [])+['-t',str(secs),'-vf',vf,'-c:v','libx264','-preset','ultrafast','-pix_fmt','yuv420p',d+'/o.mp4']
    subprocess.run(a,check=True,stdin=subprocess.DEVNULL);return open(d+'/o.mp4','rb').read()
class H(http.server.BaseHTTPRequestHandler):
    def log_message(s,*a):pass
    def o(s,c,b,ct='application/json',ra=None):
        if not isinstance(b,bytes):b=json.dumps(b).encode()
        s.send_response(c);s.send_header('Content-Type',ct);s.send_header('Content-Length',str(len(b)))
        if ra:s.send_header('Retry-After',str(ra))
        s.end_headers();s.wfile.write(b)
    def do_GET(s):
        u=urllib.parse.urlsplit(s.path);q=dict(urllib.parse.parse_qsl(u.query))
        if s.path.startswith('/mode/'):MODE['m']=s.path[6:];return s.o(200,b'ok')
        if u.path=='/release':
            v='1.9.0' if MODE['m']!='newer' else '9.1.0';d=hashlib.sha256(SETUP if not os.environ.get('BADSUM') else b'x').hexdigest()
            return s.o(200,{"tag_name":"v"+v,"body":"## Français\n- Des scènes plus longues\n- Un nouveau style, « Marionnettes »\n\n## English\n- Longer scenes\n- A new look, “Puppets”\n","assets":[{"name":"Short.Video.Maker.Setup.exe","size":len(SETUP),"digest":"sha256:"+d,"browser_download_url":ME+"/setup.exe"}]})
        if u.path=='/setup.exe':return s.o(200,SETUP,'application/octet-stream')
        if u.path.startswith('/f/'):return s.o(200,FILES[u.path[3:]],'application/octet-stream')
        if u.path=='/agnesapi':
            if s.headers.get('Authorization')!='Bearer sk-goodgoodgoodgoodgood':return s.o(401,{"error":"key"})
            c=CLIPS[q['video_id']];age=time.time()-c['t']
            if age<GAP*4:return s.o(200,{"status":"in_progress","progress":40})
            if c['bad']:return s.o(200,{"status":"failed","error":{"message":"generation failed"}})
            if 'file' not in c:
                k=f"v{len(FILES)}.mp4";FILES[k]=clip(*c['a']);c['file']=ME+'/f/'+k
            return s.o(200,{"status":"completed","url":c['file']})
        n['i']+=1
        if MODE['m']=='down':return s.o(503,b'busy')
        if time.time()-last['i']<GAP:return s.o(402,{"error":"slow down"},ra=1)
        if n['i']%4==0:return s.o(500,b'oops')
        if n['i']%7==0:return s.o(200,b'<html>not a picture','text/html')
        last['i']=time.time();s.o(200,picture(int(q['width']),int(q['height']),int(q['seed'])),'image/jpeg')
    def do_POST(s):
        d=json.loads(s.rfile.read(int(s.headers['Content-Length'])));au=s.headers.get('Authorization')
        if s.path.startswith('/v1/') and au!='Bearer sk-goodgoodgoodgoodgood':return s.o(401,{"error":{"message":"invalid key"}})
        if MODE['m']=='down':return s.o(503,b'busy')
        if s.path=='/v1/images/generations':
            n['s']+=1;w,h={'9:16':(768,1360),'16:9':(1360,768),'1:1':(1024,1024)}[d['ratio']]
            if n['s']%5==0:return s.o(500,{"error":"oops"})
            k=f"i{len(FILES)}.jpg";FILES[k]=picture(w,h,n['s']);print('still',d['prompt'][:230],d['extra_body'].get('image'),flush=True);return s.o(200,{"data":[{"url":ME+'/f/'+k}]})
        if s.path=='/v1/videos':
            n['v']+=1
            if d['model']=='agnes-video-2.5' and MODE['m']=='poor':return s.o(403,{"code":"insufficient_user_quota","message":"remaining 0.00"})
            if n['v']%5==2 or MODE['m']=='full' and d['model']!='agnes-video-2.5':return s.o(503,{"error":{"code":"video_queue_full","message":"queue is full"}})
            if time.time()-last['v']<GAP:return s.o(429,{"error":{"message":"rate limit"}})
            if 'FORBIDDEN' in d['prompt']:return s.o(400,{"error":{"code":"content_policy_violation"}})
            assert d['model'] in('agnes-video-2.5-flash','agnes-video-2.5') and 4<=int(d['seconds'])<=12 and (d['mode']=='keyframe')==('first_frame' in d),d
            if ('first_frame' in d)==('aspect_ratio' in d):return s.o(400,{"code":"invalid_request","message":"keyframe mode cannot set aspect_ratio"})
            last['v']=time.time();sz=Image.open(io.BytesIO(FILES[d['first_frame'].split('/f/')[1]])).size if d.get('first_frame') else {'9:16':(9,16),'16:9':(16,9),'1:1':(1,1)}[d['aspect_ratio']];w,h=(720,1280) if sz[1]>sz[0] else (1280,704) if sz[0]>sz[1] else (720,720);st=FILES[d['first_frame'].split('/f/')[1]] if d.get('first_frame') else picture(w,h,99)
            k=f"clip{n['v']}";CLIPS[k]={'t':time.time(),'bad':'STUBBORN' in d['prompt'] or MODE['m']=='nofilm','a':(st,w,h,int(d['seconds']),h>w and n['v']%3==0,n['v']%2==0)};print('film',d['model'],d['mode'],d['seconds'],d['prompt'][:300],flush=True);return s.o(200,{"video_id":k,"status":"queued"})
        n['t']+=1;m=d['messages'];u=m[-1]['content'];first=m[1]['content'] if len(m)>1 else ''
        if len(m)==1:return s.o(200,{"choices":[{"message":{"content":"OK"}}]})
        shot=lambda i,say:{"seconds":5,"show":f"Joseph at the lighthouse, scene {i}","move":"FORBIDDEN dance" if i==1 else "He raises the lamp while waves roll","camera":"slow push in","say":say}
        if n['t']%3==1:c='Sure! {"title": broken'
        elif 'Exactly' in first:
            k=int(re.search(r'Exactly (\d+)',first)[1]);w=re.search(r'about (\d+) words per',first);light='says very little' in first
            say=lambda i:" ".join((BASE*3)[i:i+int(w[1])])+"." if w else ("He was never alone." if light and i in(0,k-1) else "")
            c='<think>hm</think>```json\n'+json.dumps({"title":"The Keeper: & the Whale?","look":"Warm painterly look","cast":[{"name":"Joseph","looks":"old man, white beard, yellow coat"}],"shots":[shot(i,say(i)) for i in range(k)],"caption":"He was never alone.","hashtags":["#whale","sea story","cozy"]})+'\n```'
        else:
            k=len(re.findall(r'^\d+\. ',first,re.M));c=json.dumps({"title":"Own words","look":"soft","cast":[],"shots":[shot(i,"") for i in range(k)],"caption":"c","hashtags":["a"]})
        s.o(200,{"choices":[{"message":{"content":c}}]})
http.server.ThreadingHTTPServer(('127.0.0.1',PORT),H).serve_forever()
