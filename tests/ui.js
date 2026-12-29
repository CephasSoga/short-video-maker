const {chromium}=require('playwright');const fs=require('fs');
(async()=>{const b=await chromium.launch({channel:process.env.CHANNEL||undefined});const r=JSON.parse(fs.readFileSync(process.env.D+'/running.json'));const base=`http://127.0.0.1:${r.port}/`;
const c=await b.newContext({viewport:{width:1164,height:820}});const p=await c.newPage();p.on('pageerror',e=>console.log('PAGEERR',e.message));p.on('console',m=>{if(m.type()=='error')console.log('CON',m.text())});
console.log('no token:',(await c.request.get(base)).status());
await p.goto(base+'?t='+r.token);await p.waitForTimeout(500);await p.screenshot({path:(process.env.SHOTS||'.')+'/u1.png'});
await p.click('#go');await p.waitForTimeout(400);console.log('empty:',await p.textContent('#ferr'));
await p.fill('#prompt','A lonely lighthouse keeper befriends a whale. Cosy and a bit magical.');await p.click('#style [data-v=water]');await p.click('#seconds [data-v="15"]');
await p.click('#go');await p.waitForTimeout(7000);await p.screenshot({path:(process.env.SHOTS||'.')+'/u2.png'});
await p.waitForSelector('#done:not([hidden]),#fail:not([hidden])',{timeout:100000});if(await p.isVisible('#fail')){console.log('FAILED',await p.textContent('#ferr2'));process.exit(1)}await p.waitForTimeout(1500);await p.screenshot({path:(process.env.SHOTS||'.')+'/u3.png',fullPage:true});
console.log(await p.textContent('#vn'),'|',await p.textContent('#post'),'|',await p.evaluate(()=>{const v=document.querySelector('video');return [v.duration,v.error&&v.error.message]}));
await p.click('#set');await p.waitForTimeout(200);await p.fill('#acc','123');await p.click('#savekey');await p.waitForTimeout(300);console.log(await p.textContent('#kerr'));
await p.fill('#acc','a'.repeat(32));await p.fill('#tok','x'.repeat(40));await p.click('#savekey');await p.waitForTimeout(700);console.log(await p.textContent('#kerr'));await p.screenshot({path:(process.env.SHOTS||'.')+'/u4.png'});
await b.close()})().catch(e=>{console.log('FAIL',e.message);process.exit(1)})
