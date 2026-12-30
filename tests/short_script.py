"""Scripts and timing without any service: too short or too talkative scripts are asked for again, and the shots always fill the chosen length."""
import json,os,sys;sys.path.insert(0,os.path.join(os.path.dirname(os.path.abspath(__file__)),'..','app'))
import make,net,script
def reply(k,n=3):return json.dumps({"title":"T","look":"l","shots":[{"say":"word "*k,"show":"a hill","move":"wind","seconds":5}]*n,"caption":"c","hashtags":[]})
def run(talk,seq):
    seq=list(seq);n=[0]
    def chat(m,w):n[0]+=1;return reply(seq.pop(0))
    net.chat=chat;r=script.write({"seconds":15,"lang":"en","prompt":"x","style":"auto","talk":talk},None);return sum(script.words(s["say"]) for s in r["shots"]),n[0]
for talk,seq,want in(("full",[12],(36,1)),("full",[3,12],(36,2)),("full",[5,6,4],(18,3)),("none",[9],(0,1)),("light",[3],(9,1)),("light",[20,4],(12,2))):
    got=run(talk,seq);assert got==want,(talk,seq,got)
try:run("full",[1,1,1]);raise SystemExit('should fail')
except script.Friendly as e:assert e.key=="e_script"
for lens,total,most in(([2.4,0,2.4],15,11.9),([0]*12,60,11.9),([4,4,4,4,4,4],30,11.9),([9,0,0],15,11.9),([3,3],15,99)):
    ph=[{"scene":i,"dur":d} for i,d in enumerate(lens) if d];need=make.Job.needs(ph,len(lens),most<20);t=make.Job.layout(ph,need,[5]*len(lens),total,most);ends=t["cuts"][1:]+[t["total"]]
    assert abs(t["total"]-total)<.1,t
    for p in ph:assert t["cuts"][p["scene"]]<=p["start"] and p["start"]+p["dur"]<=ends[p["scene"]]+.02,(p,t)
    assert all(b-a<=most+.05 for a,b in zip(t["cuts"],ends)),t
print('ok')
