import test from 'node:test';import assert from 'node:assert/strict';import {mkdir,mkdtemp,readFile} from 'node:fs/promises';import {join,resolve} from 'node:path';import {DatabaseSync} from 'node:sqlite';import {setTimeout as delay} from 'node:timers/promises';import {createDemo} from './server.mjs';
import {spawnSync,execFile} from 'node:child_process';import {promisify} from 'node:util';import {fileURLToPath} from 'node:url';import {DemoControl} from './control.mjs';
const catalog=()=>[{id:'deepseek-main',configured:true,name:'fixture',capabilities:{text:true,tools:true,attachments:false}}];
const providers={catalog,async *stream(){yield {type:'delta',text:'test'};yield {type:'done'};}};
test('headless health command returns machine-readable success and nonzero missing-provider failure',async()=>{
 const run=promisify(execFile);for(const configured of [true,false]){const d=await start({directory:await directory(),providers:configured?providers:{catalog:()=>[]}});try{
  const args=[fileURLToPath(new URL('./healthcheck.mjs',import.meta.url))],options={windowsHide:true,env:{...process.env,JINGJING_DEMO_PORT:String(d.server.address().port),JINGJING_DEMO_ORIGIN:''}};
  // Empty origin is deliberately absent, matching the documented optional environment.
  delete options.env.JINGJING_DEMO_ORIGIN;
  if(configured)assert.equal(JSON.parse((await run(process.execPath,args,options)).stdout).ready,true);
  else await assert.rejects(run(process.execPath,args,options),e=>e.code===1&&JSON.parse(e.stdout).reason==='MODEL_NOT_CONFIGURED');
 }finally{await d.close();}}
});
test('abrupt exit retains reservations and stale owned lock can recover without deleting evidence',async()=>{
 const dir=await directory();const module=new URL('./control.mjs',import.meta.url).href;
 const script=`import {DemoControl} from ${JSON.stringify(module)};const c=new DemoControl(process.argv[1]);c.create('aborted','session-test',Date.now()+60000);c.reserveSend('aborted',10);c.reserveModel();process.exit(17);`;
 const child=spawnSync(process.execPath,['--input-type=module','-e',script,dir],{windowsHide:true,encoding:'utf8'});assert.equal(child.status,17);
 const c=new DemoControl(dir);try{assert.equal(c.used('sends'),1);assert.equal(c.used('model_calls'),1);assert.equal(c.db.prepare("SELECT status FROM sessions WHERE id='aborted'").get().status,'restart_revoked');}finally{c.close();}
});
async function directory(){const root=resolve('ops/evidence/private');await mkdir(root,{recursive:true});return mkdtemp(join(root,'web-ops-'));}
async function start(options){const demo=await createDemo({providers,...options});await new Promise(r=>demo.server.listen(0,'127.0.0.1',r));const base=`http://127.0.0.1:${demo.server.address().port}`;return {...demo,async request(path,body,cookie){const r=await fetch(base+path,{method:body?'POST':'GET',headers:{...(body?{'Content-Type':'application/json'}:{}),...(cookie?{Cookie:cookie}:{})},body:body?JSON.stringify(body):undefined});return {status:r.status,value:await r.json(),cookie:r.headers.get('set-cookie')?.split(';')[0]};}};}
async function finished(d,cookie){for(let i=0;i<200;i++){const s=await d.request('/state',null,cookie);if(s.value.runs?.every(r=>!['running','queued'].includes(r.status)))return;await delay(5);}throw Error('timeout');}
test('persistent send and model reservations survive restart; old cookies rejected; health truthful',async()=>{
 const dir=await directory();let d=await start({directory:dir,maxTotalSends:2,maxTotalSessions:2});let old;
 try{assert.equal((await d.request('/health/ready')).status,200);old=(await d.request('/session',{})).cookie;assert.equal((await d.request('/send',{text:'one',request_id:'one'},old)).status,200);await finished(d,old);await d.request('/send',{text:'one',request_id:'one'},old);await assert.rejects(createDemo({directory:dir}),/DIRECTORY_IN_USE/);}finally{await d.close();}
 d=await start({directory:dir,maxTotalSends:2,maxTotalSessions:2});try{assert.equal((await d.request('/state',null,old)).status,401);const c=(await d.request('/session',{})).cookie;assert.equal((await d.request('/send',{text:'two'},c)).status,200);await finished(d,c);assert.equal((await d.request('/send',{text:'three'},c)).status,429);assert.equal((await d.request('/session',{})).value.error,'TOTAL_SESSION_LIMIT');assert.equal((await d.request('/health/live')).status,200);assert.equal((await d.request('/health/ready')).value.reason,'MODEL_BUDGET_LIMIT');}finally{await d.close();}
 const db=new DatabaseSync(join(dir,'demo-control.sqlite'));assert.equal(db.prepare("SELECT value FROM counters WHERE name='sends'").get().value,2);assert.equal(db.prepare("SELECT value FROM counters WHERE name='model_calls'").get().value,2);assert(db.prepare("SELECT count(*) n FROM sessions WHERE status='restart_revoked'").get().n>=1);db.close();
});
test('expiry aborts owned active model, frees slot, preserves evidence database',async()=>{
 let now=1000,aborted=false;const dir=await directory();const slow={catalog,async *stream({signal}){await new Promise(r=>{if(signal.aborted)r();else signal.addEventListener('abort',r,{once:true});});aborted=true;}};
 const d=await start({directory:dir,providers:slow,clock:()=>now,sessionMs:100,maxSessions:1});try{const c=(await d.request('/session',{})).cookie;await d.request('/send',{text:'slow'},c);await delay(30);assert.equal((await d.request('/session',{})).status,429);now=1100;assert.equal((await d.request('/state',null,c)).status,401);await d.sweep();assert(aborted);assert.equal((await d.request('/session',{})).status,200);const db=new DatabaseSync(join(dir,'demo-control.sqlite'));const row=db.prepare("SELECT directory FROM sessions WHERE status='expired'").get();db.close();assert((await readFile(join(dir,row.directory,'demo.sqlite'))).length>0);}finally{await d.close();}
});
test('actual provider call budget enforced separately and rejected config does not look ready',async()=>{
 const dir=await directory();const d=await start({directory:dir,maxModelCalls:1});try{const c=(await d.request('/session',{})).cookie;await d.request('/send',{text:'one'},c);await finished(d,c);assert.equal((await d.request('/send',{text:'two'},c)).status,429);}finally{await d.close();}
 const x=await start({directory:await directory(),providers:{catalog:()=>[],async *stream(){throw Error('must not call');}}});try{assert.equal((await x.request('/health/ready')).value.reason,'MODEL_NOT_CONFIGURED');assert.equal((await x.request('/health/live')).status,200);}finally{await x.close();}
});
test('global concurrency gate rejects excess model admission without spending send budget',async()=>{
 const dir=await directory();const slow={catalog,async *stream({signal}){await new Promise(r=>signal.addEventListener('abort',r,{once:true}));}};const d=await start({directory:dir,providers:slow,maxConcurrent:1});try{const a=(await d.request('/session',{})).cookie,b=(await d.request('/session',{})).cookie;assert.equal((await d.request('/send',{text:'one'},a)).status,200);assert.equal((await d.request('/send',{text:'two'},b)).value.error,'MODEL_CONCURRENCY_LIMIT');const db=new DatabaseSync(join(dir,'demo-control.sqlite'));assert.equal(db.prepare("SELECT value FROM counters WHERE name='sends'").get().value,1);db.close();}finally{await d.close();}
});
