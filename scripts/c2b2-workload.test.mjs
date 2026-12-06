import test from 'node:test';
import assert from 'node:assert/strict';
import {mkdirSync,mkdtempSync,readdirSync,readFileSync,writeFileSync} from 'node:fs';
import {resolve,join} from 'node:path';
import {randomUUID} from 'node:crypto';
import {createWorkload} from './c2b2-workload.mjs';

const evidence=resolve('ops/evidence/0.8C2B2/private');mkdirSync(evidence,{recursive:true});
const fixture=()=>({root:mkdtempSync(join(evidence,'workload-test-')),runId:randomUUID(),warmupCycles:2,backupEvery:1});

test('fixed records, actual TCP loss, full payloads, warmup and backup rotation',async()=>{
 const f=fixture();let w=await createWorkload(f);
 try{
  await w.recover();const warmed=await w.warmup();assert.equal(warmed.cycles,2);assert.equal(warmed.records,384);assert(warmed.paths.includes('real_socket_disconnect'));
  for(let index=3;index<=6;index++){const r=await w.cycle(index);assert.equal(r.records,384);assert.equal(r.queue_pending,0);assert.equal(r.socket_faults.before,index);assert(Object.values(r.checks).every(Boolean));}
  const state=await w.checkpoint();assert.equal(state.lastCycle,6);assert.equal(state.warmupDone,true);assert.equal(state.backups.length,2);assert.deepEqual(state.backups.map(b=>b.index),[5,6]);
  const stats=w.stats();assert.equal(stats.messages,12);assert.equal(stats.memories,6);assert.equal(stats.records,384);
  const dirs=readdirSync(join(f.root,'workload'));assert.equal(dirs.filter(n=>/^backup-/.test(n)).length,2);assert.equal(dirs.filter(n=>/^restore-/.test(n)).length,2);
  await w.close();w=await createWorkload(f);const recovery=await w.recover();assert.equal(recovery.checks.records_chat_memory_reopen_digest,true);assert.equal((await w.warmup()).alreadyCompleted,true);assert.equal((await w.checkpoint()).lastCycle,6);
 }finally{await w.close();}
});

test('actual post-commit socket loss preserves original command and interrupted chat/memory',async()=>{
 const f=fixture();let w=await createWorkload(f);
 try{
  await w.warmup();const pending=await w.prepareInterrupted(3);assert.equal(pending.queue_state,'pending');assert.equal(pending.server_version,1);assert.equal(w.stats().socketFaults.after,1);
  const original=JSON.parse(readFileSync(join(f.root,'workload/checkpoint.json'),'utf8')).pending;
  await w.close();w=await createWorkload(f);const recovered=await w.recover();assert.equal(recovered.recoveryCount,1);assert.equal(recovered.lastCycle,3);assert(Object.values(recovered.checks).every(Boolean));assert.equal((await w.checkpoint()).provider_calls,0);assert.equal(original.command.command_id,pending.command_id);
  const next=await w.cycle(4);assert.equal(next.queue_pending,0);assert.equal(next.records,385);
 }finally{await w.close();}
});

test('unbound directory, incomplete fixture and mid-cycle checkpoint fail closed',async()=>{
 await assert.rejects(createWorkload({root:'.',runId:'bad'}),/B2_INVALID_OPTIONS/);
 const f=fixture();mkdirSync(join(f.root,'workload'));writeFileSync(join(f.root,'workload','unowned.txt'),'keep');await assert.rejects(createWorkload(f),/B2_WORKLOAD_DIRECTORY_NOT_EMPTY/);assert.equal(readFileSync(join(f.root,'workload/unowned.txt'),'utf8'),'keep');
 for(const change of [{inFlight:{index:99}},{fixtureStatus:'building'}]){
  const g=fixture();let w=await createWorkload(g);await w.close();const file=join(g.root,'workload/checkpoint.json'),original=JSON.parse(readFileSync(file,'utf8'));writeFileSync(file,JSON.stringify({...original,...change}));w=await createWorkload(g);try{await assert.rejects(w.recover(),/B2_INCOMPLETE_/);}finally{await w.close();}
 }
});

test('warmup STOP checkpoints completed cycles and resume performs only remaining cycles',async()=>{
 const f={...fixture(),warmupCycles:3};let w=await createWorkload(f);
 try{
  const before=await w.warmup({shouldStop:()=>true});assert.equal(before.interrupted,true);assert.equal(before.cycles,0);assert.equal(before.records,0);
  const stopped=await w.warmup({shouldStop:()=>w.stats().lastCycle>=1});assert.equal(stopped.interrupted,true);assert.equal(stopped.cycles,1);assert.equal(stopped.lastCycle,1);
  const state=await w.checkpoint();assert.equal(state.warmupDone,false);assert.equal(state.warmupCycles,1);assert.equal(state.inFlight,null);
  await w.close();w=await createWorkload(f);const recovered=await w.recover();assert.equal(recovered.checks.records_chat_memory_reopen_digest,true);
  const completed=await w.warmup();assert.equal(completed.interrupted,false);assert.equal(completed.resumeFrom,1);assert.equal(completed.cycles,3);assert.equal(completed.lastCycle,3);assert.equal(w.stats().messages,6);assert.equal(w.stats().memories,3);assert.equal(w.stats().socketFaults.before,2);assert.equal((await w.checkpoint()).warmupDone,true);
 }finally{await w.close();}
});
