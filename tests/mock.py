"""Stand-in for the free online services, including their failures."""
import http.server,json,time,io,urllib.parse,sys,re
import numpy as np
from PIL import Image,ImageDraw
last={'i':0,'t':0};n={'i':0,'t':0};MODE={'m':'ok'}
class H(http.server.BaseHTTPRequestHandler):
    def log_message(s,*a):pass
    def o(s,c,b,ct,ra=None):
        s.send_response(c);s.send_header('Content-Type',ct);s.send_header('Content-Length',str(len(b)))
        if ra:s.send_header('Retry-After',str(ra))
        s.end_headers();s.wfile.write(b)
    def pic(s,w,h,seed):
        r=np.random.default_rng(seed);im=Image.new('RGB',(w,h));d=ImageDraw.Draw(im)
        for y in range(h): d.line([0,y,w,y],fill=(int(250-150*y/h),int(140+40*y/h),int(90+130*y/h)))
        d.ellipse([w*.55,h*.1,w*.85,h*.1+w*.3],fill=(255,240,190))
        for k in range(4):
            c=(40+k*5,70-k*12,90-k*15);pts=[(0,h)]+[(x,h*(.45+.12*k)+r.uniform(-.07,.07)*h) for x in range(0,w+90,90)]+[(w,h)];d.polygon(pts,fill=c)
        x=w*r.uniform(.3,.6);d.ellipse([x-60,h*.6,x+60,h*.6+120],fill=(230,190,150));d.rectangle([x-80,h*.6+120,x+80,h],fill=(180,40,50))
        b=io.BytesIO();im.save(b,'JPEG');return b.getvalue()
    def do_GET(s):
        if s.path.startswith('/mode/'):MODE['m']=s.path[6:];return s.o(200,b'ok','text/plain')
        n['i']+=1;q=dict(urllib.parse.parse_qsl(urllib.parse.urlsplit(s.path).query))
        if MODE['m']=='down':return s.o(503,b'busy','text/plain')
        if time.time()-last['i']<GAP:return s.o(402,b'{"error":"slow down"}','application/json',1)
        if n['i']%4==0:return s.o(500,b'oops','text/plain')
        if n['i']%7==0:return s.o(200,b'<html>not a picture','text/html')
        last['i']=time.time();print('image',s.path[:200],flush=True);s.o(200,s.pic(int(q['width']),int(q['height']),int(q['seed'])),'image/jpeg')
    def do_POST(s):
        d=s.rfile.read(int(s.headers['Content-Length']));n['t']+=1
        if '/ai/run/@cf/black' in s.path:
            if 'Bearer goodgoodgoodgoodgood' not in s.headers['Authorization']:return s.o(401,b'{"success":false}','application/json')
            import base64;print('cf image',flush=True);return s.o(200,json.dumps({"result":{"image":base64.b64encode(s.pic(720,1280,n['t'])).decode()},"success":True}).encode(),'application/json')
        if MODE['m']=='down':return s.o(503,b'busy','text/plain')
        m=json.loads(d)['messages'];u=m[1]['content']
        if n['t']%3==1:c='Sure! {"title": broken'
        elif 'Exactly' in u:
            k=int(re.search(r'Exactly (\d+)',u)[1]);w=int(re.search(r'about (\d+) words per',u)[1])
            base="The old keeper lights the lamp again tonight, and far below the waves something enormous begins to sing back to him softly through the dark".split()
            c='<think>hm</think>```json\n'+json.dumps({"title":"The Keeper: & the Whale?","look":"Warm painterly look","scenes":[{"say":" ".join((base*3)[i:i+w])+".","show":f"lighthouse scene {i}"} for i in range(k)],"caption":"He was never alone.","hashtags":["#whale","sea story","cozy"]})+'\n```'
        else:
            k=len(re.findall(r'^\d+\. ',u,re.M));c=json.dumps({"title":"Own words","look":"soft","show":["a hill"]*k,"caption":"c","hashtags":["a"]})
        r={"choices":[{"message":{"content":c}}]}
        s.o(200,json.dumps({"result":r} if '/ai/run' in s.path else r).encode(),'application/json')
GAP=float(sys.argv[2]);http.server.ThreadingHTTPServer(('127.0.0.1',int(sys.argv[1])),H).serve_forever()
