import test from 'node:test';
import assert from 'node:assert/strict';
import {mkdtempSync,rmSync,readFileSync,writeFileSync} from 'node:fs';
import {tmpdir} from 'node:os';
import {join,resolve} from 'node:path';
import {spawnSync} from 'node:child_process';
import {once} from 'node:events';
import http from 'node:http';
import {Store} from '../store.mjs';
import {createServer} from '../server.mjs';
import {backup,restore} from '../backup.mjs';
import {OfflineQueue,AtomicJsonStorage} from '../client/offline-queue.mjs';

const mutation=(id,version=0,title=id)=>({entity_id:id,base_version:version,action:version?'update':'create',payload:{title}});
const command=(id,version=0,title=id)=>({command_id:`cmd-${id}-${version}`,...mutation(id,version,title)});
async function setup(t){
  const root=mkdtempSync(join(tmpdir(),'jingjing-foundation-')),path=join(root,'db.sqlite'),logs=[];
  const store=new Store(path),owner=store.issueDevice('owner'),agent=store.issueDevice('agent','agent');
  const server=createServer(store,{logger:e=>logs.push(e)});server.listen(0,'127.0.0.1');await once(server,'listening');
  const url=`http://127.0.0.1:${server.address().port}`;
  t.after(async()=>{await new Promise(r=>server.close(r));store.close();rmSync(root,{recursive:true,force:true});});
  async function request(path,{method='GET',body,token=owner.token,headers={}}={}){
    // Simulated online clients use the last observed server epoch. Offline queue entries retain their own epoch.
    const payload=body&&typeof body==='object'&&!Array.isArray(body)?{epoch:store.epoch,...body}:body;
    const res=await fetch(url+path,{method,headers:{'X-Jingjing-Protocol':'4',...(token?{Authorization:`Bearer ${token}`}:{}) ,...(payload===undefined?{}:{'Content-Type':'application/json'}),...headers},body:payload===undefined?undefined:JSON.stringify(payload)});
    return {status:res.status,body:await res.json(),headers:res.headers};
  }
  return {root,path,store,server,url,logs,owner,agent,request,actor:store.authenticate(owner.token)};
}

test('HTTP authentication, role separation, revocation and secret-free structured logs',async t=>{
  const f=await setup(t);
  for(const token of [null,'bad', 'z'.repeat(43)])assert.equal((await f.request('/v1/records',{token})).status,401);
  const p=(await f.request('/v1/proposals',{method:'POST',token:f.agent.token,body:{request_id:'agent-proposal',mutations:[mutation('event')]}})).body;
  assert.equal(f.store.list(f.actor).length,0);
  for(const path of ['/v1/records','/v1/sync/push',`/v1/proposals/${p.id}/decision`,`/v1/commands/test/undo`]){
    const r=await f.request(path,{method:'POST',token:f.agent.token,body:{...command('event'),commands:[command('event')],decision:'confirm',actor:{role:'owner',id:f.owner.id}}});
    assert.equal(r.status,403,path);
  }
  const confirmed=await f.request(`/v1/proposals/${p.id}/decision`,{method:'POST',body:{command_id:'confirm-event',decision:'confirm'}});
  assert.equal(confirmed.status,200);assert.equal(f.store.list(f.actor).length,1);
  assert.equal((await f.request(`/v1/devices/${f.agent.id}/revoke`,{method:'POST'})).status,200);
  assert.equal((await f.request('/v1/records',{token:f.agent.token})).status,401);
  const raw=JSON.stringify(f.logs);
  for(const value of [f.owner.token,f.agent.token,'Authorization','agent-proposal'])assert.equal(raw.includes(value),false);
  assert(f.logs.every(l=>l.request_id&&l.route&&Number.isInteger(l.status)));
});

test('HTTP rejects foreign origin, hostile host, malformed JSON and large bodies',async t=>{
  const f=await setup(t);
  assert.equal((await f.request('/v1/records',{headers:{Origin:'https://wallpaper.invalid'}})).status,403);
  const badHost=await new Promise((resolve,reject)=>{const req=http.get(f.url+'/health',{headers:{Host:'hostile.invalid'}},res=>{res.resume();resolve(res.statusCode);});req.on('error',reject);});
  assert.equal(badHost,403);
  for(const raw of ['null','[]','{bad']){
    const r=await fetch(f.url+'/v1/records',{method:'POST',headers:{'X-Jingjing-Protocol':'4',Authorization:`Bearer ${f.owner.token}`,'Content-Type':'application/json'},body:raw});assert.equal(r.status,400);
  }
  assert.equal((await f.request('/v1/records',{method:'POST',body:{padding:'x'.repeat(1024*1024)}})).status,413);
  assert.equal((await f.request('/v1/records',{method:'POST',body:command('a'),headers:{'Content-Type':'text/plain'}})).status,415);
});

test('real HTTP: 200 offline commands survive client reopen and response loss without duplicate writes',async t=>{
  const f=await setup(t),paths=['windows','android'].map(name=>join(f.root,name+'.json'));
  let queues=[];
  for(let device=0;device<2;device++){
    let q=await OfflineQueue.open({storage:new AtomicJsonStorage(paths[device])});
    for(let i=0;i<100;i++)await q.enqueue({...command(`device${device}-${i}`),epoch:f.store.epoch});
    q=await OfflineQueue.open({storage:new AtomicJsonStorage(paths[device])});queues.push(q);
  }
  const transport=async body=>{const r=await f.request('/v1/sync/push',{method:'POST',body});assert.equal(r.status,200);return r.body;};
  await queues[0].flush(async body=>{await transport(body);throw new Error('response lost after commit');},{batchSize:25});
  assert.equal(queues[0].list().filter(r=>r.state==='pending').length,100);
  queues[0]=await OfflineQueue.open({storage:new AtomicJsonStorage(paths[0])});
  for(const q of queues){await q.flush(transport,{batchSize:25});assert.equal(q.list().filter(r=>r.state==='acked').length,100);}
  assert.equal(f.store.list(f.actor).length,200);
  assert.equal(f.store.db.prepare('SELECT COUNT(*) AS n FROM changes').get().n,200);
  assert.equal(f.store.db.prepare('SELECT COUNT(*) AS n FROM commands').get().n,200);
});

test('20 alternating client updates converge through paged changes including deletion tombstones',async t=>{
  const f=await setup(t);await f.request('/v1/records',{method:'POST',body:command('shared')});
  let cursor=0,epoch=null,events=[];
  for(let i=1;i<=20;i++){
    const r=await f.request('/v1/records',{method:'POST',body:command('shared',i,`client${i%2}-edit${i}`)});assert.equal(r.status,200);
    const page=(await f.request(`/v1/sync/pull?cursor=${cursor}&limit=100${epoch?'&epoch='+epoch:''}`)).body;
    cursor=page.cursor;epoch=page.epoch;events.push(...page.changes);
    assert.equal(events.at(-1).record.version,i+1);
  }
  await f.request('/v1/records',{method:'POST',body:{...command('shared',21),action:'delete'}});
  const tail=(await f.request(`/v1/sync/pull?cursor=${cursor}&epoch=${epoch}`)).body;assert.equal(tail.changes[0].record.deleted,true);
  const empty=(await f.request(`/v1/sync/pull?cursor=${tail.cursor}&epoch=${epoch}`)).body;assert.equal(empty.cursor,tail.cursor);assert.deepEqual(empty.changes,[]);
  assert.equal((await f.request('/v1/sync/pull?cursor=999&epoch='+epoch)).status,409);
  assert.equal((await f.request('/v1/sync/pull?cursor=1')).status,400);
  assert.equal((await f.request('/v1/sync/pull?epoch=wrong')).body.error,'SYNC_RESET_REQUIRED');
});

test('10 update/update and 10 delete/update conflicts retain both versions and immutable command IDs',async t=>{
  const f=await setup(t);
  for(let i=0;i<20;i++){
    const id=`conflict${i}`;f.store.manual(f.actor,{...command(id),epoch:f.store.epoch});
    f.store.manual(f.actor,{...command(id,1,'winning edit'),epoch:f.store.epoch,...(i>=10?{action:'delete'}:{})});
    const stale={...command(id,1,'offline edit'),command_id:`stale${i}`,epoch:f.store.epoch};
    const result=(await f.request('/v1/sync/push',{method:'POST',body:{commands:[stale]}})).body.results[0];
    assert.equal(result.status,'conflict');assert.equal(f.store.record(id).version,2);
    const retry=(await f.request('/v1/sync/push',{method:'POST',body:{commands:[{...stale,base_version:2}]}})).body.results[0];
    assert.equal(retry.error,'IDEMPOTENCY_CONFLICT');
  }
  const conflicts=(await f.request('/v1/conflicts')).body.conflicts;assert.equal(conflicts.length,20);
  assert(conflicts.every(r=>r.mutation.payload.title==='offline edit'&&r.current.version===2));
});

test('commit boundary process exits: rollback before commit, durable replay after commit',t=>{
  const root=mkdtempSync(join(tmpdir(),'jingjing-crash-'));t.after(()=>rmSync(root,{recursive:true,force:true}));
  for(const mode of ['before','after']){
    const path=join(root,mode+'.sqlite'),s=new Store(path),d=s.issueDevice('worker');s.close();
    const child=spawnSync(process.execPath,[resolve('tests/crash-worker.mjs'),path,mode],{input:d.token,encoding:'utf8',windowsHide:true});
    assert.equal(child.status,91,child.stderr);
    const reopened=new Store(path);try{
      const actor=reopened.authenticate(d.token);
      assert.equal(reopened.list(actor).length,mode==='before'?0:1);
      reopened.manual(actor,{...command('crash'),epoch:reopened.epoch});
      assert.equal(reopened.list(actor).length,1);assert.equal(reopened.pull(actor).changes.length,1);
      assert.equal(reopened.db.prepare('PRAGMA integrity_check').get().integrity_check,'ok');
    }finally{reopened.close();}
  }
});

test('backup restore compares data, revokes devices, changes epoch, retains receipts and rejects overwrite/corruption',async t=>{
  const f=await setup(t);f.store.manual(f.actor,{...command('backed-up'),epoch:f.store.epoch});
  const snapshot=join(f.root,'backup.sqlite'),restoredPath=join(f.root,'restored.sqlite');
  const original=f.store.list(f.actor),manifest=backup(f.store,f.actor,snapshot);assert.equal(manifest.sha256.length,64);
  const outcome=restore(snapshot,restoredPath);assert.notEqual(outcome.epoch,f.store.epoch);
  const restored=new Store(restoredPath);try{
    assert.throws(()=>restored.authenticate(f.owner.token),{code:'UNAUTHORIZED'});
    const d=restored.issueDevice('re-paired'),actor=restored.authenticate(d.token);
    assert.deepEqual(restored.list(actor),original);
    assert.throws(()=>restored.pull(actor,1,100,f.store.epoch),{code:'SYNC_RESET_REQUIRED'});
    assert.throws(()=>restored.manual(actor,{...command('backed-up'),epoch:f.store.epoch}),{code:'SYNC_RESET_REQUIRED'});
    assert.throws(()=>restored.manual(actor,{...command('backed-up'),epoch:restored.epoch}),{code:'IDEMPOTENCY_CONFLICT'});
    assert.equal(restored.pull(actor).changes.length,1);
  }finally{restored.close();}
  assert.throws(()=>restore(snapshot,restoredPath),{code:'DESTINATION_EXISTS'});
  const bytes=readFileSync(snapshot);bytes[300]^=1;writeFileSync(snapshot,bytes);
  assert.throws(()=>restore(snapshot,join(f.root,'tampered.sqlite')),{code:'BACKUP_CHECKSUM_MISMATCH'});
});
