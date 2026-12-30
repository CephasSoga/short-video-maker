// Presses "Update now" in the running app.
const {chromium}=require('playwright');const fs=require('fs');
(async()=>{const b=await chromium.launch({channel:process.env.CHANNEL||undefined});const r=JSON.parse(fs.readFileSync(process.env.D+'/running.json'));const p=await b.newPage({viewport:{width:1264,height:840}});
await p.goto(`http://127.0.0.1:${r.port}/?t=${r.token}`);await p.waitForSelector('#upd:not([hidden])',{timeout:20000});await p.click('#ugo');
let last='';for(let i=0;i<240;i++){const t=await p.textContent('#ut').catch(()=>'closed');if(t!=last){console.log(t);last=t}if(/Installing|Installation|closed/.test(t))break;if(await p.isVisible('#ugo').catch(()=>false)&&i>10)throw Error(t);await p.waitForTimeout(500)}
await p.screenshot({path:(process.env.SHOTS||'.')+'/update-page.png'}).catch(()=>{});await b.close()})().catch(e=>{console.log('FAIL',e.message);process.exit(1)})
