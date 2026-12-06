import test from 'node:test';import assert from 'node:assert/strict';
import {mkdtempSync,mkdirSync} from 'node:fs';import {resolve,join} from 'node:path';import {setTimeout as delay} from 'node:timers/promises';
import {Store} from '../../../foundation/store.mjs';import {createServer} from '../../../foundation/server.mjs';import {RECORD_EXAMPLES} from '../../../foundation/agent-tools.mjs';
import {Gateway} from '../gateway.mjs';import {Backend} from '../http.mjs';import {config} from './helpers.mjs';
async function fixture(t,{link=false,sourceWorks=false,eventPlan=false}={}){
 let now=Date.UTC(2026,11,4),seq=0;const root=resolve('evidence/private');mkdirSync(root,{recursive:true});const dir=mkdtempSync(join(root,'real-foundation-')),store=new Store(join(dir,'foundation.sqlite'),{clock:()=>now}),device=store.issueDevice('QQ integration owner'),actor=store.authenticate(device.token),sent=[];
 const providers={catalog:()=>[{id:'test',name:'Synthetic',configured:true,capabilities:{text:true,tools:true,attachments:false}}],async *stream(input){
   if(link&&input.round===1)yield {type:'tool_call',id:'link',name:'read_url',arguments:{url:'https://example.com/activity'}};
   else if(input.round===(link?2:1)){const payload=eventPlan?structuredClone(RECORD_EXAMPLES.event):RECORD_EXAMPLES.note;if(eventPlan){payload.event.start_at=now+3600000;payload.event.source_url='https://example.com/activity';payload.event.checkpoints=[{id:'registration',title:'报名截止',at:now+1800000,kind:'registration_deadline',completed:false,reminder_minutes:[10]}];}yield {type:'tool_call',id:'propose',name:'propose_records',arguments:{summary:'安排活动',source_ids:link&&sourceWorks?[JSON.parse(input.messages.at(-1).text).source_id]:[],issues:[],mutations:[{entity_id:eventPlan?'qq-event':'qq-note',base_version:0,action:'create',payload}]}};}
   else yield {type:'delta',text:'狗修金，草案已准备，核对后再确认。'};
   yield {type:'done',usage:null};
 }};
 const server=createServer(store,{logger:()=>{},chatProviders:providers,chatOptions:{memoryOptions:{automatic:false}},agentSources:{readUrl:async()=>{if(sourceWorks)return {locator:'https://example.com/activity',title:'活动原文',text:'活动北京时间2026年12月4日09:00开始，报名截止08:30。',fetched_at:now};throw Object.assign(Error('URL_FETCH_FAILED'),{code:'URL_FETCH_FAILED'});}}});
 await new Promise(r=>server.listen(0,'127.0.0.1',r));const cfg={...config,backendUrl:'http://127.0.0.1:'+server.address().port,backendToken:device.token,epoch:store.epoch};
 const gateway=new Gateway(join(dir,'gateway.sqlite'),cfg,{clock:()=>now,sendIntervalMs:0,transport:{verify:async()=>{},send:async text=>{sent.push(text);return {state:'accepted',message_id:sent.length};}}});
 t.after(async()=>{gateway.close();server.chatRuntime.close();server.voiceRuntime?.close();await Promise.allSettled([...server.chatRuntime.running.values()].map(x=>x.promise));server.closeAllConnections();await new Promise(r=>server.close(r));store.close();});
 const send=async text=>{const e=gateway.accept({post_type:'message',message_type:'private',sub_type:'friend',self_id:Number(cfg.selfQQ),user_id:Number(cfg.ownerQQ),message_id:++seq,time:Math.floor(now/1000),message:[{type:'text',data:{text}}]});for(let i=0;i<100;i++){await gateway.tick();const live=gateway.get('event',e.id);if(live.status==='done')return live;await delay(10);}throw Error(JSON.stringify({event:gateway.get('event',e.id),health:gateway.get('meta','health')}));};
 const review=async pid=>{await send('/查看 '+pid);const r=gateway.all('review').at(-1);assert(r,JSON.stringify(gateway.all('event').at(-1)));while(gateway.get('review',r.id).page<r.pages.length)await send(`/下一页 ${r.id} ${gateway.get('review',r.id).page+1}`);return r;};
 return {store,actor,gateway,cfg,send,review,sent,advance:ms=>now+=ms,now:()=>now};
}
test('real foundation HTTP: chat -> proposal -> full review -> confirm -> 72h undo',async t=>{
 const f=await fixture(t);await f.send('帮我记一条笔记');assert.equal(f.store.list(f.actor).length,0);
 const {proposal:p}={proposal:(await new Backend(f.cfg).changes()).find(x=>x.kind==='proposal').entity};
 let r=await f.review(p.id);await f.send('/确认 '+r.id);assert.equal(f.store.record('qq-note').deleted,false);assert.match(f.sent.at(-1),/completed/);
 r=await f.review(p.id);await f.send('/撤销 '+r.id);assert.equal(f.store.record('qq-note').deleted,true);assert.match(f.sent.at(-1),/undone/);
});
test('real foundation HTTP: cross-client confirmation invalidates old QQ preview',async t=>{
 const f=await fixture(t);await f.send('添加笔记');const p=(await new Backend(f.cfg).changes()).find(x=>x.kind==='proposal').entity,r=await f.review(p.id);
 f.store.agent.decide(f.actor,p.id,{epoch:f.store.epoch,request_id:'desktop-confirm',proposal_version:p.version,review_hash:p.review_hash,decision:'confirm'});
 await f.send('/确认 '+r.id);assert.match(f.sent.at(-1),/REVIEW_CHANGED/);assert.equal(f.store.list(f.actor).length,1);
});
test('real source failure remains a failed tool receipt, never fabricated as fetched',async t=>{
 const f=await fixture(t,{link:true});await f.send('https://example.com/activity 请安排');const changes=await new Backend(f.cfg).changes(),tool=changes.find(x=>x.kind==='tool_call'&&x.entity.name==='read_url').entity;
 assert.equal(tool.status,'failed');assert(!changes.some(x=>x.kind==='source'&&x.entity.kind==='url'));assert.equal(f.store.list(f.actor).length,0);
});
test('real HTTP: link provenance -> event with registration deadline -> full review -> calendar',async t=>{
 const f=await fixture(t,{link:true,sourceWorks:true,eventPlan:true});await f.send('把 https://example.com/activity 活动和报名截止安排进日程');const changes=await new Backend(f.cfg).changes();assert(changes.some(x=>x.kind==='source'&&x.entity.kind==='url'&&x.entity.text.includes('08:30')));const p=changes.find(x=>x.kind==='proposal').entity;assert.equal(f.store.list(f.actor).length,0);
 const r=await f.review(p.id);assert(r.pages.join('').includes('报名截止'));assert(r.pages.join('').includes('活动原文'));await f.send('/确认 '+r.id);const record=f.store.record('qq-event');assert.equal(record.event.checkpoints[0].kind,'registration_deadline');assert.equal(record.event.source_url,'https://example.com/activity');assert.equal(record.event.start_at,f.now()+3600000);
});
test('real reminder plan follows creation and completion',async t=>{
 const f=await fixture(t);await f.send('/提醒 开启 全部');const payload=structuredClone(RECORD_EXAMPLES.event);payload.title='QQ真实计划测试';payload.event.start_at=f.now()+60000;payload.event.end_at=f.now()+120000;payload.event.reminder_minutes=[1];payload.event.checkpoints=[];payload.event.recurrence=null;
 f.store.manual(f.actor,{epoch:f.store.epoch,command_id:'event-create',entity_id:'event-real',base_version:0,action:'create',payload});
 await f.gateway.planReminders();assert.equal(f.gateway.all('outbox').filter(x=>x.reminder).length,1);
 const before=f.store.record('event-real'),completed=structuredClone(payload);completed.event.completed=true;
 f.store.manual(f.actor,{epoch:f.store.epoch,command_id:'event-complete',entity_id:'event-real',base_version:before.version,action:'update',payload:completed});await f.gateway.tick();assert.equal(f.gateway.all('outbox').find(x=>x.reminder).state,'cancelled');
});
for(let i=0;i<10;i++)test(`real HTTP decision cycle ${i+1}: cancel, new review, confirm and undo`,async t=>{
 const f=await fixture(t);await f.send('帮我添加笔记');let p=(await new Backend(f.cfg).changes()).find(x=>x.kind==='proposal').entity,r=await f.review(p.id);await f.send('/取消 '+r.id);assert.equal(f.store.list(f.actor).length,0);
 await f.send('/新对话');await f.send('重新添加这条笔记');const changes=await new Backend(f.cfg).changes();p=changes.filter(x=>x.kind==='proposal'&&x.entity.id!==p.id).at(-1).entity;r=await f.review(p.id);await f.send('/确认 '+r.id);assert.equal(f.store.record('qq-note').deleted,false);
 r=await f.review(p.id);await f.send('/撤销 '+r.id);assert.equal(f.store.record('qq-note').deleted,true);
});
