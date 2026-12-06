import {mkdtempSync,mkdirSync} from 'node:fs';
import {resolve,join} from 'node:path';
import {Gateway} from '../gateway.mjs';
import {GatewayError} from '../http.mjs';
export const config={selfQQ:'123456789',ownerQQ:'987654321',backendUrl:'http://127.0.0.1:4180',backendToken:'b'.repeat(32),epoch:'epoch-test',providerId:'test',onebotUrl:'http://127.0.0.1:3000',onebotToken:'o'.repeat(32),webhookSecret:'w'.repeat(32)};
export function fixture(t,options={}){
  let now=Date.UTC(2026,11,4),number=0;const root=resolve('evidence/private');mkdirSync(root,{recursive:true});const path=join(mkdtempSync(join(root,'qq-')),'gateway.sqlite');
  const calls=[],sent=[],responses=new Map(),proposals=new Map(),changes=[];let reminders=[];
  const backend={verify:async()=> 'actor',changes:async()=>changes,messages:async()=>[],proposal:async id=>{if(!proposals.has(id))throw new GatewayError('NOT_FOUND',404);return {proposal:structuredClone(proposals.get(id))};},reminders:async()=>structuredClone(reminders),query:async()=>({run:{id:'run',status:'completed',assistant_message_id:'assistant'}}),request:async(path,body)=>{calls.push({path,body:structuredClone(body)});if(responses.has(body.request_id))return responses.get(body.request_id);const result={epoch:config.epoch,request_id:body.request_id,result:{status:body.decision==='cancel'?'cancelled':path.endsWith('/undo')?'undone':'completed'}};responses.set(body.request_id,result);return result;}};
  const transport={verify:async()=>{},send:async text=>{sent.push(text);return {state:'accepted',message_id:sent.length};}};
  let gateway=new Gateway(path,config,{backend,transport,clock:()=>now,sendIntervalMs:0,...options});
  const event=(text,overrides={})=>({post_type:'message',message_type:'private',sub_type:'friend',self_id:Number(config.selfQQ),user_id:Number(config.ownerQQ),message_id:++number,time:Math.floor(now/1000),message:[{type:'text',data:{text}}],...overrides});
  const submit=async(text)=>{const e=gateway.accept(event(text));await gateway.tick();return gateway.get('event',e.id);};
  const proposal=(id='proposal')=>{const p={id,version:1,conversation_id:'c',run_id:'run',kind:'records',status:'pending',summary:'添加日程',source_ids:['source'],issues:[],plan:{mutations:[{entity_id:'note',action:'create',payload:{title:'测试'}}],before:[null]},review_hash:'a'.repeat(64),expires_at:now+1800000,result:null};proposals.set(id,p);if(!changes.length)changes.push({kind:'source',entity:{id:'source',conversation_id:'c',text:'本人原始输入',locator:'message',sha256:'b'.repeat(64)}});return p;};
  const review=async(pid='proposal')=>{await submit('/查看 '+pid);const r=gateway.all('review').at(-1);while(r&&gateway.get('review',r.id).page<r.pages.length){const live=gateway.get('review',r.id);await submit(`/下一页 ${r.id} ${live.page+1}`);}return r;};
  const reopen=()=>{gateway.close();gateway=new Gateway(path,config,{backend,transport,clock:()=>now,sendIntervalMs:0,...options});return gateway;};
  t.after(()=>gateway.close());
  return {get g(){return gateway;},path,backend,transport,calls,sent,responses,proposals,changes,event,submit,proposal,review,reopen,setReminders:x=>{reminders=x;},advance:x=>now+=x,now:()=>now};
}
export const alarm=(now,extra={})=>({id:'alarm',epoch:config.epoch,entity_id:'event',version:1,title:'报名',event_title:'活动',kind:'event',occurrence_at:now+60000,checkpoint_id:null,timezone:'Asia/Shanghai',all_day:false,target_at:now+60000,fire_at:now,minutes:1,...extra});
