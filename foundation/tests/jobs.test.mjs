import test from 'node:test';
import assert from 'node:assert/strict';
import {mkdtempSync,rmSync} from 'node:fs';
import {join} from 'node:path';
import {tmpdir} from 'node:os';
import {Store} from '../store.mjs';
import {JobQueue} from '../jobs.mjs';
import {backup,restore} from '../backup.mjs';

test('durable jobs survive restart, schedule by clock, deduplicate and fence stale workers',t=>{
  const root=mkdtempSync(join(tmpdir(),'jingjing-jobs-'));
  let now=100,s=new Store(join(root,'db.sqlite'),{clock:()=>now}),actor=s.authenticate(s.issueDevice('owner').token),q=new JobQueue(s);
  const input={epoch:s.epoch,dedupe_key:'one',kind:'demo.noop',payload:{a:1},run_at:200};
  const created=q.enqueue(actor,input);assert.deepEqual(q.enqueue(actor,input),created);
  assert.throws(()=>q.enqueue(actor,{...input,payload:{a:2}}),{code:'IDEMPOTENCY_CONFLICT'});
  assert.equal(q.claim(),null);s.close();s=new Store(join(root,'db.sqlite'),{clock:()=>now});q=new JobQueue(s);t.after(()=>{s.close();rmSync(root,{recursive:true,force:true});});
  now=200;const a=q.claim({lease_ms:10});assert.equal(a.id,created.id);assert.equal(q.claim(),null);
  now=210;const b=q.claim({lease_ms:10});assert.equal(b.attempts,2);assert.notEqual(a.lease_token,b.lease_token);
  assert.throws(()=>q.finish(a.id,a.lease_token,{result:'stale'}),{code:'STALE_LEASE'});
  assert.equal(q.finish(b.id,b.lease_token,{result:{done:true}}).status,'completed');assert.equal(q.claim(),null);
  actor=s.authenticate(s.issueDevice('new-owner').token);
  const next={epoch:s.epoch,dedupe_key:'default-time',kind:'demo.noop'},pending=q.enqueue(actor,next);now++;
  assert.deepEqual(q.enqueue(actor,next),pending);
  const snapshot=join(root,'snapshot.sqlite'),target=join(root,'restored.sqlite');backup(s,actor,snapshot);restore(snapshot,target);
  const recovered=new Store(target,{clock:()=>now});try{const queue=new JobQueue(recovered),user=recovered.authenticate(recovered.issueDevice('repaired').token);assert.equal(queue.claim(),null);assert.equal(queue.get(user,pending.id).last_error,'RESTORE_REVIEW_REQUIRED');}finally{recovered.close();}
});

test('jobs bound retries, reject agent enqueue and store only controlled error codes',t=>{
  let now=0;const s=new Store(':memory:',{clock:()=>now});t.after(()=>s.close());const q=new JobQueue(s),owner=s.authenticate(s.issueDevice('o').token),agent=s.authenticate(s.issueDevice('a','agent').token);
  const input={epoch:s.epoch,dedupe_key:'test',kind:'demo.noop',max_attempts:2,run_at:0};
  assert.throws(()=>q.enqueue(agent,input),{code:'FORBIDDEN'});const job=q.enqueue(owner,input),a=q.claim({lease_ms:10});
  assert.throws(()=>q.finish(a.id,a.lease_token,{error_code:'token=secret'}),{code:'INVALID_ERROR_CODE'});
  assert.equal(q.finish(a.id,a.lease_token,{error_code:'NETWORK_ERROR',retry_after_ms:5}).status,'pending');assert.equal(q.claim(),null);
  now=5;const b=q.claim({lease_ms:10});now=15;assert.equal(q.claim(),null);assert.equal(q.get(owner,job.id).status,'failed');
});
