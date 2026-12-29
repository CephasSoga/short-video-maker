"""The free writer often returns too little text: the app must ask again and never leave a long silence at the end."""
import json,os,sys;sys.path.insert(0,os.path.join(os.path.dirname(__file__),'..','app'))
import make,net,script
def reply(k):return json.dumps({"title":"T","look":"l","scenes":[{"say":"word "*k,"show":"a hill"}]*3,"caption":"c","hashtags":[]})
o={"seconds":15,"lang":"en","prompt":"x","style":"auto"}
for lens,want,calls in(([12],36,1),([3,12],36,2),([5,6,4],18,3)):
    seq=list(lens);n=[0]
    def chat(m,w):n[0]+=1;return reply(seq.pop(0))
    net.chat=chat;r=script.write(o,None);got=sum(script.words(s["say"]) for s in r["scenes"]);assert (got,n[0])==(want,calls),(lens,got,n)
try:
    net.chat=lambda m,w:reply(1);script.write(o,None);raise SystemExit('should fail')
except script.Friendly:pass
ph=[{"scene":i,"dur":2.4} for i in range(3)];t=make.Job.layout(ph,0)[1];cuts,t2=make.Job.layout(ph,(15-t)/3)
end=ph[-1]["start"]+2.4;print('silence at end %.1f of %.1f s'%(max(t2,15)-end,max(t2,15)),[round(c,1) for c in cuts]);assert max(t2,15)-end<4.5
print('ok')
