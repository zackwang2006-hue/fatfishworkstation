/** Actual Electron + Android chat through one isolated backend and explicit synthetic provider. */
import assert from 'node:assert/strict';
import { createServer as createHttpServer } from 'node:http';
import { randomUUID, createHash } from 'node:crypto';
import { spawn, spawnSync } from 'node:child_process';
import { readFile, writeFile, rename, mkdir, mkdtemp, readdir } from 'node:fs/promises';
import { resolve, join, dirname } from 'node:path';
import { fileURLToPath } from 'node:url';
import { once } from 'node:events';
import { isDeepStrictEqual } from 'node:util';
import { setTimeout as delay } from 'node:timers/promises';
import { Store } from '../foundation/store.mjs';
import { Attachments } from '../foundation/attachments.mjs';
import { createServer } from '../foundation/server.mjs';
import {lifeNodePayload,achievementPayload} from '../foundation/contracts/life.mjs';
import {billAccountPayload,billEntryPayload} from '../foundation/contracts/bill.mjs';

const root=resolve(dirname(fileURLToPath(import.meta.url)),'..'), version=JSON.parse(await readFile(join(root,'foundation/package.json'),'utf8')).version;
const serial=process.argv[2]??'emulator-5556';
assert.match(serial,/^emulator-\d+$/,'Only an explicitly selected test emulator is supported');
const adb=join(process.env.LOCALAPPDATA,'Android','Sdk','platform-tools','adb.exe');
const runId=randomUUID(), privateRoot=join(root,'foundation/evidence/private');await mkdir(privateRoot,{recursive:true});
const runPath=await mkdtemp(join(privateRoot,'agent-cross-')), bridgeDir=join(runPath,'windows-bridge');await mkdir(bridgeDir);
const outputPath=join(root,'foundation/evidence',version);await mkdir(outputPath,{recursive:true});
const store=new Store(join(runPath,'jingjing.sqlite')), owner=store.issueDevice('cross-owner'), mobile=store.issueDevice('cross-mobile');
const serverEvents=[];
const actor=store.authenticate(owner.token);
store.manual(actor,{epoch:store.epoch,command_id:'seed-cash',entity_id:'cross-cash',base_version:0,action:'create',payload:billAccountPayload('跨端测试现金')});
store.manual(actor,{epoch:store.epoch,command_id:'seed-root',entity_id:'cross-root',base_version:0,action:'create',payload:lifeNodePayload('我')});
function payloadFor(index){
 const title=`Agent跨端第${index+1}项`,detail='完整影响预览 🐳 中文与 English。'.repeat(20);
 switch(index%5){
  case 0:return {title,event:{start_at:Date.parse('2026-12-10T10:00:00+08:00'),end_at:Date.parse('2026-12-10T11:00:00+08:00'),timezone:'Asia/Shanghai',all_day:false,description:detail,location:'合成测试地点',source_url:'',completed:false,reminder_minutes:[60],checkpoints:[{id:'deadline',title:'报名截止',at:Date.parse('2026-12-08T18:00:00+08:00'),kind:'registration_deadline',completed:false,reminder_minutes:[1440]}],recurrence:null,exceptions:[]}};
  case 1:return {title,type:'note',content_version:1,content:{blocks:[{id:'p',type:'paragraph',runs:[{text:detail,marks:{bold:true,color:'#ff0000',font_size:18,href:null}}]}]}};
  case 2:return lifeNodePayload(title,'cross-root',{description:detail,attention:65,knowledge:[{id:'knowledge',title:'可核对知识点',completed:false}]});
  case 3:return achievementPayload(title,{kind:'record',description:detail,date:'2026-12-03',achieved:true});
  default:return billEntryPayload(title,{date:'2026-12-03',amount_minor:29+index,account_id:'cross-cash',category:'合成测试',description:detail});
 }
}
let providerCalls=0;const checks={};
const chatProviders={catalog:()=>[{id:'fixture',name:'明确标注的合成Agent',configured:true,capabilities:{text:true,attachments:false,tools:true}}],probe:async()=>({ok:true,status:'connected'}),async *stream({messages,signal,round}){
 providerCalls++;const text=messages.find(m=>m.role==='user').text,index=Number(/^agent-case-(\d+)/.exec(text)?.[1]);assert(Number.isInteger(index));
 if(round===1){yield {type:'delta',text:'正在整理可核对草案。'};yield {type:'tool_call',id:'call-'+index,name:'propose_records',arguments:{summary:'请核对第'+(index+1)+'项完整改动',mutations:[{entity_id:'agent-cross-record-'+index,base_version:0,action:'create',payload:payloadFor(index)}],source_ids:[],issues:[]}};yield {type:'done'};return;}
 const observation=JSON.parse(messages.at(-1).text);assert.equal(observation.requires_user_confirmation,true);yield {type:'delta',text:'草案已生成，等待你确认；尚未写入业务记录。'};await delay(100,undefined,{signal});yield {type:'done',usage:{input_tokens:10,output_tokens:20,total_tokens:30}};
}};
const server=createServer(store,{chatProviders,chatOptions:{memoryOptions:{automatic:false}},attachments:new Attachments(store,{directory:join(runPath,'attachments')}),logger:()=>{}});
// Diagnostics only: label the two synthetic test devices without retaining credentials.
// Do not alter responses or synchronization scheduling.
server.on('request',(req,res)=>{const started=performance.now(),label=req.headers.authorization===`Bearer ${owner.token}`?'windows':req.headers.authorization===`Bearer ${mobile.token}`?'android':'anonymous';const path=new URL(req.url,'http://127.0.0.1').pathname;const route=({'/v1/capabilities':'capabilities','/v1/sync/pull':'sync.pull','/v1/sync/push':'sync.push','/v1/attachments':'attachments.list','/v1/proposals':'proposals.list'})[path]??'other';res.on('finish',()=>serverEvents.push({client:label,route,status:res.statusCode,duration_ms:Math.round((performance.now()-started)*100)/100,host_monotonic_ms:performance.now()}));});
await new Promise(done=>server.listen(0,'127.0.0.1',done));const port=server.address().port;
const controlKey=randomUUID();let pendingAndroid=null;const androidResults=new Map();
const control=createHttpServer(async(req,res)=>{
  const send=(status,data)=>{res.writeHead(status,{'Content-Type':'application/json'});res.end(JSON.stringify(data));};
  try{
    const url=new URL(req.url,'http://127.0.0.1');
    if(url.searchParams.get('key')!==controlKey||url.searchParams.get('client')!=='android')return send(403,{error:'TEST_KEY_REQUIRED'});
    if(req.method==='GET'&&url.pathname==='/next')return send(200,{command:pendingAndroid});
    if(req.method==='POST'&&url.pathname==='/result'){
      const chunks=[];let bytes=0;for await(const part of req){bytes+=part.length;if(bytes>1024*1024)throw Error('BRIDGE_RESULT_TOO_LARGE');chunks.push(part);}
      const value=JSON.parse(Buffer.concat(chunks).toString('utf8'));if(!pendingAndroid||value.request_id!==pendingAndroid.id)return send(409,{error:'STALE_TEST_RESULT'});
      androidResults.set(value.request_id,value);pendingAndroid=null;return send(200,{ok:true});
    }
    send(404,{error:'NOT_FOUND'});
  }catch(error){send(400,{error:error.message});}
});
await new Promise(done=>control.listen(0,'127.0.0.1',done));const controlPort=control.address().port;
const children=[],reversed=[],rounds=[],clientFingerprints={};let windowsLog='',androidLog='',failure;
async function fileHash(path){return createHash('sha256').update(await readFile(path)).digest('hex');}
async function treeHashes(directory,prefix=''){
  const result={};for(const entry of await readdir(directory,{withFileTypes:true})){
    const name=prefix+entry.name;if(entry.isDirectory())Object.assign(result,await treeHashes(join(directory,entry.name),name+'/'));
    else if(entry.isFile())result[name]=await fileHash(join(directory,entry.name));else throw Error('Unexpected packaged source entry');
  }return result;
}
async function backendHashes(directory=join(root,'foundation'),prefix=''){
  const result={};for(const entry of await readdir(directory,{withFileTypes:true})){
    if(['data','evidence','node_modules'].includes(entry.name))continue;
    const name=prefix+entry.name;if(entry.isDirectory())Object.assign(result,await backendHashes(join(directory,entry.name),name+'/'));
    else if(entry.isFile()&&/\.(mjs|json|py|sha256)$/.test(entry.name))result[name]=await fileHash(join(directory,entry.name));
  }return result;
}
function adbRun(args){const result=spawnSync(adb,['-s',serial,...args],{encoding:'utf8',windowsHide:true,timeout:15000});if(result.status!==0)throw Error(`ADB failed: ${result.stderr?.slice(-1200)}`);return result.stdout.trim();}
async function atomicJson(path,value){
  const temporary=path+'.'+randomUUID()+'.tmp';await writeFile(temporary,JSON.stringify(value));
  // Windows readers can briefly hold a file handle that denies replacement.
  // Keep the same immutable request, retry only that atomic publication.
  for(let attempt=0;;attempt++)try{await rename(temporary,path);return;}catch(error){
    if(!['EPERM','EACCES','EBUSY'].includes(error.code)||attempt>=50)throw error;
    await delay(20);
  }
}
async function rpc(client,action,values={},timeout=15000){
  if(client==='android')action=action.replace('bill-record','billing-record').replace('bill-status','billing-status');
  const request={id:randomUUID(),action,...values};const dispatchAt=performance.now();
  if(client==='windows')await atomicJson(join(bridgeDir,'request.json'),request);else{assert.equal(pendingAndroid,null);pendingAndroid=request;}
  const start=performance.now();
  while(performance.now()-start<timeout){
    let response;
    if(client==='windows'){try{response=JSON.parse(await readFile(join(bridgeDir,'response.json'),'utf8'));}catch(error){if(!['ENOENT','SyntaxError'].includes(error.code??error.name))throw error;}}
    else response=androidResults.get(request.id);
    if(response?.request_id===request.id){androidResults.delete(request.id);assert.equal(response.ok,true,`${client}: ${response.error??'bridge failed'}`);response.bridge_elapsed_ms=Math.round((performance.now()-dispatchAt)*100)/100;return response;}
    await delay(50);
  }
  throw Error(`${client} ${action} timed out`);
}
async function awaitChat(client,conversationId,predicate,timeout=20000){
  const started=performance.now();let state;
  while(performance.now()-started<timeout){state=await rpc(client,'read-chat-status',{conversation_id:conversationId},timeout);if(predicate(state))return state;await delay(100);}
  throw Error(client+' chat did not converge: '+JSON.stringify({runs:state?.chat?.runs,mounted:state?.visible?.mounted,conversation:state?.visible?.conversation_id}));
}
async function awaitAgent(client,conversationId,predicate,timeout=25000){
 const start=performance.now();let state;
 while(performance.now()-start<timeout){state=await rpc(client,'read-agent-status',{conversation_id:conversationId},timeout);if(predicate(state))return state;await delay(100);}
 throw Error(client+' agent did not converge: '+JSON.stringify({proposal_states:state?.agent?.proposals?.map(p=>({id:p.id,status:p.status})),review:state?.agent_review?.mounted,visible:state?.visible?.mounted}));
}
function hasCard(state,id){const p=state.agent?.proposals?.find(p=>p.id===id),labels={pending:/待确认|等待你确认/,confirmed:/已执行|已确认执行/,cancelled:/已取消/,undone:/已撤销/};return !!p&&state.visible?.mounted===true&&state.visible.agent_cards?.some(c=>c.mounted===true&&c.kind==='proposal'&&isDeepStrictEqual(c.entity,p)&&typeof c.text==='string'&&c.text.includes(p.summary)&&(labels[p.status]?.test(c.text)??false));}
function assertRenderedPlan(text,payload,client){
 const marker=client==='windows'?'执行后完整内容':'确认后完整内容';
 assert(text.includes(marker),'Rendered after-state section is absent');
 // Exclude source quotations and Windows collapsed JSON, so these cannot mask
 // a regression to a title-only user-facing business preview.
 const rendered=text.slice(text.lastIndexOf(marker)+marker.length).split('查看全部保存内容')[0];
 const contains=value=>assert(rendered.includes(String(value)),`${client} rendered ${payload.type??'event'} preview omitted ${String(value).slice(0,70)}`);
 contains(payload.title);
 contains(payload.event?.description??payload.content?.description??payload.content.blocks.map(b=>b.runs.map(r=>r.text).join('')).join('\n'));
 if(payload.event){
   const clock=t=>client==='windows'?new Date(t).toLocaleString('zh-CN',{hour12:false,timeZone:'Asia/Shanghai'}):new Date(t+8*3600000).toISOString().slice(0,16).replace('T',' ');
   contains(clock(payload.event.start_at));contains(clock(payload.event.end_at));contains(payload.event.location);contains(client==='windows'?'未完成':'整个活动已完成：否');
   for(const c of payload.event.checkpoints){contains(c.title);contains(clock(c.at));}
 }else if(payload.type==='life_node'){contains('65');contains('可核对知识点');contains(client==='windows'?'我':'cross-root');}
 else if(payload.type==='achievement'){contains(payload.content.date);contains('已达成');}
 else if(payload.type==='bill_entry'){contains((payload.content.amount_minor/100).toFixed(2));contains(payload.content.currency);contains(payload.content.date);contains(payload.content.category);contains('跨端测试现金');}
 return rendered;
}
try{
  assert.equal(adbRun(['shell','getprop','ro.kernel.qemu']),'1','Refusing physical device');
  const appVersion=JSON.parse(await readFile(join(root,'apps/windows/dist/WhaleWorkbench-win32-x64/resources/app/package.json'),'utf8')).version;
  assert.equal(appVersion,version,'Rebuild the Windows app first');
  assert(adbRun(['shell','dumpsys','package','cn.jingjing.workstation.dev']).split(/\r?\n/).some(line=>line.trim()===`versionName=${version}`),'Install the new Android package first');
  const installedPath=adbRun(['shell','pm','path','cn.jingjing.workstation.dev']).replace(/^package:/,'');
  assert.match(installedPath,/^\/data\/app\/[A-Za-z0-9_/.+=~-]+\/base\.apk$/,'Unexpected installed APK path');
  const installedHash=adbRun(['shell','sha256sum',installedPath]).match(/^([a-f0-9]{64})\s/);
  assert(installedHash,'Could not hash installed APK');
  clientFingerprints.android_apk_sha256=installedHash[1];
  const testPath=adbRun(['shell','pm','path','cn.jingjing.workstation.dev.test']).replace(/^package:/,'');
  assert.match(testPath,/^\/data\/app\/[A-Za-z0-9_/.+=~-]+\/base\.apk$/,'Unexpected installed test APK path');
  const testHash=adbRun(['shell','sha256sum',testPath]).match(/^([a-f0-9]{64})\s/);assert(testHash,'Could not hash installed test APK');
  clientFingerprints.android_test_apk_sha256=testHash[1];
  clientFingerprints.android_test_source_sha256=await treeHashes(join(root,'apps/android/app/src/androidTest'));
  clientFingerprints.windows_source_sha256=await treeHashes(join(root,'apps/windows/dist/WhaleWorkbench-win32-x64/resources/app'));
  clientFingerprints.harness_sha256=await fileHash(fileURLToPath(import.meta.url));
  clientFingerprints.backend_source_sha256=await backendHashes();
  for(const target of [port,controlPort]){adbRun(['reverse',`tcp:${target}`,`tcp:${target}`]);reversed.push(target);}
  const credentialsPath=join(runPath,'windows.credentials.local.json');await writeFile(credentialsPath,JSON.stringify(owner));
  const configPath=join(runPath,'cross-config.json');await writeFile(configPath,JSON.stringify({phase:'cross',bridgeDir,baseUrl:`http://127.0.0.1:${port}`,credentialsPath,outputPath:runPath}));
  const environment={...process.env,JINGJING_SMOKE_CONFIG:configPath};delete environment.ELECTRON_RUN_AS_NODE;
  const desktop=spawn(join(root,'apps/windows/dist/WhaleWorkbench-win32-x64/WhaleWorkbench.exe'),[],{env:environment,windowsHide:true,stdio:['ignore','pipe','pipe']});children.push(desktop);
  desktop.stdout.on('data',b=>windowsLog+=b);desktop.stderr.on('data',b=>windowsLog+=b);
  const android=spawn(adb,['-s',serial,'shell','am','instrument','-w','-e','suite','chat_bridge','-e','baseUrl',`http://127.0.0.1:${port}`,'-e','token',mobile.token,'-e','controlUrl',`http://127.0.0.1:${controlPort}`,'-e','controlKey',controlKey,'cn.jingjing.workstation.dev.test/cn.jingjing.workstation.FoundationInstrumentation'],{windowsHide:true,stdio:['ignore','pipe','pipe']});children.push(android);
  android.stdout.on('data',b=>androidLog+=b);android.stderr.on('data',b=>androidLog+=b);
  await rpc('windows','read-status',{},60000);await rpc('android','read-status',{},60000);
  for (const client of ['windows','android']) {
    const started=performance.now();let initialized=false;
    while(performance.now()-started<30000){const state=await rpc(client,'read-status');if(typeof state.sync?.epoch==='string'&&state.sync.epoch){initialized=true;break;}await delay(100);}
    assert(initialized,`${client} did not complete initial automatic pairing sync`);
  }
  for(let index=0;index<20;index++){
    const source=index%2===0?'windows':'android',target=source==='windows'?'android':'windows',entityId='agent-cross-record-'+index,payload=payloadFor(index);
    const text=`agent-case-${index} 请把下面内容整理成待确认草案：`+JSON.stringify(payload);
    const started=performance.now(),sent=await rpc(source,'write-chat-message',{text,title:`Agent第${index+1}组跨端验收`,provider_id:'fixture'}),receipt=sent.chat_sent;assert(receipt?.run_id&&receipt?.conversation_id);
    const received=await awaitAgent(target,receipt.conversation_id,state=>state.agent?.proposals?.some(p=>p.run_id===receipt.run_id&&p.status==='pending'&&hasCard(state,p.id))&&state.chat?.runs?.some(r=>r.id===receipt.run_id&&r.status==='completed'));
    const receivedAt=performance.now();const proposal=received.agent.proposals.find(p=>p.run_id===receipt.run_id);assert.equal(store.record(entityId),null,'Business changed before confirmation');assert.equal(proposal.kind,'records');assert.deepEqual(proposal.plan.mutations[0].payload,payload);assert.equal(proposal.plan.before[0],null);
    const review=await rpc(target,'review-agent-proposal',{proposal_id:proposal.id});assert.equal(review.agent_review?.mounted,true);assert.equal(review.agent_review.full_preview,true);assert.equal(review.agent_review.confirm_enabled,true);assert.deepEqual(review.agent_review.proposal,proposal);
    const reviewedAt=performance.now();const rendered=assertRenderedPlan(review.agent_review.text,payload,target);
    assert.throws(()=>assertRenderedPlan((target==='windows'?'执行后完整内容':'确认后完整内容')+payload.title,payload,target),'Title-only preview must fail acceptance');
    await writeFile(join(runPath,`rendered-preview-${index+1}.txt`),rendered);
    const confirmation=await rpc(target,'confirm-agent-proposal',{proposal_id:proposal.id});const confirmedAt=performance.now();
    const committed=await awaitAgent(source,receipt.conversation_id,state=>state.agent?.proposals?.some(p=>p.id===proposal.id&&p.status==='confirmed'&&p.result?.status==='completed'&&hasCard(state,p.id))&&state.business_records?.some(r=>r.id===entityId&&!r.deleted));
    const current=store.record(entityId);assert(current&&!current.deleted);assert.deepEqual(committed.business_records.find(r=>r.id===entityId),current);assert.deepEqual(Object.fromEntries(Object.entries(current).filter(([k])=>!['id','version','deleted','updated_at'].includes(k))),payload);
    const result=committed.agent.proposals.find(p=>p.id===proposal.id).result;assert(result.record_ids.includes(entityId));assert(result.undo_until>Date.now());
    rounds.push({stages_ms:{send_bridge:sent.bridge_elapsed_ms,through_target_proposal:receivedAt-started,review:reviewedAt-receivedAt,confirm_bridge:confirmedAt-reviewedAt,result_sync:performance.now()-confirmedAt},round:index+1,source,target,entity_type:payload.type??'event',elapsed_ms:Math.round((performance.now()-started)*100)/100,conversation_id:receipt.conversation_id,run_id:receipt.run_id,proposal_id:proposal.id,command_id:result.command_id,proposal_sha256:createHash('sha256').update(JSON.stringify(proposal)).digest('hex'),full_preview:true,rendered_body_and_fields_checked:true,rendered_preview_sha256:createHash('sha256').update(rendered).digest('hex'),confirmed_business_matches:true,source_timings:sent.timings??{input_at:sent.input_at,local_saved_at:sent.local_saved_at}});
    console.log(JSON.stringify({round:index+1,source,target,elapsed_ms:rounds.at(-1).elapsed_ms}));
  }
  checks.twenty_full_preview_confirm_exchanges=rounds.length===20;
  checks.no_business_write_before_confirmation=true;checks.five_business_types_four_each=true;checks.true_receipts_and_business_cache_agree=true;assert.equal(providerCalls,40);
  // Undo through the other native application; no historical receipt may resurrect it.
  const first=rounds[0];await rpc('windows','review-agent-proposal',{proposal_id:first.proposal_id});await rpc('windows','undo-agent-proposal',{proposal_id:first.proposal_id});
  await awaitAgent('android',first.conversation_id,s=>s.agent?.proposals?.some(p=>p.id===first.proposal_id&&p.status==='undone'&&hasCard(s,p.id))&&s.business_records?.some(r=>r.id==='agent-cross-record-0'&&r.deleted));assert.equal(store.record('agent-cross-record-0').deleted,true);checks.other_client_undo_and_tombstone=true;
  const cancel=await rpc('android','write-chat-message',{text:'agent-case-20 只生成取消测试草案',title:'取消草案',provider_id:'fixture'}),cancelId=cancel.chat_sent.conversation_id;
  const pending=await awaitAgent('windows',cancelId,s=>s.agent?.proposals?.some(p=>p.run_id===cancel.chat_sent.run_id&&p.status==='pending'&&hasCard(s,p.id)));
  const cancelProposal=pending.agent.proposals.find(p=>p.run_id===cancel.chat_sent.run_id);await rpc('windows','review-agent-proposal',{proposal_id:cancelProposal.id});await rpc('windows','cancel-agent-proposal',{proposal_id:cancelProposal.id});await awaitAgent('android',cancelId,s=>s.agent?.proposals?.some(p=>p.id===cancelProposal.id&&p.status==='cancelled'&&hasCard(s,p.id)));assert.equal(store.record('agent-cross-record-20'),null);checks.other_client_cancel_writes_no_record=true;
  assert.equal(providerCalls,42);checks.no_automatic_model_resubmission=true;
  assert.deepEqual(await treeHashes(join(root,'apps/windows/dist/WhaleWorkbench-win32-x64/resources/app')),clientFingerprints.windows_source_sha256,'Packaged source changed during verification');
  assert.deepEqual(await backendHashes(),clientFingerprints.backend_source_sha256,'Backend source changed during native verification');
  const screenshot=spawnSync(adb,['-s',serial,'exec-out','screencap','-p'],{windowsHide:true,timeout:15000,maxBuffer:16*1024*1024});assert.equal(screenshot.status,0);assert.equal(screenshot.stdout.subarray(0,8).toString('hex'),'89504e470d0a1a0a');
  await writeFile(join(outputPath,'android-agent-cross-'+runId+'.png'),screenshot.stdout);
  await rpc('windows','capture');
}catch(error){failure=error;}
finally{
  for(const client of ['windows','android'])try{await rpc(client,'quit',{},3000);}catch{}
  for(const child of children)if(child.exitCode===null){await Promise.race([once(child,'exit'),delay(2000)]);if(child.exitCode===null)child.kill();}
  for(const target of reversed)try{adbRun(['reverse','--remove',`tcp:${target}`]);}catch{}
  server.chatRuntime.close();await new Promise(done=>{server.close(done);server.closeAllConnections();});await new Promise(done=>{control.close(done);control.closeAllConnections();});store.close();
  const redact=s=>s.replaceAll(owner.token,'[test token]').replaceAll(mobile.token,'[test token]').replaceAll(controlKey,'[test key]');await writeFile(join(runPath,'windows.log'),redact(windowsLog));await writeFile(join(runPath,'android.log'),redact(androidLog));
}
const report={version,run_id:runId,verified_at:new Date().toISOString(),passed:!failure,error:failure?.message??null,rounds,client_fingerprints:clientFingerprints,provider_calls:providerCalls,p95_ms:rounds.length===20?[...rounds].map(r=>r.elapsed_ms).sort((a,b)=>a-b)[18]:null,
  checks,server_requests:serverEvents,
  scope:'Packaged Electron and Android emulator; twenty Agent proposals, ten each direction and four per business type (schedule/note/life/achievement/cash). Actual mounted full review, owner confirm button, durable receipt and independently synchronized full business record. Other-client undo/cancel. Synthetic provider only; no claim of real-model understanding.',
  timing:'Host monotonic send dispatch through other-client full preview/confirmation and originating-client synchronized result/business record, including explicit synthetic generation and bridge/navigation costs. Diagnostic only; no censored rounds.', physical_s23_tested:false,real_model_tested:false,private_evidence:runPath};
await writeFile(join(outputPath,`agent-cross-${runId}.json`),JSON.stringify(report,null,2)+'\n');if(!failure)await writeFile(join(outputPath,'agent-cross.json'),JSON.stringify(report,null,2)+'\n');
console.log(JSON.stringify({passed:report.passed,rounds:rounds.length,p95_ms:report.p95_ms,evidence:outputPath,error:report.error}));if(failure)process.exitCode=1;
