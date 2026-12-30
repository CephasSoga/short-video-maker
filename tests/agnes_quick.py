"""Times one call of each kind to the real service."""
import os,sys,time,json;sys.path.insert(0,os.path.join(os.path.dirname(os.path.abspath(__file__)),'..','app'))
import agnes
def t(n,f):
    a=time.time()
    try:r=f()
    except Exception as e:r='ERR '+str(e)[:700]
    print(n,'%.1fs'%(time.time()-a),(json.dumps(r) if not isinstance(r,str) else r)[:900],flush=True);return r
t('chat',lambda:agnes.call('/v1/chat/completions',{"model":agnes.CHAT,"messages":[{"role":"user","content":"Say OK"}],"max_tokens":5}))
r=t('image',lambda:agnes.call('/v1/images/generations',{"model":agnes.IMAGE,"prompt":"a red fox on a hill","size":"1K","ratio":"9:16","extra_body":{"response_format":"url"}}))
b={"model":agnes.VIDEO,"prompt":"a red fox runs over a hill, grass waving","mode":"text","seconds":"4","size":"720P","aspect_ratio":"9:16"}
v=None
for k in range(20):
    v=t('video',lambda:agnes.call('/v1/videos',b))
    if isinstance(v,dict):break
    time.sleep(20)
if isinstance(v,dict):
    i=(v.get('data') or v) if isinstance(v.get('data'),dict) else v;i=i.get('video_id') or i.get('task_id') or i.get('id')
    for k in range(40):
        q=t('poll',lambda:agnes.call(f'/agnesapi?video_id={i}&model_name={agnes.VIDEO}'))
        if isinstance(q,dict) and str(q.get('status')) in('completed','failed'):break
        time.sleep(15)
