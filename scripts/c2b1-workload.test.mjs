import test from 'node:test';
import assert from 'node:assert/strict';
import {mkdirSync,mkdtempSync,readdirSync,readFileSync,writeFileSync} from 'node:fs';
import {resolve,join} from 'node:path';
import {randomUUID} from 'node:crypto';
import {createWorkload} from './c2b1-workload.mjs';

const evidence=resolve('foundation/evidence/0.8C2B1/private');mkdirSync(evidence,{recursive:true});
const fixture=()=>({root:mkdtempSync(join(evidence,'workload-test-')),runId:randomUUID()});

test('invalid root/run binding refuses to open or mutate an existing workload',async()=>{
  await assert.rejects(createWorkload({root:'.',runId:'bad'}),/B1_INVALID_OPTIONS/);
  const f=fixture(),w=await createWorkload(f);await w.close();
  const checkpoint=readFileSync(join(f.root,'workload/checkpoint.json'));
  await assert.rejects(createWorkload({...f,runId:'different'}),/B1_WORKLOAD_BINDING_MISMATCH/);
  assert.deepEqual(readFileSync(join(f.root,'workload/checkpoint.json')),checkpoint);
});

test('real HTTP, SQLite and automatic scheduling preserve full payload through 10 fault cycles and rotate backups',async()=>{
  const f=fixture();let w=await createWorkload({...f,backupEvery:1});
  try{
    await w.recover();
    for(let i=1;i<=10;i++){const r=await w.cycle(i);assert.equal(r.queue_pending,0);assert.equal(r.records,i*2);assert(Object.values(r.checks).every(Boolean));}
    const state=await w.checkpoint();assert.equal(state.lastCycle,10);assert.equal(state.backups.length,2);assert.deepEqual(state.backups.map(b=>b.index),[9,10]);
    const names=readdirSync(join(f.root,'workload'));assert.equal(names.filter(n=>/^backup-/.test(n)).length,2);assert.equal(names.filter(n=>/^restore-/.test(n)).length,2);
    await w.close();w=await createWorkload({...f,backupEvery:1});
    const recovered=await w.recover();assert.equal(recovered.checks.records_chat_memory_reopen_digest,true);assert.equal(recovered.records,20);
  }finally{await w.close();}
});

test('post-commit response loss replays original command once and preserves partial chat and interrupted memory',async()=>{
  const f=fixture();let w=await createWorkload(f);
  try{
    await w.cycle(1);const pending=await w.prepareInterrupted(2);assert.equal(pending.queue_state,'pending');assert.equal(pending.server_version,1);
    const original=JSON.parse(readFileSync(join(f.root,'workload/checkpoint.json'),'utf8')).pending;
    await w.close();w=await createWorkload(f);const recovered=await w.recover();assert.equal(recovered.recoveryCount,1);assert.equal(recovered.lastCycle,2);assert(Object.values(recovered.checks).every(Boolean));
    const after=await w.checkpoint();assert.equal(after.pending,false);assert.equal(after.provider_calls,0);assert.equal(original.command.command_id,pending.command_id);
    const continued=await w.cycle(3);assert.equal(continued.queue_pending,0);assert.equal(continued.records,5);
  }finally{await w.close();}
});

test('unexpected workload content and incomplete prepared interruption fail closed',async()=>{
  const f=fixture();mkdirSync(join(f.root,'workload'));writeFileSync(join(f.root,'workload','unowned.txt'),'do not touch');
  await assert.rejects(createWorkload(f),/B1_WORKLOAD_DIRECTORY_NOT_EMPTY/);assert.equal(readFileSync(join(f.root,'workload/unowned.txt'),'utf8'),'do not touch');
  const g=fixture();let w=await createWorkload(g);await w.prepareInterrupted(1);await w.close();
  const file=join(g.root,'workload/checkpoint.json'),value=JSON.parse(readFileSync(file,'utf8'));value.pending.committed=false;writeFileSync(file,JSON.stringify(value));
  w=await createWorkload(g);try{await assert.rejects(w.recover(),/Interruption fixture incomplete/);}finally{await w.close();}
});
