// Opt-in real provider check. Only synthetic activity text leaves this isolated fixture.
import assert from 'node:assert/strict';
import {mkdir,mkdtemp,writeFile} from 'node:fs/promises';
import {resolve,join} from 'node:path';
import {setTimeout as delay} from 'node:timers/promises';
import {Store} from '../foundation/store.mjs';
import {Attachments} from '../foundation/attachments.mjs';
import {createServer} from '../foundation/server.mjs';
import {createProviderRegistry} from '../foundation/providers/index.mjs';

const registry=createProviderRegistry(), catalog=registry.catalog();
const output=resolve('ops/evidence/first-acceptance');await mkdir(output,{recursive:true});
const report={at:new Date().toISOString(),real_model:false,status:'blocked',checks:{},providers:catalog.map(p=>({id:p.id,kind:p.kind,configured:p.configured})),scope:'Synthetic text activity in isolated SQLite; no UI, no personal database, no URL comprehension score.'};
let store,server;
try {
 const id=process.argv[2];
 if(!id||!catalog.some(p=>p.id===id&&p.configured&&p.capabilities.tools)){report.reason='CONFIGURED_TOOL_PROVIDER_REQUIRED';}
 else {
  const dir=await mkdtemp(join(output,'private-'));store=new Store(join(dir,'db.sqlite'));
  const device=store.issueDevice('owner');
  server=createServer(store,{attachments:new Attachments(store,{directory:join(dir,'attachments')}),chatProviders:registry,chatOptions:{memoryOptions:{automatic:false}},logger:()=>{}});
  await new Promise(r=>server.listen(0,'127.0.0.1',r));
  const api=async(path,body)=>{const r=await fetch(`http://127.0.0.1:${server.address().port}`+path,{method:body?'POST':'GET',headers:{Authorization:'Bearer '+device.token,'X-Jingjing-Protocol':'4','Content-Type':'application/json'},...(body?{body:JSON.stringify(body)}:{})});assert.equal(r.status,200);return r.json();};
  await api('/v1/chat/conversations',{epoch:store.epoch,request_id:'create-demo',conversation_id:'demo',title:'虚构验收活动'});
  await api('/v1/chat/conversations/demo/messages',{epoch:store.epoch,request_id:'send-demo',message_id:'demo-message',run_id:'demo-run',provider_id:id,text:'这是虚构测试资料，不是知乎赛事：请生成一个日程草案，标题为鲸鲸验收演练，活动时间北京时间2026年12月12日14:00至16:00，报名截止2026年12月10日18:00，地点线上。不设置提醒，不拆任务，等待我确认。请使用日程记录工具。',attachments:[]});
  report.real_model=true;
  let run;const deadline=Date.now()+190000;
  do{await delay(200);run=store.chat.raw('run','demo-run');}while(['running','queued'].includes(run?.status)&&Date.now()<deadline);
  report.run_status=run?.status;report.provider_id=id;assert.equal(run?.status,'completed');
  const proposals=store.db.prepare("SELECT json FROM agent_entities WHERE kind='proposal'").all().map(r=>JSON.parse(r.json));
  await writeFile(join(dir,'proposals.json'),JSON.stringify(proposals,null,2));
  assert.equal(proposals.length,1);const p=proposals[0];assert.equal(p.status,'pending');assert.equal(p.plan.mutations.length,1);
  const m=p.plan.mutations[0],e=m.payload.event;
  assert.equal(m.action,'create');assert.equal(m.payload.title,'鲸鲸验收演练');assert.equal(e.start_at,Date.parse('2026-12-12T14:00:00+08:00'));assert.equal(e.end_at,Date.parse('2026-12-12T16:00:00+08:00'));assert(e.checkpoints.some(c=>c.at===Date.parse('2026-12-10T18:00:00+08:00')));
  assert.equal(store.record(m.entity_id),null);report.checks.extraction_and_no_write_before_confirmation=true;
  const reviewed=(await api(`/v1/agent/proposals/${p.id}?epoch=${store.epoch}`)).proposal;
  const body={epoch:store.epoch,request_id:'fixture-confirm',proposal_version:reviewed.version,review_hash:reviewed.review_hash,decision:'confirm'};
  const result=await api(`/v1/agent/proposals/${p.id}/decision`,body);assert.equal(result.result.status,'completed');assert.equal(store.record(m.entity_id).title,'鲸鲸验收演练');
  assert.deepEqual(await api(`/v1/agent/proposals/${p.id}/decision`,body),result);assert.equal(store.record(m.entity_id).version,1);
  report.checks.confirmation_and_idempotent_replay=true;report.status='passed';
 }
}catch(e){report.status='failed';report.reason=e.code??e.name??'CHECK_FAILED';}
finally{if(server){server.chatRuntime.close();server.voiceRuntime.close();server.closeAllConnections();await new Promise(r=>server.close(r));await Promise.allSettled([...server.chatRuntime.running.values()].map(x=>x.promise));}store?.close();await writeFile(join(output,'model-check.json'),JSON.stringify(report,null,2)+'\n');console.log(JSON.stringify(report));}
if(report.status!=='passed')process.exitCode=2;
