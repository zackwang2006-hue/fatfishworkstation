/** Actual Electron + Android memory through one isolated backend and explicit synthetic provider. */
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
const runPath=await mkdtemp(join(privateRoot,'memory-cross-')), bridgeDir=join(runPath,'windows-bridge');await mkdir(bridgeDir);
const outputPath=join(root,'foundation/evidence',version);await mkdir(outputPath,{recursive:true});
const store=new Store(join(runPath,'jingjing.sqlite')), owner=store.issueDevice('cross-owner'), mobile=store.issueDevice('cross-mobile');
const serverEvents=[];
const actor=store.authenticate(owner.token);
const textFor=i=>`memory-case-${i} 🐳 我在独立测试中偏好第${i+1}种安排：`+'先核对事实，再确认执行。'.repeat(9);
const valueFor=i=>'偏好 '+textFor(i).split(' 🐳 ')[1];
const correctionFor=i=>'已更正第'+(i+1)+'项：'+'由我确认后采用新的安排。'.repeat(9);
let providerCalls=0;const checks={};
const chatProviders={catalog:()=>[{id:'fixture',name:'明确合成的记忆提取提供方',configured:true,capabilities:{text:true,attachments:false,tools:false}}],probe:async()=>({ok:true,status:'connected'}),async *stream({messages,purpose}){
 providerCalls++;const text=messages.at(-1).text,index=Number(/^memory-case-(\d+)/.exec(text)?.[1]);assert(Number.isInteger(index));
 if(purpose==='memory_extract'){yield {type:'delta',text:JSON.stringify({facts:[{fact_key:'cross.preference.'+index,kind:'preference',value:valueFor(index),start:Array.from(text.split(' 🐳 ')[0]+' 🐳 ').length,end:Array.from(text).length}]})};yield {type:'done',usage:{input_tokens:10,output_tokens:20,total_tokens:30}};return;}
 yield {type:'delta',text:'测试资料已收到。'};yield {type:'done'};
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
async function awaitMemory(client,predicate,timeout=30000){const start=performance.now();let state;while(performance.now()-start<timeout){state=await rpc(client,'read-memory-status',{},timeout);if(predicate(state))return state;await delay(100);}throw Error(client+' memory did not converge: '+JSON.stringify({visible:state?.visible?.mounted,ids:state?.memory?.memory?.map(m=>({id:m.id,status:m.status,version:m.version}))}));}
const item=(state,id)=>state.memory?.memory?.find(m=>m.id===id);
const hasCard=(state,id)=>state.visible?.mounted===true&&state.visible.items?.some(x=>x.mounted===true&&x.kind==='memory'&&x.entity?.id===id&&isDeepStrictEqual(x.entity,item(state,id)));
const normalized=text=>String(text).replace(/\s+/gu,'');
function fullText(text,value){assert(normalized(text).includes(normalized(value)),'Mounted full value/source is absent');}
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
    const source=index%2===0?'windows':'android',target=source==='windows'?'android':'windows',text=textFor(index),action=index%4<2?'correct':'delete';
    const started=performance.now(),sent=await rpc(source,'write-chat-message',{text,title:`记忆第${index+1}组跨端验收`,provider_id:'fixture'});assert(sent.chat_sent?.message_id);
    const received=await awaitMemory(target,s=>s.memory?.memory?.some(m=>m.fact_key==='cross.preference.'+index&&hasCard(s,m.id)));
    const receivedAt=performance.now();const m=received.memory.memory.find(m=>m.fact_key==='cross.preference.'+index);assert.deepEqual(m,store.memory.raw(m.id));assert.equal(m.value,valueFor(index));
    const opened=await rpc(target,'open-memory',{memory_id:m.id});assert.equal(opened.visible?.detail?.entity?.id,m.id);fullText(opened.visible.detail.text,m.value);fullText(opened.visible.detail.text,text);assert.throws(()=>fullText(m.value.slice(0,10),m.value));
    const review=await rpc(target,action==='correct'?'edit-memory':'delete-memory',{memory_id:m.id,value:action==='correct'?correctionFor(index):undefined});assert.equal(review.visible.review.mounted,true);fullText(review.visible.review.text,m.value);if(action==='correct')fullText(review.visible.review.text,correctionFor(index));fullText(review.visible.review.text,'之前的聊天仍可查看');assert.deepEqual(store.memory.raw(m.id),m,'Memory changed before owner confirmation');
    await writeFile(join(runPath,`rendered-memory-${index+1}.txt`),opened.visible.detail.text+'\n'+review.visible.review.text);
    const reviewedAt=performance.now();const confirmed=await rpc(target,'confirm-memory-change');const confirmedAt=performance.now();assert(confirmed.memory_request_id);
    const current=await awaitMemory(source,s=>{const x=item(s,m.id);return x?.owner_locked&&x.version===m.version+1&&x.status===(action==='correct'?'active':'deleted')&&hasCard(s,m.id);});
    assert.deepEqual(item(current,m.id),store.memory.raw(m.id));assert.equal(item(current,m.id).value,action==='correct'?correctionFor(index):m.value);assert(current.memory.suppression.some(x=>x.memory_id===m.id));
    rounds.push({stages_ms:{send_bridge:sent.bridge_elapsed_ms,through_target_memory:receivedAt-started,review:reviewedAt-receivedAt,confirm_bridge:confirmedAt-reviewedAt,result_sync:performance.now()-confirmedAt},round:index+1,source,target,action,elapsed_ms:Math.round((performance.now()-started)*100)/100,memory_id:m.id,request_id:confirmed.memory_request_id,source_sha256:m.sources[0].message_sha256,full_source_and_value_rendered:true,full_review_rendered:true,rendered_sha256:createHash('sha256').update(opened.visible.detail.text+'\n'+review.visible.review.text).digest('hex'),result_matches_server:true});
    console.log(JSON.stringify({round:index+1,source,target,action,elapsed_ms:rounds.at(-1).elapsed_ms}));
  }
  checks.twenty_bidirectional_corrections_and_deletions=rounds.length===20;checks.complete_user_source_and_values_rendered=true;checks.owner_confirmation_precedes_memory_change=true;checks.full_synced_entity_and_suppression_match_server=true;
  assert.equal(providerCalls,40);checks.no_automatic_model_resubmission=true;
  const m=store.memory.all('memory').find(m=>m.status==='active'),old=structuredClone(m);await rpc('windows','open-memory',{memory_id:m.id});await rpc('windows','delete-memory',{memory_id:m.id});await rpc('windows','cancel-memory-change');assert.deepEqual(store.memory.raw(m.id),old);checks.cancel_review_leaves_memory_unchanged=true;
  for(const [client,other,paused] of [['windows','android',true],['android','windows',false]]){await rpc(client,'set-memory-paused',{paused});await rpc(client,'confirm-memory-change');await awaitMemory(other,s=>s.memory.settings.some(x=>x.paused===paused));assert.equal(store.memory.settings().paused,paused);}
  checks.pause_resume_cross_client=true;
  for(const [client,other,enabled] of [['android','windows',true],['windows','android',false]]){await rpc(client,'toggle-memory-skill',{skill_id:'capture-note',enabled});await rpc(client,'confirm-memory-change');await awaitMemory(other,s=>s.memory.skill.some(x=>x.id==='capture-note'&&x.enabled===enabled));assert.equal(store.memory.raw('capture-note').enabled,enabled);}
  checks.skill_enable_disable_cross_client=true;
  assert.deepEqual(await treeHashes(join(root,'apps/windows/dist/WhaleWorkbench-win32-x64/resources/app')),clientFingerprints.windows_source_sha256,'Packaged source changed during verification');
  assert.deepEqual(await backendHashes(),clientFingerprints.backend_source_sha256,'Backend source changed during native verification');
  const screenshot=spawnSync(adb,['-s',serial,'exec-out','screencap','-p'],{windowsHide:true,timeout:15000,maxBuffer:16*1024*1024});assert.equal(screenshot.status,0);assert.equal(screenshot.stdout.subarray(0,8).toString('hex'),'89504e470d0a1a0a');
  await writeFile(join(outputPath,'android-memory-cross-'+runId+'.png'),screenshot.stdout);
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
  scope:'Packaged Electron and Android emulator. Twenty automatic memory extractions then actual mounted full user-source and value review plus owner correction/deletion, ten each direction, five each action in each direction. Other-client full memory/suppression convergence, cancel, pause/resume and Skills enable/disable. Synthetic model only; no actual understanding or S23 claim.',
  timing:'Host monotonic chat dispatch through automatic extraction, other-client memory review/confirmation and originating-client synchronized memory result, including explicit synthetic generation and bridge/navigation costs. Diagnostic only; no censored rounds.', physical_s23_tested:false,real_model_tested:false,private_evidence:runPath};
await writeFile(join(outputPath,`memory-cross-${runId}.json`),JSON.stringify(report,null,2)+'\n');if(!failure)await writeFile(join(outputPath,'memory-cross.json'),JSON.stringify(report,null,2)+'\n');
console.log(JSON.stringify({passed:report.passed,rounds:rounds.length,p95_ms:report.p95_ms,evidence:outputPath,error:report.error}));if(failure)process.exitCode=1;
