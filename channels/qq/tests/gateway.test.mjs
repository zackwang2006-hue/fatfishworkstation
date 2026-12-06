import test from 'node:test';import assert from 'node:assert/strict';
import {Gateway,validateConfig} from '../gateway.mjs';
import {fixture,config,alarm} from './helpers.mjs';

test('100 independent channel events survive duplicate/out-of-order/restart without repeated backend requests',async t=>{
  const f=fixture(t,{rateLimit:200}),events=Array.from({length:100},(_,i)=>f.event('链接 https://example.com/'+i,{time:Math.floor(f.now()/1000)-(i%4)}));
  for(const e of [...events].reverse()){f.g.accept(e);f.g.accept(e);}await f.g.tick();f.reopen();await f.g.tick();await f.g.tick();
  assert.equal(f.g.all('event').length,100);assert(f.g.all('event').every(x=>x.status==='done'));assert.equal(f.calls.filter(x=>x.path.endsWith('/messages')).length,100);
  f.advance(600000);for(const e of events)f.g.accept(e);await f.g.tick();assert.equal(f.calls.filter(x=>x.path.endsWith('/messages')).length,100);assert.equal(f.g.all('outbox').length,100);
});
for(const [name,override] of [['group',{message_type:'group'}],['stranger',{user_id:111111}],['temporary',{sub_type:'group'}],['self mismatch',{self_id:111111}],['notice',{post_type:'notice'}],['bad message id',{message_id:1.2}],['stale',{time:1}]])test('reject '+name,t=>{const f=fixture(t);assert.throws(()=>f.g.accept(f.event('text',override)));assert.equal(f.g.all('event').length,0);});
test('same event id cannot change content; size and persistent rate limit',t=>{const f=fixture(t,{rateLimit:2}),e=f.event('a');f.g.accept(e);assert.throws(()=>f.g.accept({...e,message:'other'}),{code:'EVENT_ID_CONFLICT'});f.g.accept(f.event('b'));f.reopen();assert.throws(()=>f.g.accept(f.event('c')),{code:'RATE_LIMIT'});assert.throws(()=>f.g.accept(f.event('x'.repeat(17000))),{code:'MESSAGE_TOO_LARGE'});});
test('image and raw CQ input do not reach model or become commands',async t=>{const f=fixture(t);f.g.accept(f.event('',{message:[{type:'image',data:{file:'x'}}]}));await f.g.tick();f.g.accept(f.event('',{message:'[CQ:image,file=x]'}));await f.g.tick();assert.equal(f.calls.length,0);assert.equal(f.g.all('event').length,2);});
test('literal confirmation is never model or mutation input',async t=>{const f=fixture(t);for(const s of ['确认','取消','撤销','/确认 bogus'])await f.submit(s);assert.equal(f.calls.length,0);});
for(let n=0;n<10;n++)test(`decision set ${n+1}: complete review, confirm/cancel/undo use stable IDs`,async t=>{
  const f=fixture(t,{rateLimit:200}),p=f.proposal();let r=await f.review();assert.equal(f.calls.length,0);await f.submit('/确认 '+r.id);assert.equal(f.calls.length,1);assert.equal(f.calls[0].body.review_hash,p.review_hash);
  await f.submit('/确认 '+r.id);assert.equal(f.calls.length,1);
  p.version++;p.status='confirmed';p.result={undo_until:f.now()+72*3600000};r=await f.review();await f.submit('/撤销 '+r.id);assert.equal(f.calls.at(-1).path,'/v1/agent/proposals/proposal/undo');
  const other=f.proposal('cancel');r=await f.review(other.id);await f.submit('/取消 '+r.id);assert.equal(f.calls.at(-1).body.decision,'cancel');assert.equal(new Set(f.calls.map(c=>c.body.request_id)).size,3);
});
test('long review requires delivery and every next-page acknowledgement',async t=>{
  const f=fixture(t,{rateLimit:200});f.proposal().plan.description='正文'.repeat(1800);await f.submit('/查看 proposal');const r=f.g.all('review')[0];assert(r.pages.length>5);
  await f.submit('/确认 '+r.id);assert.equal(f.calls.length,0);await f.submit(`/下一页 ${r.id} 3`);assert.equal(f.g.get('review',r.id).page,1);
  while(f.g.get('review',r.id).page<r.pages.length)await f.submit(`/下一页 ${r.id} ${f.g.get('review',r.id).page+1}`);
  await f.submit('/确认 '+r.id);assert.equal(f.calls.length,1);
});
test('failed delivery cannot authorize; unknown send is not retried after restart',async t=>{
  const f=fixture(t);f.proposal();f.transport.send=async()=>({state:'uncertain'});await f.submit('/查看 proposal');const r=f.g.all('review')[0];f.reopen();await f.submit('/确认 '+r.id);assert.equal(f.calls.length,0);assert(f.g.all('outbox').some(x=>x.state==='uncertain'));
});
for(const change of ['version','review_hash','expiry'])test('cross-client/expired review rejects '+change,async t=>{const f=fixture(t),p=f.proposal(),r=await f.review();if(change==='version')p.version++;else if(change==='review_hash')p.review_hash='c'.repeat(64);else f.advance(600001);await f.submit('/确认 '+r.id);assert.equal(f.calls.length,0);});
test('lost decision receipt retries exact immutable request after restart and review expiration',async t=>{
  const f=fixture(t),p=f.proposal(),r=await f.review(),original=f.backend.request;let first=true;
  f.backend.request=async(path,body)=>{const result=await original(path,body);if(first){first=false;p.version++;throw Error('lost response');}return result;};
  await f.submit('/确认 '+r.id);assert.equal(f.calls.length,1);f.advance(600001);f.reopen();await f.g.tick();assert.equal(f.calls.length,2);assert.deepEqual(f.calls[0],f.calls[1]);assert.equal(f.responses.size,1);assert.match(f.sent.at(-1),/completed/);
});
test('whole bill import and huge proposals never issue incomplete review token',async t=>{const f=fixture(t);f.proposal().kind='bill_import';await f.submit('/查看 proposal');const p=f.proposal('large');p.plan.text='x'.repeat(60000);await f.submit('/查看 large');assert.equal(f.g.all('review').length,0);assert.equal(f.calls.length,0);});
test('binding change refuses old history',t=>{const f=fixture(t);assert.throws(()=>new Gateway(f.path,{...config,ownerQQ:'111111111'}),{code:'BINDING_CHANGED_NEW_DIRECTORY_REQUIRED'});});
test('network endpoint restrictions and secret validation',()=>{for(const url of ['https://example.com','http://localhost:3000','http://127.0.0.1:3000/path','http://user:pass@127.0.0.1:3000'])assert.throws(()=>validateConfig({...config,onebotUrl:url}));assert.throws(()=>validateConfig({...config,webhookSecret:'short'}));});
test('crash in sending marks uncertain, manual reconciliation is explicit',t=>{const f=fixture(t);f.g.enqueue('a','test');const row=f.g.all('outbox')[0];row.state='sending';f.g.put('outbox',row.id,row);f.reopen();assert.equal(f.g.get('outbox',row.id).state,'uncertain');assert.throws(()=>f.g.reconcile(row.id));f.g.reconcile(row.id,{messageId:22});assert.equal(f.g.get('outbox',row.id).message_id,22);});
test('server failure stops sending cached reminders and content',async t=>{const f=fixture(t);f.g.enqueue('a','test');f.backend.verify=async()=>{throw Error('offline');};await f.g.tick();assert.equal(f.sent.length,0);assert.equal(f.g.get('meta','health').ok,false);});
