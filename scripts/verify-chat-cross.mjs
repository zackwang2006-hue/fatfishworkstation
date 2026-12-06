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

const root=resolve(dirname(fileURLToPath(import.meta.url)),'..'), version='0.6.0-alpha.1';
const serial=process.argv[2]??'emulator-5556';
assert.match(serial,/^emulator-\d+$/,'Only an explicitly selected test emulator is supported');
const adb=join(process.env.LOCALAPPDATA,'Android','Sdk','platform-tools','adb.exe');
const runId=randomUUID(), privateRoot=join(root,'foundation/evidence/private');await mkdir(privateRoot,{recursive:true});
const runPath=await mkdtemp(join(privateRoot,'chat-cross-')), bridgeDir=join(runPath,'windows-bridge');await mkdir(bridgeDir);
const outputPath=join(root,'foundation/evidence',version);await mkdir(outputPath,{recursive:true});
const store=new Store(join(runPath,'jingjing.sqlite')), owner=store.issueDevice('cross-owner'), mobile=store.issueDevice('cross-mobile');
const serverEvents=[];
let providerCalls=0;const callTexts=[];
const chatProviders={catalog:()=>[{id:'fixture',name:'明确标注的合成模型',configured:true,capabilities:{text:true,attachments:false,tools:false}}],probe:async()=>({ok:true,status:'connected'}),async *stream({messages,signal}){
  providerCalls++;const text=messages.at(-1).text;callTexts.push(text);
  if(text==='partial-cancel-test'&&callTexts.filter(t=>t===text).length===1){yield {type:'delta',text:'这是被停止前已落盘的部分回复。'};await delay(30000,undefined,{signal});}
  const reply='鲸鲸收到：'+text;const chars=Array.from(reply),size=Math.ceil(chars.length/4);for(let i=0;i<chars.length;i+=size){yield {type:'delta',text:chars.slice(i,i+size).join('')};await delay(100,undefined,{signal});}yield {type:'done',usage:{input_tokens:10,output_tokens:20,total_tokens:30}};
}};
const server=createServer(store,{chatProviders,attachments:new Attachments(store,{directory:join(runPath,'attachments')}),logger:()=>{}});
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
    else if(entry.isFile()&&/\.(mjs|json)$/.test(entry.name))result[name]=await fileHash(join(directory,entry.name));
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
  const request={id:randomUUID(),action,...values};
  if(client==='windows')await atomicJson(join(bridgeDir,'request.json'),request);else{assert.equal(pendingAndroid,null);pendingAndroid=request;}
  const start=performance.now();
  while(performance.now()-start<timeout){
    let response;
    if(client==='windows'){try{response=JSON.parse(await readFile(join(bridgeDir,'response.json'),'utf8'));}catch(error){if(!['ENOENT','SyntaxError'].includes(error.code??error.name))throw error;}}
    else response=androidResults.get(request.id);
    if(response?.request_id===request.id){androidResults.delete(request.id);assert.equal(response.ok,true,`${client}: ${response.error??'bridge failed'}`);return response;}
    await delay(50);
  }
  throw Error(`${client} ${action} timed out`);
}
async function awaitChat(client,conversationId,predicate,timeout=20000){
  const started=performance.now();let state;
  while(performance.now()-started<timeout){state=await rpc(client,'read-chat-status',{conversation_id:conversationId},timeout);if(predicate(state))return state;await delay(100);}
  throw Error(client+' chat did not converge: '+JSON.stringify({runs:state?.chat?.runs,mounted:state?.visible?.mounted,conversation:state?.visible?.conversation_id}));
}
function completeMessage(state,id,text,status='complete'){
  const durable=state.chat?.messages?.find(m=>m.id===id&&m.text===text&&m.status===status);if(!durable||state.visible?.mounted!==true||state.visible.conversation_id!==durable.conversation_id)return false;
  const shown=state.visible.messages;if(!Array.isArray(shown))return false;
  // Windows returns actual DOM text strings; Android returns entities whose
  // text is read from TextViews. Neither observer substitutes SQLite for UI.
  if(shown.every(value=>typeof value==='string'))return isDeepStrictEqual(shown,state.chat.messages.filter(m=>m.conversation_id===durable.conversation_id).sort((a,b)=>a.seq-b.seq).map(m=>m.text));
  return shown.some(m=>m.id===id&&m.text===text&&m.status===status);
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
  const fileBytes=Buffer.from('%PDF-1.4\n% Synthetic chat attachment; not a model input.\n%%EOF\n');
  const fileId=createHash('sha256').update(fileBytes).digest('hex');
  const staged=await rpc('windows','stage-cross-file',{filename:'chat-fixture.pdf',mime:'application/pdf',base64:fileBytes.toString('base64')});assert.equal(staged.attachment_id,fileId);
  await rpc('windows','capture');
  for(let index=0;index<20;index++){
    const source=index%2===0?'windows':'android',target=source==='windows'?'android':'windows';
    const text=`第${index+1}条中文消息 🐳\n`+'跨端完整持久化内容 '.repeat(80)+`\nhttps://example.invalid/activity/${index}`;
    const started=performance.now();const sent=await rpc(source,'write-chat-message',{text,title:`第${index+1}组跨端对话`,provider_id:'fixture',attachments:index===0?[fileId]:[]});
    const receipt=sent.chat_sent;assert(receipt?.run_id&&receipt?.message_id&&receipt?.conversation_id,'Stable send receipt is missing');
    const fullReply='鲸鲸收到：'+text;let received;
    received=await awaitChat(target,receipt.conversation_id,state=>{
      const run=state.chat?.runs?.find(r=>r.id===receipt.run_id);return run?.status==='completed'&&completeMessage(state,receipt.message_id,text)&&completeMessage(state,run.assistant_message_id,fullReply)&&(index!==0||state.cached_attachment_ids?.includes(fileId));
    });
    const elapsed=performance.now()-started,run=store.chat.raw('run',receipt.run_id);
    assert.equal(run.status,'completed');assert.equal(store.chat.raw('message',receipt.message_id).text,text);assert.equal(store.chat.raw('message',run.assistant_message_id).text,fullReply);
    const expectedAttachments=index===0?[fileId]:[];
    assert.deepEqual(store.chat.raw('message',receipt.message_id).attachments,expectedAttachments);
    assert.deepEqual(received.chat.messages.find(m=>m.id===receipt.message_id).attachments,expectedAttachments);
    if(received.visible.messages.every(m=>typeof m==='object'))assert.deepEqual(received.visible.messages.find(m=>m.id===receipt.message_id).attachments,expectedAttachments);
    assert.deepEqual(run.usage,{input_tokens:10,output_tokens:20,total_tokens:30});
    assert.equal(store.db.prepare('SELECT COUNT(*) n FROM chat_runs WHERE id=?').get(run.id).n,1);
    rounds.push({round:index+1,source,target,elapsed_ms:Math.round(elapsed*100)/100,conversation_id:receipt.conversation_id,run_id:run.id,user_utf8_bytes:Buffer.byteLength(text),assistant_utf8_bytes:Buffer.byteLength(fullReply),mounted:true,content_sha256:createHash('sha256').update(fullReply).digest('hex'),target_attachment_cached:index===0?received.cached_attachment_ids.includes(fileId):null,source_timings:sent.timings??{input_at:sent.input_at,local_saved_at:sent.local_saved_at},server_requests:serverEvents.filter(event=>event.host_monotonic_ms>=started).map(event=>({client:event.client,route:event.route,status:event.status,duration_ms:event.duration_ms,completed_after_dispatch_ms:Math.round((event.host_monotonic_ms-started)*100)/100}))});
    console.log(JSON.stringify({round:index+1,source,target,elapsed_ms:rounds.at(-1).elapsed_ms}));
  }
  assert.equal(providerCalls,20,'Unexpected model resubmission');
  const stopped=await rpc('windows','write-chat-message',{text:'partial-cancel-test',title:'停止与重试',provider_id:'fixture'}),receipt=stopped.chat_sent;
  const partialText='这是被停止前已落盘的部分回复。';
  await awaitChat('android',receipt.conversation_id,state=>{const run=state.chat?.runs?.find(r=>r.id===receipt.run_id);return run?.status==='running'&&completeMessage(state,run.assistant_message_id,partialText,'streaming');});
  await rpc('android','cancel-run',{run_id:receipt.run_id});
  await awaitChat('windows',receipt.conversation_id,state=>{const run=state.chat?.runs?.find(r=>r.id===receipt.run_id);return run?.status==='cancelled'&&completeMessage(state,run.assistant_message_id,partialText,'cancelled');});
  await rpc('windows','retry-chat-run',{run_id:receipt.run_id,provider_id:'fixture'});
  const retried=await awaitChat('android',receipt.conversation_id,state=>{const run=state.chat?.runs?.find(r=>r.user_message_id===receipt.message_id&&r.id!==receipt.run_id);return run?.status==='completed'&&completeMessage(state,run.assistant_message_id,'鲸鲸收到：partial-cancel-test');});
  assert.equal(retried.chat.messages.filter(m=>m.conversation_id===receipt.conversation_id&&m.role==='user').length,1);assert.equal(providerCalls,22);
  assert.deepEqual(await treeHashes(join(root,'apps/windows/dist/WhaleWorkbench-win32-x64/resources/app')),clientFingerprints.windows_source_sha256,'Packaged source changed during verification');
  assert.deepEqual(await backendHashes(),clientFingerprints.backend_source_sha256,'Backend source changed during native verification');
  const screenshot=spawnSync(adb,['-s',serial,'exec-out','screencap','-p'],{windowsHide:true,timeout:15000,maxBuffer:16*1024*1024});assert.equal(screenshot.status,0);assert.equal(screenshot.stdout.subarray(0,8).toString('hex'),'89504e470d0a1a0a');
  await writeFile(join(outputPath,'android-chat-cross-'+runId+'.png'),screenshot.stdout);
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
  checks:{twenty_native_chat_exchanges:rounds.length===20,partial_visible_cross_device:!failure,cancel_retains_partial:!failure,explicit_retry_no_duplicate_user:!failure,attachment_reference_and_cache:rounds[0]?.target_attachment_cached===true,provider_not_automatically_retried:!failure&&providerCalls===22},
  scope:'Packaged Electron and Android emulator; twenty complete messages/replies, ten each direction, synthetic provider only. Actual mounted text and SQLite readback, independent automatic chat sync without forced refresh. Attachment reference/cache, streamed partial, other-client cancel and explicit retry. Separate native suites cover process restart/offline recovery.',
  timing:'Host monotonic edit dispatch through destination durable user AND complete assistant AND mounted text, including 400ms synthetic generation, native save/navigation and bridge costs; diagnostic only, not real model response latency. No censored rounds.',physical_s23_tested:false,real_model_tested:false,private_evidence:runPath};
await writeFile(join(outputPath,`native-cross-${runId}.json`),JSON.stringify(report,null,2)+'\n');if(!failure)await writeFile(join(outputPath,'native-cross.json'),JSON.stringify(report,null,2)+'\n');
console.log(JSON.stringify({passed:report.passed,rounds:rounds.length,p95_ms:report.p95_ms,evidence:outputPath,error:report.error}));if(failure)process.exitCode=1;
