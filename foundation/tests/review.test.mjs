import test from 'node:test';
import assert from 'node:assert/strict';
import {mkdtempSync,rmSync} from 'node:fs';
import {tmpdir} from 'node:os';
import {join,resolve,basename,sep} from 'node:path';
import {Store} from '../store.mjs';
import {backup as makeBackup,restore} from '../backup.mjs';

const mutation=(id,title,base_version=0,action='create')=>({entity_id:id,base_version,action,payload:{title}});
const command=(store,id,...args)=>({epoch:store.epoch,command_id:id,...mutation(...args)});
function memory(t,options={}){const store=new Store(':memory:',options);t.after(()=>store.close());const device=store.issueDevice('review-owner');return {store,device,actor:store.authenticate(device.token)};}
function temp(t){const root=mkdtempSync(join(tmpdir(),'jingjing-review-'));t.after(()=>{
  const target=resolve(root),base=resolve(tmpdir());
  assert.ok(target.startsWith(base+sep)&&basename(target).startsWith('jingjing-review-'));
  rmSync(target,{recursive:true,force:true});
});return root;}
function throwsCode(fn,code){assert.throws(fn,e=>e?.code===code);}

test('review: agent cannot execute, cancel, revoke or undo owner operations',t=>{
  const {store,actor}=memory(t);const agent=store.authenticate(store.issueDevice('test-agent','agent').token);
  const proposal=store.propose(agent,{epoch:store.epoch,request_id:'p',mutations:[mutation('r','proposed')]});
  throwsCode(()=>store.manual(agent,command(store,'a','r','direct')),'FORBIDDEN');
  throwsCode(()=>store.decide(agent,proposal.id,{epoch:store.epoch,command_id:'b',decision:'confirm'}),'FORBIDDEN');
  throwsCode(()=>store.decide(agent,proposal.id,{epoch:store.epoch,command_id:'c',decision:'cancel'}),'FORBIDDEN');
  throwsCode(()=>store.revoke(agent,actor.id),'FORBIDDEN');
  throwsCode(()=>store.undo(agent,'a',{epoch:store.epoch,command_id:'d'}),'FORBIDDEN');
  assert.equal(store.list(actor).length,0);
});

test('review: revoked and expired actors cannot reuse previously authenticated actor objects',t=>{
  let now=0;const {store,actor}=memory(t,{clock:()=>now});const second=store.issueDevice('second');const other=store.authenticate(second.token);
  store.revoke(actor,other.id);
  throwsCode(()=>store.authenticate(second.token),'UNAUTHORIZED');
  throwsCode(()=>store.manual(other,command(store,'a','r','x')),'UNAUTHORIZED');
  now=actor.expires_at;
  throwsCode(()=>store.list(actor),'UNAUTHORIZED');
});

test('review: conflict permanently binds the command id to the original payload',t=>{
  const {store,actor}=memory(t);store.manual(actor,command(store,'create','r','original'));
  const stale=command(store,'conflict','r','stale',0,'update');
  const first=store.manual(actor,stale);assert.equal(first.status,'conflict');
  assert.deepEqual(store.manual(actor,stale),first);
  throwsCode(()=>store.manual(actor,command(store,'conflict','r','changed',1,'update')),'IDEMPOTENCY_CONFLICT');
  assert.equal(store.record('r').title,'original');
});

test('review: create undo leaves a monotonic tombstone preventing ABA',t=>{
  const {store,actor}=memory(t);const old=store.propose(actor,{epoch:store.epoch,request_id:'old',mutations:[mutation('r','stale')]});
  store.manual(actor,command(store,'create','r','first'));
  store.undo(actor,'create',{epoch:store.epoch,command_id:'undo'});
  assert.deepEqual({version:store.record('r').version,deleted:store.record('r').deleted},{version:2,deleted:true});
  assert.equal(store.manual(actor,command(store,'recreate','r','replacement')).status,'conflict');
  assert.equal(store.decide(actor,old.id,{epoch:store.epoch,command_id:'confirm-old',decision:'confirm'}).status,'conflict');
  assert.equal(store.record('r').version,2);
});

test('review: delete and undo restore content at a new version',t=>{
  const {store,actor}=memory(t);store.manual(actor,command(store,'create','r','initial'));
  store.manual(actor,command(store,'delete','r','',1,'delete'));
  assert.equal(store.list(actor).length,0);
  store.undo(actor,'delete',{epoch:store.epoch,command_id:'restore'});
  assert.deepEqual({version:store.record('r').version,title:store.record('r').title,deleted:store.record('r').deleted},{version:3,title:'initial',deleted:false});
  assert.equal(store.undo(actor,'create',{epoch:store.epoch,command_id:'undo-create'}).status,'conflict');
});

test('review: 72 hour boundary is inclusive and later undo is rejected',t=>{
  let now=0;const {store,actor}=memory(t,{clock:()=>now});store.manual(actor,command(store,'a','a','a'));store.manual(actor,command(store,'b','b','b'));store.manual(actor,command(store,'c','c','c'));
  now=72*3600000-1;assert.equal(store.undo(actor,'a',{epoch:store.epoch,command_id:'undo-a'}).status,'undone');
  now++;assert.equal(store.undo(actor,'b',{epoch:store.epoch,command_id:'undo-b'}).status,'undone');
  now++;throwsCode(()=>store.undo(actor,'c',{epoch:store.epoch,command_id:'undo-c'}),'UNDO_EXPIRED');
  assert.equal(store.undo(actor,'a',{epoch:store.epoch,command_id:'undo-a'}).status,'undone');
});

test('review: entire proposal batch rolls back when a later mutation conflicts',t=>{
  const {store,actor}=memory(t);store.manual(actor,command(store,'existing','existing','v1'));
  const p=store.propose(actor,{epoch:store.epoch,request_id:'batch',mutations:[mutation('new','first'),mutation('existing','stale',0,'update')]});
  const result=store.decide(actor,p.id,{epoch:store.epoch,command_id:'batch-confirm',decision:'confirm'});
  assert.equal(result.status,'conflict');assert.equal(store.record('new'),null);
  assert.equal(store.pull(actor,0).changes.length,1);
});

test('review: cancellation and confirmation are mutually exclusive across channels',t=>{
  const {store,actor}=memory(t);const p=store.propose(actor,{epoch:store.epoch,request_id:'p',mutations:[mutation('r','new')]});
  store.decide(actor,p.id,{epoch:store.epoch,command_id:'qq-cancel',decision:'cancel'});
  throwsCode(()=>store.decide(actor,p.id,{epoch:store.epoch,command_id:'app-confirm',decision:'confirm'}),'ALREADY_RESOLVED');
  assert.equal(store.decide(actor,p.id,{epoch:store.epoch,command_id:'qq-cancel',decision:'cancel'}).status,'cancelled');
  assert.equal(store.list(actor).length,0);
});

test('review: expired proposal is rendered expired and cannot execute at the deadline',t=>{
  let now=0;const {store,actor}=memory(t,{clock:()=>now});const p=store.propose(actor,{epoch:store.epoch,request_id:'p',mutations:[mutation('r','x')]});
  now=p.expires_at;assert.equal(store.proposals(actor)[0].status,'expired');
  throwsCode(()=>store.decide(actor,p.id,{epoch:store.epoch,command_id:'late',decision:'confirm'}),'EXPIRED');
});

test('review: repeat confirmation aliases report undo and cannot reexecute',t=>{
  const {store,actor}=memory(t);const p=store.propose(actor,{epoch:store.epoch,request_id:'p',mutations:[mutation('r','x')]});
  store.decide(actor,p.id,{epoch:store.epoch,command_id:'original',decision:'confirm'});
  store.decide(actor,p.id,{epoch:store.epoch,command_id:'alias',decision:'confirm'});
  store.undo(actor,'original',{epoch:store.epoch,command_id:'undo'});
  assert.equal(store.decide(actor,p.id,{epoch:store.epoch,command_id:'alias',decision:'confirm'}).undone,true);
  assert.equal(store.proposals(actor)[0].status,'undone');
  assert.equal(store.proposals(actor)[0].result.undone,true);
  throwsCode(()=>store.decide(actor,p.id,{epoch:store.epoch,command_id:'new-alias',decision:'confirm'}),'OPERATION_UNDONE');
  assert.equal(store.list(actor).length,0);
});

test('review: pagination cursors include tombstones and progress without duplicates',t=>{
  const {store,actor}=memory(t);for(let i=0;i<5;i++)store.manual(actor,command(store,'c'+i,'r'+i,'t'+i));
  store.manual(actor,command(store,'delete','r0','',1,'delete'));
  let cursor=0,more=true;const seq=[];let deleted=false;
  while(more){const p=store.pull(actor,cursor,2,store.epoch);seq.push(...p.changes.map(c=>c.cursor));deleted ||= p.changes.some(c=>c.record.deleted);assert.ok(p.cursor>=cursor);cursor=p.cursor;more=p.has_more;}
  assert.deepEqual(seq,[1,2,3,4,5,6]);assert.equal(deleted,true);
  assert.equal(store.pull(actor,cursor,2,store.epoch).cursor,cursor);
  throwsCode(()=>store.pull(actor,-1),'INVALID_CURSOR');throwsCode(()=>store.pull(actor,cursor+1,100,store.epoch),'CURSOR_AHEAD');
  throwsCode(()=>store.pull(actor,cursor),'EPOCH_REQUIRED');throwsCode(()=>store.pull(actor,0,100,'other-history'),'SYNC_RESET_REQUIRED');
});

test('review: business data and command receipts survive reopen and backup',t=>{
  const root=temp(t),db=join(root,'live.sqlite'),backup=join(root,'backup.sqlite');let store=new Store(db);const device=store.issueDevice('persistent');let actor=store.authenticate(device.token);
  const input=command(store,'persistent-command','r','saved');const original=store.manual(actor,input);store.backup(actor,backup);store.close();
  store=new Store(db);actor=store.authenticate(device.token);assert.deepEqual(store.manual(actor,input),original);assert.equal(store.pull(actor,0).changes.length,1);store.close();
  const restored=new Store(backup);const restoredActor=restored.authenticate(device.token);assert.equal(restored.list(restoredActor)[0].title,'saved');assert.deepEqual(restored.manual(restoredActor,input),original);restored.close();
});

test('review: failed commit leaves neither record nor change nor receipt',t=>{
  let abort=false;const {store,actor}=memory(t,{beforeCommit:()=>{if(abort)throw Error('injected crash before commit');}});
  abort=true;assert.throws(()=>store.manual(actor,command(store,'cmd','r','x')),/injected/);
  assert.equal(store.record('r'),null);assert.equal(store.pull(actor,0).changes.length,0);
  abort=false;assert.equal(store.manual(actor,command(store,'cmd','r','x')).status,'completed');
});

test('review: restored branch rejects old writes even when entity version matches again',t=>{
  const root=temp(t),snapshot=join(root,'snapshot.sqlite');let store=new Store(join(root,'live.sqlite'));
  let actor=store.authenticate(store.issueDevice('old-device').token);
  const oldEpoch=store.epoch;
  let oldWrite,proposal;
  try{
    store.manual(actor,command(store,'create','r','original'));
    proposal=store.propose(actor,{epoch:oldEpoch,request_id:'pending-before-restore',mutations:[mutation('pending','pending')]});
    makeBackup(store,actor,snapshot);
    store.manual(actor,command(store,'old-branch','r','old branch version two',1,'update'));
    oldWrite=command(store,'unsynced','r','old branch offline edit',2,'update');
  }finally{store.close();}
  const destination=join(root,'restored.sqlite');restore(snapshot,destination);store=new Store(destination);
  try{
    actor=store.authenticate(store.issueDevice('repaired-device').token);
    assert.notEqual(store.epoch,oldEpoch);
    store.manual(actor,command(store,'new-branch','r','new branch version two',1,'update'));
    assert.equal(store.record('r').version,oldWrite.base_version);
    throwsCode(()=>store.manual(actor,oldWrite),'SYNC_RESET_REQUIRED');
    const pushed=store.push(actor,[oldWrite]);assert.equal(pushed.results[0].error,'SYNC_RESET_REQUIRED');
    assert.equal(store.record('r').title,'new branch version two');
    throwsCode(()=>store.propose(actor,{epoch:oldEpoch,request_id:'old-new-proposal',mutations:[mutation('late','late')]}),'SYNC_RESET_REQUIRED');
    throwsCode(()=>store.decide(actor,proposal.id,{epoch:oldEpoch,command_id:'old-decision',decision:'confirm'}),'SYNC_RESET_REQUIRED');
    throwsCode(()=>store.undo(actor,'create',{epoch:oldEpoch,command_id:'old-undo'}),'SYNC_RESET_REQUIRED');
    assert.equal(store.proposals(actor).find(p=>p.id===proposal.id).status,'cancelled');
    throwsCode(()=>store.decide(actor,proposal.id,{epoch:store.epoch,command_id:'new-decision',decision:'confirm'}),'ALREADY_RESOLVED');
  }finally{store.close();}
});

test('review: every business write requires its originating epoch',t=>{
  const {store,actor}=memory(t);
  const input=command(store,'create','r','first');delete input.epoch;
  throwsCode(()=>store.manual(actor,input),'EPOCH_REQUIRED');
  throwsCode(()=>store.propose(actor,{request_id:'missing',mutations:[mutation('r','first')]}),'EPOCH_REQUIRED');
  const proposal=store.propose(actor,{epoch:store.epoch,request_id:'valid',mutations:[mutation('r','first')]});
  throwsCode(()=>store.decide(actor,proposal.id,{command_id:'confirm',decision:'confirm'}),'EPOCH_REQUIRED');
  store.decide(actor,proposal.id,{epoch:store.epoch,command_id:'confirm',decision:'confirm'});
  throwsCode(()=>store.undo(actor,'confirm',{command_id:'undo'}),'EPOCH_REQUIRED');
});
