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
import {syntheticWav,inspectCapturedWav} from './voice-test-audio.mjs';


const root=resolve(dirname(fileURLToPath(import.meta.url)),'..'), version=JSON.parse(await readFile(join(root,'foundation/package.json'),'utf8')).version;
const serial=process.argv[2]??'emulator-5556';
assert.match(serial,/^emulator-\d+$/,'Only an explicitly selected test emulator is supported');
const adb=join(process.env.LOCALAPPDATA,'Android','Sdk','platform-tools','adb.exe');
const runId=randomUUID(), privateRoot=join(root,'foundation/evidence/private');await mkdir(privateRoot,{recursive:true});
const runPath=await mkdtemp(join(privateRoot,'voice-cross-')), bridgeDir=join(runPath,'windows-bridge');await mkdir(bridgeDir);
const outputPath=join(root,'foundation/evidence',version);await mkdir(outputPath,{recursive:true});
const store=new Store(join(runPath,'jingjing.sqlite')), owner=store.issueDevice('cross-owner'), mobile=store.issueDevice('cross-mobile');
const serverEvents=[];
const actor=store.authenticate(owner.token);
function rawText(index){return `voice-case-${index} 明天下午三点去图书馆，金额0.29元。鲸鲸 🐳 <script>literal</script>。`+'完整转写不可截断。'.repeat(35);}
function editedText(index){return `voice-case-${index} 修改为十二月十日下午四点，金额29.50元。`+rawText(index);}
function combinedText(index){return '原有聊天草稿 '+index+'\n'+editedText(index);}
function payloadFor(index){return {title:`语音确认日程第${index+1}项`,event:{start_at:Date.parse('2026-12-10T16:00:00+08:00'),end_at:Date.parse('2026-12-10T17:00:00+08:00'),timezone:'Asia/Shanghai',all_day:false,description:combinedText(index),location:'合成测试图书馆',source_url:'',completed:false,reminder_minutes:[60],checkpoints:[],recurrence:null,exceptions:[]}};}
let currentRound=-1;const audioCalls=[];
const voiceProviders={catalog:()=>({providers:[{id:'asr-fixture',name:'明确合成 ASR',kind:'openai_transcription',model:'synthetic-only',configured:true}],configuration_error:null}),async transcribe({provider_id,audio,task_id}){assert.equal(provider_id,'asr-fixture');assert(currentRound>=0);const inspected=inspectCapturedWav(audio);audioCalls.push({round:currentRound+1,task_id,...inspected});return {text:rawText(currentRound),usage:null};}};
let providerCalls=0;const checks={};
const chatProviders={catalog:()=>[{id:'fixture',name:'明确标注的合成Agent',configured:true,capabilities:{text:true,attachments:false,tools:true}}],probe:async()=>({ok:true,status:'connected'}),async *stream({messages,signal,round}){
 providerCalls++;const text=messages.find(m=>m.role==='user').text,index=Number(/voice-case-(\d+)/.exec(text)?.[1]);assert(Number.isInteger(index));assert.equal(text,combinedText(index),'Agent must receive the exact edited, explicitly sent draft');
 if(round===1){yield {type:'delta',text:'正在整理可核对草案。'};yield {type:'tool_call',id:'call-'+index,name:'propose_records',arguments:{summary:'请核对第'+(index+1)+'项完整改动',mutations:[{entity_id:'voice-cross-record-'+index,base_version:0,action:'create',payload:payloadFor(index)}],source_ids:[],issues:[]}};yield {type:'done'};return;}
 const observation=JSON.parse(messages.at(-1).text);assert.equal(observation.requires_user_confirmation,true);yield {type:'delta',text:'草案已生成，等待你确认；尚未写入业务记录。'};await delay(100,undefined,{signal});yield {type:'done',usage:{input_tokens:10,output_tokens:20,total_tokens:30}};
}};
const server=createServer(store,{voiceProviders,chatProviders,chatOptions:{memoryOptions:{automatic:false}},attachments:new Attachments(store,{directory:join(runPath,'attachments')}),logger:()=>{}});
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
const children=[],reversed=[],rounds=[],clientFingerprints={};let windowsLog='',androidLog='',failure,androidStarted=false;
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
    if(response?.request_id===request.id){androidResults.delete(request.id);if(response.ok!==true){await writeFile(join(runPath,'bridge-failure-'+request.id+'.json'),JSON.stringify(response,null,2)+'\n');const error=new Error(`${client}: ${response.error??'bridge failed'}`);error.bridge_response_error=response.error;error.bridge_request_id=request.id;throw error;}response.bridge_elapsed_ms=Math.round((performance.now()-dispatchAt)*100)/100;return response;}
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
  clientFingerprints.audio_fixture_sha256=await fileHash(join(root,'scripts/voice-test-audio.mjs'));
  clientFingerprints.backend_source_sha256=await backendHashes();
  for(const target of [port,controlPort]){adbRun(['reverse',`tcp:${target}`,`tcp:${target}`]);reversed.push(target);}
  const credentialsPath=join(runPath,'windows.credentials.local.json');await writeFile(credentialsPath,JSON.stringify(owner));
  const fakeAudioPath=join(runPath,'synthetic-microphone.wav');await writeFile(fakeAudioPath,syntheticWav({sampleRate:48000,milliseconds:2000}));
  const configPath=join(runPath,'cross-config.json');await writeFile(configPath,JSON.stringify({phase:'cross',fakeAudioPath,bridgeDir,baseUrl:`http://127.0.0.1:${port}`,credentialsPath,outputPath:runPath}));
  const environment={...process.env,JINGJING_SMOKE_CONFIG:configPath};delete environment.ELECTRON_RUN_AS_NODE;
  const desktop=spawn(join(root,'apps/windows/dist/WhaleWorkbench-win32-x64/WhaleWorkbench.exe'),[],{env:environment,windowsHide:true,stdio:['ignore','pipe','pipe']});children.push(desktop);
  desktop.stdout.on('data',b=>windowsLog+=b);desktop.stderr.on('data',b=>windowsLog+=b);
  const android=spawn(adb,['-s',serial,'shell','am','instrument','-w','-e','suite','chat_bridge','-e','baseUrl',`http://127.0.0.1:${port}`,'-e','token',mobile.token,'-e','controlUrl',`http://127.0.0.1:${controlPort}`,'-e','controlKey',controlKey,'cn.jingjing.workstation.dev.test/cn.jingjing.workstation.FoundationInstrumentation'],{windowsHide:true,stdio:['ignore','pipe','pipe']});children.push(android);
  android.stdout.on('data',b=>androidLog+=b);android.stderr.on('data',b=>androidLog+=b);
  androidStarted=true;for(const child of children)child.on('error',error=>{failure??=error;});
  await rpc('windows','read-status',{},60000);await rpc('android','read-status',{},60000);
  for (const client of ['windows','android']) {
    const started=performance.now();let initialized=false;
    while(performance.now()-started<30000){const state=await rpc(client,'read-status');if(typeof state.sync?.epoch==='string'&&state.sync.epoch){initialized=true;break;}await delay(100);}
    assert(initialized,`${client} did not complete initial automatic pairing sync`);
  }
  async function awaitVoice(client,predicate){const start=performance.now();let state;while(performance.now()-start<30000){state=await rpc(client,'read-voice-status');if(predicate(state.voice))return state.voice;await delay(100);}throw Error(client+' voice did not converge: '+JSON.stringify(state?.voice));}
  const writeCounts=()=>Object.fromEntries(['records','commands','chat_messages','chat_runs','chat_requests','memory_jobs'].map(t=>[t,store.db.prepare('SELECT COUNT(*) n FROM '+t).get().n]));
  async function sendOriginalDraft(source,conversation,expectedDraft){
    const expectedText=expectedDraft.text;
    const beforeSend=writeCounts();
    try{return {sent:await rpc(source,'send-chat-draft',{conversation_id:conversation}),pre_send_ui_wait:null};}
    catch(error){
      // This exact bridge assertion executes BEFORE testSend. Never retry an
      // unknown error, chat request, model run or business mutation.
      if(source!=='android'||error.bridge_response_error!=='AssertionError: return from voice did not show exact saved draft')throw error;
      assert.deepEqual(writeCounts(),beforeSend,'A send happened before the UI readiness failure');
      const start=performance.now();let ready=null,lastObserved=null;
      while(performance.now()-start<15000){const observed=await rpc(source,'read-voice-status');assert.deepEqual(writeCounts(),beforeSend,'Read-only return wait changed server writes');const visible=observed.chat_visible,draft=observed.voice?.draft;
        lastObserved=observed;if(visible?.mounted&&visible.conversation_id===conversation&&observed.conversation_id===conversation&&observed.voice.local?.conversation_id===conversation&&visible.input===expectedText&&draft?.text===expectedText){ready=observed;break;}await delay(50);
      }
      if(!ready)await writeFile(join(runPath,'pre-send-timeout-'+error.bridge_request_id+'.json'),JSON.stringify(lastObserved,null,2)+'\n');
      assert(ready,'Original chat did not naturally display the saved transcript after return');
      assert.deepEqual(ready.voice.draft,expectedDraft,'Original message IDs, model or attachments changed while waiting for return');
      const proof={failed_bridge_request_id:error.bridge_request_id,reason:error.bridge_response_error,elapsed_ms:Math.round((performance.now()-start)*100)/100,conversation_id:conversation,observed_conversation_id:ready.conversation_id,voice_conversation_id:ready.voice.local.conversation_id,draft:ready.voice.draft,chat_visible:ready.chat_visible,server_counts_before:beforeSend,server_counts_after:writeCounts(),send_clicked_before_wait:false};
      await writeFile(join(runPath,'pre-send-ready-'+error.bridge_request_id+'.json'),JSON.stringify(proof,null,2)+'\n');
      return {sent:await rpc(source,'send-chat-draft',{conversation_id:conversation}),pre_send_ui_wait:{...proof,draft:undefined,chat_visible:undefined,proof_sha256:await fileHash(join(runPath,'pre-send-ready-'+error.bridge_request_id+'.json'))}};
    }
  }
  for(let index=0;index<20;index++){
    currentRound=index;const source=index%2===0?'windows':'android',target=source==='windows'?'android':'windows',entityId='voice-cross-record-'+index,payload=payloadFor(index);
    const started=performance.now(),before=writeCounts();
    const opened=await rpc(source,'voice-open',{initial_text:'原有聊天草稿 '+index,provider_id:'fixture',asr_provider_id:'asr-fixture'});
    const conversation=opened.conversation_id??opened.voice?.draft?.conversation_id;assert(conversation);
    const originalDraft=structuredClone(opened.voice.draft);assert.equal(originalDraft.text,'原有聊天草稿 '+index);
    await rpc(source,'voice-start');await awaitVoice(source,v=>v?.visible?.recording===true);await delay(1100);await rpc(source,'voice-stop');
    const transcribed=await awaitVoice(source,v=>v?.task?.status==='completed'&&v.visible?.mounted&&v.visible?.apply_enabled&&v.visible?.input===rawText(index));
    const transcriptAt=performance.now();assert.equal(transcribed.synthetic_audio,true);assert.equal(transcribed.task.text,rawText(index));assert.equal(transcribed.task.audio_state,'deleted');assert.equal(transcribed.task.usage,null);assert.equal(audioCalls.length,index+1);assert.equal(audioCalls.at(-1).task_id,transcribed.task.id);assert.deepEqual(writeCounts(),before);
    for(const [remote,local]of [['sha256','sha256'],['bytes','bytes'],['sample_count','samples'],['duration_ms','duration_ms']])assert.equal(transcribed.task.audio[remote],audioCalls.at(-1)[local]);
    await rpc(source,'voice-edit',{text:editedText(index)});
    const edited=await awaitVoice(source,v=>v?.visible?.input===editedText(index)&&v.visible?.apply_enabled);assert.equal(edited.task.text,rawText(index));
    await rpc(source,'voice-apply');
    const applied=await awaitVoice(source,v=>v?.draft?.text===combinedText(index));assert.equal(applied.draft.provider_id,'fixture');assert.deepEqual(writeCounts(),before,'Applying transcript must not send chat or modify business');
    for(const field of ['conversation_id','title','provider_id','attachments','message_id','run_id','request_id'])assert.deepEqual(applied.draft[field],originalDraft[field],`Original draft ${field} changed during apply`);
    const appliedAt=performance.now(),dispatch=await sendOriginalDraft(source,conversation,applied.draft),sent=dispatch.sent,receipt=sent.chat_sent;assert(receipt?.run_id&&receipt?.conversation_id);assert.equal(receipt.conversation_id,conversation);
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
    rounds.push({pre_send_ui_wait:dispatch.pre_send_ui_wait,audio:audioCalls.at(-1),task_id:transcribed.task.id,raw_transcript_sha256:createHash('sha256').update(rawText(index)).digest('hex'),edited_draft_sha256:createHash('sha256').update(combinedText(index)).digest('hex'),stages_ms:{record_to_transcript:transcriptAt-started,edit_apply:appliedAt-transcriptAt,send_bridge:sent.bridge_elapsed_ms,through_target_proposal:receivedAt-started,review:reviewedAt-receivedAt,confirm_bridge:confirmedAt-reviewedAt,result_sync:performance.now()-confirmedAt},round:index+1,source,target,entity_type:payload.type??'event',elapsed_ms:Math.round((performance.now()-started)*100)/100,conversation_id:receipt.conversation_id,run_id:receipt.run_id,proposal_id:proposal.id,command_id:result.command_id,proposal_sha256:createHash('sha256').update(JSON.stringify(proposal)).digest('hex'),full_preview:true,rendered_body_and_fields_checked:true,rendered_preview_sha256:createHash('sha256').update(rendered).digest('hex'),confirmed_business_matches:true,source_timings:sent.timings??{input_at:sent.input_at,local_saved_at:sent.local_saved_at}});
    console.log(JSON.stringify({round:index+1,source,target,elapsed_ms:rounds.at(-1).elapsed_ms}));
  }
  checks.twenty_record_edit_send_confirm_exchanges=rounds.length===20;
  checks.no_chat_or_business_write_before_explicit_send=true;checks.no_business_write_before_confirmation=true;checks.actual_pcm_audio_validated=true;checks.full_raw_text_and_edited_draft_checked=true;checks.true_receipts_and_business_cache_agree=true;checks.no_automatic_model_resubmission=true;assert.equal(providerCalls,40);assert.equal(audioCalls.length,20);
  assert.deepEqual(await treeHashes(join(root,'apps/windows/dist/WhaleWorkbench-win32-x64/resources/app')),clientFingerprints.windows_source_sha256,'Packaged source changed during verification');
  assert.deepEqual(await backendHashes(),clientFingerprints.backend_source_sha256,'Backend source changed during native verification');
  assert.equal(await fileHash(join(root,'scripts/voice-test-audio.mjs')),clientFingerprints.audio_fixture_sha256,'Audio inspection helper changed during verification');
  const screenshot=spawnSync(adb,['-s',serial,'exec-out','screencap','-p'],{windowsHide:true,timeout:15000,maxBuffer:16*1024*1024});assert.equal(screenshot.status,0);assert.equal(screenshot.stdout.subarray(0,8).toString('hex'),'89504e470d0a1a0a');
  await writeFile(join(outputPath,'android-voice-cross-'+runId+'.png'),screenshot.stdout);
  await rpc('windows','capture');
}catch(error){failure=error;}
finally{
  const clean=async work=>{try{await work();}catch(error){failure??=error;}};
  for(const client of ['windows','android'])try{await rpc(client,'quit',{},3000);}catch(error){if(client==='android'&&androidStarted)await clean(()=>adbRun(['shell','am','force-stop','cn.jingjing.workstation.dev']));}
  for(const child of children)await clean(async()=>{if(child.exitCode===null){await Promise.race([once(child,'exit'),delay(2000)]);if(child.exitCode===null)child.kill();}});
  for(const target of reversed)await clean(()=>adbRun(['reverse','--remove',`tcp:${target}`]));
  await clean(()=>server.voiceRuntime.close());await clean(()=>server.chatRuntime.close());await clean(()=>new Promise(done=>{server.close(done);server.closeAllConnections();}));await clean(()=>new Promise(done=>{control.close(done);control.closeAllConnections();}));await clean(()=>store.close());
  const redact=s=>s.replaceAll(owner.token,'[test token]').replaceAll(mobile.token,'[test token]').replaceAll(controlKey,'[test key]');await clean(()=>writeFile(join(runPath,'windows.log'),redact(windowsLog)));await clean(()=>writeFile(join(runPath,'android.log'),redact(androidLog)));
}
const report={version,run_id:runId,verified_at:new Date().toISOString(),passed:!failure,error:failure?.message??null,rounds,client_fingerprints:clientFingerprints,provider_calls:providerCalls,asr_calls:audioCalls.length,audio_calls:audioCalls,p95_ms:rounds.length===20?[...rounds].map(r=>r.elapsed_ms).sort((a,b)=>a-b)[18]:null,
  checks,server_requests:serverEvents,
  scope:'Twenty actual native recording/edit/apply/original-chat-send/other-client-review-and-confirm exchanges, ten per source. Synthetic microphone PCM and explicit synthetic ASR/Agent only; no real recognition-quality claim.',
  timing:'Host monotonic recording dispatch through other-client confirmation and source synchronized business cache; includes recording time, edits and navigation.', physical_s23_tested:false,real_model_tested:false,real_asr_tested:false,private_evidence:runPath};
await writeFile(join(outputPath,`voice-cross-${runId}.json`),JSON.stringify(report,null,2)+'\n');if(!failure)await writeFile(join(outputPath,'voice-cross.json'),JSON.stringify(report,null,2)+'\n');
console.log(JSON.stringify({passed:report.passed,rounds:rounds.length,p95_ms:report.p95_ms,evidence:outputPath,error:report.error}));if(failure)process.exitCode=1;
