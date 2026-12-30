// Uses the app's window the way a person would, in both languages.
const {chromium}=require('playwright');const fs=require('fs');const S=(process.env.SHOTS||'.')+'/',KEY='sk-goodgoodgoodgoodgood';
(async()=>{const b=await chromium.launch({channel:process.env.CHANNEL||undefined});const r=JSON.parse(fs.readFileSync(process.env.D+'/running.json'));const base=`http://127.0.0.1:${r.port}/`;
const c=await b.newContext({viewport:{width:1264,height:840}});const p=await c.newPage();let bad=0;p.on('pageerror',e=>{bad++;console.log('PAGEERR',e.message)});p.on('console',m=>{if(m.type()=='error'&&!/ 400 /.test(m.text())){bad++;console.log('CON',m.text(),m.location().url)}});
const ok=(w,x,...m)=>{console.log(x?'ok  ':'BAD ',w,...m);if(!x)throw Error(w)},wait=ms=>p.waitForTimeout(ms),shot=(n,f)=>p.screenshot({path:S+n+'.png',fullPage:!!f}),api=(u,d)=>c.request.post(base+u,{headers:{'X-Token':r.token},data:d||{}});
ok('closed to others',(await c.request.get(base)).status()==403);await api('api/key',{remove:true});await api('api/lang',{lang:'en'});
await p.goto(base+'?t='+r.token);await wait(700);await shot('1-create-en');
await p.click('#go');await wait(200);ok('asks for the account first',await p.isVisible('#dcon'));await p.fill('#ckey','sk-wrongwrongwrongwrong');await p.click('#cgo');await p.waitForSelector('#cerr:not([hidden])');await shot('2-connect-en');
await p.fill('#ckey',KEY);await p.click('#cgo');await p.waitForSelector('#dcon',{state:'hidden'});
await p.click('#go');await p.waitForSelector('#ferr:not([hidden])');console.log('empty:',await p.textContent('#ferr'));
await p.click('#lg [data-l=fr]');await wait(500);ok('french',(await p.textContent('h1')).startsWith('Que voulez'));await p.click('#surprise');await p.click('#style [data-v=anime]');await p.click('#seconds [data-v="15"]');await wait(300);await p.evaluate(()=>scrollTo(0,520));await wait(150);await shot('3-options-fr');
const over=await p.evaluate(()=>[...document.querySelectorAll('button,b,small,h1,h2,p,span')].filter(e=>e.offsetParent&&e.scrollWidth>e.clientWidth+2&&getComputedStyle(e).display!='inline'&&getComputedStyle(e).overflow!='hidden').map(e=>e.textContent.slice(0,40)));ok('no text cut off',!over.length,over);
await p.click('#go');await p.waitForSelector('#vwork:not([hidden])');await p.waitForSelector('#board .ready',{timeout:90000});await wait(500);await shot('4-filming-fr');
await p.waitForSelector('#wdone:not([hidden]),#wfail:not([hidden])',{timeout:420000});if(await p.isVisible('#wfail'))throw Error(await p.textContent('#ferr2'));await wait(1500);await shot('5-done-fr');
const v=await p.evaluate(()=>{const v=document.querySelector('#ws video');return[v.duration,v.error&&v.error.message]});ok('plays',v[0]>14&&!v[1],v,await p.textContent('#postt'));
await p.click('#tlib');await p.waitForSelector('.vid');await wait(1200);await shot('6-library-fr');await p.click('.vid');await wait(900);await shot('7-play-fr');
const n=await p.locator('.vid').count();await p.click('#pdel');await wait(200);await shot('8-ask-fr');await p.click('#ayes');await wait(1200);ok('delete',await p.locator('.vid').count()==n-1);
await c.request.get('http://127.0.0.1:8901/mode/newer');await p.click('#set');await p.click('#ucheck');await p.waitForSelector('#upd:not([hidden])');await shot('9-update-fr');await p.click('#lg [data-l=en]');await wait(700);console.log('update:',await p.textContent('#ut'),'|',await p.textContent('#un'));await p.click('#ulater');ok('later',!await p.isVisible('#upd'));
await c.request.get('http://127.0.0.1:8901/mode/ok');await p.click('#set');await p.click('#ucheck');await wait(600);await b.close();if(bad)process.exit(1);console.log('window passed')})().catch(e=>{console.log('FAIL',e.message);process.exit(1)})
