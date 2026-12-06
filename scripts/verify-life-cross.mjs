/** Actual Electron + Android app, one isolated backend. No manual sync in measured rounds. */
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
import { validatePayload } from '../foundation/contracts/record.mjs';
import { fixturePng } from './native-cross-fixtures.mjs';
import { rootPayload, branchPayload, lifeCrossPayload } from './life-cross-fixtures.mjs';

const root=resolve(dirname(fileURLToPath(import.meta.url)),'..'), version='0.4.0-alpha.1';
const serial=process.argv[2]??'emulator-5556';
assert.match(serial,/^emulator-\d+$/,'Only an explicitly selected test emulator is supported');
const adb=join(process.env.LOCALAPPDATA,'Android','Sdk','platform-tools','adb.exe');
const runId=randomUUID(), privateRoot=join(root,'foundation/evidence/private');await mkdir(privateRoot,{recursive:true});
const runPath=await mkdtemp(join(privateRoot,'life-cross-')), bridgeDir=join(runPath,'windows-bridge');await mkdir(bridgeDir);
const outputPath=join(root,'foundation/evidence',version);await mkdir(outputPath,{recursive:true});
const store=new Store(join(runPath,'jingjing.sqlite')), owner=store.issueDevice('cross-owner'), mobile=store.issueDevice('cross-mobile');
const server=createServer(store,{attachments:new Attachments(store,{directory:join(runPath,'attachments')}),logger:()=>{}});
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
function record(response,id){return response.records?.find(value=>value.id===id);}
function samePayload(value,payload){return value?.title===payload.title&&value.type===payload.type&&value.content_version===1&&isDeepStrictEqual(value.content,payload.content);}
async function awaitRecord(client,id,payload,timeout=15000){
  const started=performance.now();let response;
  while(performance.now()-started<timeout){response=await rpc(client,'read-life-status',{record_id:id});
    if(samePayload(record(response,id),payload)&&response.visible?.id===id&&response.visible?.mounted===true&&samePayload(response.visible,payload))return response;
    await delay(100);
  }
  assert.fail(`${client}: actual mounted editor and durable record did not converge (${id})`);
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
  clientFingerprints.fixtures_sha256=await fileHash(join(root,'scripts/life-cross-fixtures.mjs'));
  clientFingerprints.image_fixtures_sha256=await fileHash(join(root,'scripts/native-cross-fixtures.mjs'));
  for(const target of [port,controlPort]){adbRun(['reverse',`tcp:${target}`,`tcp:${target}`]);reversed.push(target);}
  const credentialsPath=join(runPath,'windows.credentials.local.json');await writeFile(credentialsPath,JSON.stringify(owner));
  const configPath=join(runPath,'cross-config.json');await writeFile(configPath,JSON.stringify({phase:'cross',bridgeDir,baseUrl:`http://127.0.0.1:${port}`,credentialsPath,outputPath:runPath}));
  const environment={...process.env,JINGJING_SMOKE_CONFIG:configPath};delete environment.ELECTRON_RUN_AS_NODE;
  const desktop=spawn(join(root,'apps/windows/dist/WhaleWorkbench-win32-x64/WhaleWorkbench.exe'),[],{env:environment,windowsHide:true,stdio:['ignore','pipe','pipe']});children.push(desktop);
  desktop.stdout.on('data',b=>windowsLog+=b);desktop.stderr.on('data',b=>windowsLog+=b);
  const android=spawn(adb,['-s',serial,'shell','am','instrument','-w','-e','suite','life_bridge','-e','baseUrl',`http://127.0.0.1:${port}`,'-e','token',mobile.token,'-e','controlUrl',`http://127.0.0.1:${controlPort}`,'-e','controlKey',controlKey,'cn.jingjing.workstation.dev.test/cn.jingjing.workstation.FoundationInstrumentation'],{windowsHide:true,stdio:['ignore','pipe','pipe']});children.push(android);
  android.stdout.on('data',b=>androidLog+=b);android.stderr.on('data',b=>androidLog+=b);
  await rpc('windows','read-status',{},60000);await rpc('android','read-status',{},60000);
  for (const client of ['windows','android']) {
    const started=performance.now();let initialized=false;
    while(performance.now()-started<30000){const state=await rpc(client,'read-status');if(typeof state.sync?.epoch==='string'&&state.sync.epoch){initialized=true;break;}await delay(100);}
    assert(initialized,`${client} did not complete initial automatic pairing sync`);
  }
  // Set up the root and alternate parents through ordinary native editing. No
  // direct server seeding of client-visible records or attachment caches.
  const rootId='root-'+runId,parents=[rootId,'course-'+runId,'research-'+runId];
  for(const [index,id] of parents.entries()){
    const payload=index===0?rootPayload():branchPayload(rootId,index-1);validatePayload(payload);
    const saved=await rpc('windows','write-life-record',{record_id:id,payload});
    assert(samePayload(record(saved,id),payload));
    await awaitRecord('android',id,payload);assert(samePayload(store.record(id),payload));
  }
  const previousVersions=new Map();
  const pictures=[fixturePng(0),fixturePng(1)], pictureIds=pictures.map(bytes=>createHash('sha256').update(bytes).digest('hex'));
  for(let index=0;index<20;index++){
    const source=index%2===0?'windows':'android',target=source==='windows'?'android':'windows';
    // Import through each client's normal private cache. Never seed the server or target cache.
    // The first image originates on Windows round 3; the second on Android round 12.
    const pictureIndex=index<11?0:1;
    if(index===2||index===11){
      const staged=await rpc(source,'stage-cross-file',{base64:pictures[pictureIndex].toString('base64'),filename:`cross-${pictureIndex}.png`,mime:'image/png'});
      assert.equal(staged.attachment_id,pictureIds[pictureIndex],'native importer returned a different content hash');
    }
    const payload=lifeCrossPayload(index,parents,pictureIds[pictureIndex]);validatePayload(payload);
    const id=(payload.type==='life_node'?'node-':'achievement-')+runId;
    const started=performance.now();
    const saved=await rpc(source,'write-life-record',{record_id:id,payload});
    const sourceRecord=record(saved,id);assert(sourceRecord,'source draft absent after save');assert(samePayload(sourceRecord,payload));
    assert.equal(saved.visible?.mounted,true,'source editor is detached');assert(samePayload(saved.visible,payload),'source actual editor fields differ');
    let received,serverRecord,visible;
    let cached=[];
    while(performance.now()-started<15000){
      const snapshot=await rpc(target,'read-life-status',{record_id:id});received=record(snapshot,id);visible=snapshot.visible;serverRecord=store.record(id);cached=snapshot.cached_attachment_ids??[];
      if(samePayload(received,payload)&&visible?.id===id&&visible.mounted===true&&samePayload(visible,payload)&&samePayload(serverRecord,payload)&&serverRecord.version>(previousVersions.get(id)??0)&&(payload.type==='life_node'||cached.includes(pictureIds[pictureIndex])))break;
      await delay(100);
    }
    assert(samePayload(received,payload),'destination durable record did not converge');assert.equal(visible?.id,id,'destination editor is not showing the record');assert.equal(visible?.mounted,true);assert(samePayload(visible,payload),'destination visible fields differ');assert(samePayload(serverRecord,payload));assert(serverRecord.version>(previousVersions.get(id)??0));
    if(payload.type==='achievement')assert(cached.includes(pictureIds[pictureIndex]),'destination photo is not durably cached');
    previousVersions.set(id,serverRecord.version);const elapsed=performance.now()-started;
    rounds.push({round:index+1,source,target,type:payload.type,elapsed_ms:Math.round(elapsed*100)/100,server_version:serverRecord.version,source_revision:sourceRecord.local_revision??null,content_sha256:createHash('sha256').update(JSON.stringify(payload)).digest('hex'),mounted:true,attachment_id:payload.type==='achievement'?pictureIds[pictureIndex]:null,target_image_cached:payload.type==='achievement'?true:null});
    console.log(JSON.stringify({round:index+1,source,target,elapsed_ms:rounds.at(-1).elapsed_ms}));
  }
  const p95=[...rounds].map(r=>r.elapsed_ms).sort((a,b)=>a-b)[18];assert(p95<=5000,`P95 ${p95}ms exceeds 5000ms`);
  for(const id of previousVersions.keys())assert.equal(store.db.prepare('SELECT COUNT(*) AS n FROM records WHERE id=?').get(id).n,1);
  assert.deepEqual(await treeHashes(join(root,'apps/windows/dist/WhaleWorkbench-win32-x64/resources/app')),clientFingerprints.windows_source_sha256,'Windows package changed during measurement');
  const screenshot=spawnSync(adb,['-s',serial,'exec-out','screencap','-p'],{windowsHide:true,timeout:15000,maxBuffer:16*1024*1024});
  assert.equal(screenshot.status,0,'Could not capture the actual Android editor');
  assert.equal(screenshot.stdout.subarray(0,8).toString('hex'),'89504e470d0a1a0a');
  const androidEvidence=join(root,'apps/android/evidence',version);await mkdir(androidEvidence,{recursive:true});
  await writeFile(join(androidEvidence,'android-life-cross.png'),screenshot.stdout);
}catch(error){failure=error;}
finally{
  for(const client of ['windows','android'])try{await rpc(client,'quit',{},3000);}catch{}
  for(const child of children)if(child.exitCode===null){await Promise.race([once(child,'exit'),delay(2000)]);if(child.exitCode===null)child.kill();}
  for(const target of reversed)try{adbRun(['reverse','--remove',`tcp:${target}`]);}catch{}
  await new Promise(done=>{server.close(done);server.closeAllConnections();});await new Promise(done=>{control.close(done);control.closeAllConnections();});store.close();
  const redact=s=>s.replaceAll(owner.token,'[test token]').replaceAll(mobile.token,'[test token]').replaceAll(controlKey,'[test key]');
  await writeFile(join(runPath,'windows.log'),redact(windowsLog));await writeFile(join(runPath,'android.log'),redact(androidLog));
}
const report={version,run_id:runId,verified_at:new Date().toISOString(),passed:!failure,error:failure?.message??null,rounds,client_fingerprints:clientFingerprints, p95_ms:rounds.length===20?[...rounds].map(r=>r.elapsed_ms).sort((a,b)=>a-b)[18]:null,
  scope:'Actual final packaged Electron and Android emulator through one isolated local HTTP backend. Twenty complete life_node/achievement exchanges, ten of each type across both source directions, native mounted editor and durable record readback; normal root/parent setup and opposite-client photo uploads. No manual sync or forced refresh in measured rounds.',
  timing:'Host monotonic time from native edit dispatch through destination durable data AND mounted editor fields, including normal save/confirmation and bridge costs. Does not measure compositor pixel presentation.',
  physical_s23_tested:false,private_evidence:runPath};
await writeFile(join(outputPath,`native-cross-${runId}.json`),JSON.stringify(report,null,2)+'\n');
if(!failure)await writeFile(join(outputPath,'native-cross.json'),JSON.stringify(report,null,2)+'\n');
console.log(JSON.stringify({passed:report.passed,rounds:rounds.length,p95_ms:report.p95_ms,evidence:outputPath,error:report.error}));
if(failure)process.exitCode=1;
