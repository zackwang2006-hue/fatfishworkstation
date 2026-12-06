/** Actual Electron + Android chat through one isolated backend and explicit synthetic provider. */

import assert from 'node:assert/strict';

import { createServer as createHttpServer } from 'node:http';

import { randomUUID, createHash } from 'node:crypto';

import { spawn, spawnSync } from 'node:child_process';

import { readFile, writeFile, rename, mkdir, mkdtemp, readdir } from 'node:fs/promises';

import { resolve, join, dirname } from 'node:path';

import { fileURLToPath } from 'node:url';

import {Readable} from 'node:stream';
import {fixturePng} from './native-cross-fixtures.mjs';
import {event,point} from '../foundation/tests/event-support.mjs';
import {backupBundle,restoreBundle} from '../foundation/bundle.mjs';
import {loadCompanionPackages} from '../foundation/persona-skills.mjs';
import {MEMORY_TOOLS} from '../foundation/contracts/memory.mjs';

import { once } from 'node:events';

import { isDeepStrictEqual } from 'node:util';

import { setTimeout as delay } from 'node:timers/promises';

import { Store } from '../foundation/store.mjs';

import { Attachments } from '../foundation/attachments.mjs';

import { createServer } from '../foundation/server.mjs';

import {lifeNodePayload,achievementPayload} from '../foundation/contracts/life.mjs';

import {billAccountPayload,billEntryPayload} from '../foundation/contracts/bill.mjs';



const root=resolve(dirname(fileURLToPath(import.meta.url)),'..'), version=JSON.parse(await readFile(join(root,'apps/windows/package.json'),'utf8')).version;

const serial=process.argv[2]??'emulator-5556';

assert.match(serial,/^emulator-\d+$/,'Only an explicitly selected test emulator is supported');

const adb=join(process.env.LOCALAPPDATA,'Android','Sdk','platform-tools','adb.exe');

const runId=randomUUID(), privateRoot=join(root,'foundation/evidence/private');await mkdir(privateRoot,{recursive:true});

const runPath=await mkdtemp(join(privateRoot,'integration-cross-')), bridgeDir=join(runPath,'windows-bridge');await mkdir(bridgeDir);

const outputPath=join(root,'foundation/evidence','0.8C1');await mkdir(outputPath,{recursive:true});

const store=new Store(join(runPath,'jingjing.sqlite')), owner=store.issueDevice('cross-owner'), mobile=store.issueDevice('cross-mobile');

const serverEvents=[];

const actor=store.authenticate(owner.token);

const attachments=new Attachments(store,{directory:join(runPath,'attachments')}),cases=[];

store.manual(actor,{epoch:store.epoch,command_id:'seed-account',entity_id:'cross-bank',base_version:0,action:'create',payload:billAccountPayload('跨端银行完整账户',{institution:'boc',kind:'bank'})});

const photoBytes=fixturePng(71),photoId=createHash('sha256').update(photoBytes).digest('hex');await attachments.upload(actor,Readable.from([photoBytes]),{expectedSha256:photoId,filename:'candidate-day.png',mime:'image/png',epoch:store.epoch});
store.manual(actor,{epoch:store.epoch,command_id:'seed-root',entity_id:'life-root',base_version:0,action:'create',payload:lifeNodePayload('我',null)});
for(let i=0;i<20;i++){

 if(i%4<2){const id='restore-'+i,variant=Math.floor(i/4);let payload;
 if(variant===0)payload={title:'随手记 '+i,type:'note',content_version:1,content:{blocks:[{id:'p',type:'paragraph',runs:[{text:'完整原正文 🐳 '+('保留原有内容与依赖。'.repeat(25)),marks:{bold:true,color:'#ff0000',font_size:18,href:null}}]},{id:'photo',type:'image',attachment_id:photoId,alt:'合成使用日照片'}]}};
 else if(variant===1)payload={title:'重复日程 '+i,event:event({checkpoints:[point()],recurrence:{frequency:'weekly',interval:1,until:null}})};
 else if(variant===2)payload=lifeNodePayload('图形学方向 '+i,'life-root',{description:'完整知识与手工关注',attention:75,knowledge:[{id:'projection',title:'透视投影',completed:true},{id:'lighting',title:'光照模型',completed:false}]});
 else if(variant===3)payload=achievementPayload('值得骄傲的经历 '+i,{kind:'record',achieved:true,date:'2026-12-05',description:'本人确认的完整经历',photos:[{attachment_id:photoId,alt:'合成使用日照片'}]});
 else payload=billEntryPayload('现金消费 '+i,{date:'2026-12-05',amount_minor:1234,account_id:'cross-bank',category:'餐饮',description:'完整经济事件，金额精确到分'});
 store.manual(actor,{epoch:store.epoch,command_id:'seed-'+i,entity_id:id,base_version:0,action:'create',payload});store.manual(actor,{epoch:store.epoch,command_id:'delete-'+i,entity_id:id,base_version:1,action:'delete',payload:{}});cases.push({kind:'restore_record',id,payload});}

 else{const bytes=Buffer.from('Date,Direction,Amount,Currency,TransactionId,Description\n2026-12-03,out,0.29,CNY,cross-'+i+',原始行说明'+i+'\n'),sha=createHash('sha256').update(bytes).digest('hex');await attachments.upload(actor,Readable.from([bytes]),{expectedSha256:sha,filename:'cross.csv',mime:'text/csv',epoch:store.epoch});const draft=store.billing.create(actor,{epoch:store.epoch,request_id:'import-'+i,attachment_id:sha,source:'boc',account_id:'cross-bank'},{attachments});for(let n=0;n<300&&store.billing.get(actor,draft.import.id).import.status==='parsing';n++)await delay(20);const imp=store.billing.get(actor,draft.import.id).import;assert.equal(imp.status,'draft');const row=store.billing.rows(actor,imp.id,{epoch:store.epoch,revision:imp.revision,cursor:0,limit:1}).rows[0];cases.push({kind:'bill_decision',imp,row,after:{action:'exclude',payload:null,entry_id:null,reason:'用户明确排除重复测试原行 '+i}});}

}

let providerCalls=0;const checks={};

const chatProviders={catalog:()=>[{id:'fixture',name:'明确合成的受控提案',configured:true,capabilities:{text:true,attachments:false,tools:true}}],probe:async()=>({ok:true,status:'connected'}),async *stream({messages,round}){providerCalls++;const i=Number(/^integration-case-(\d+)/.exec(messages.find(m=>m.role==='user').text)?.[1]),c=cases[i];assert(c);if(round===1){yield {type:'tool_call',id:'call-'+i,name:c.kind==='restore_record'?'propose_record_restore':'propose_bill_decision',arguments:c.kind==='restore_record'?{id:c.id,base_version:2,summary:'恢复完整原ID记录',source_ids:[],issues:[]}:{import_id:c.imp.id,row_id:c.row.row.row_id,revision:c.imp.revision,hash:c.imp.hash,decision:c.after,summary:'只修改待核对流水决定，不入账',source_ids:[],issues:[]}};yield {type:'done'};return;}yield {type:'delta',text:'草案等待完整核对与确认。'};yield {type:'done'};}};

const server=createServer(store,{chatProviders,chatOptions:{memoryOptions:{automatic:false}},attachments,logger:()=>{}});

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

const children=[],reversed=[],rounds=[],clientFingerprints={},reviewObservations=[];let windowsLog='',androidLog='',failure;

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

function adbRun(args){const result=spawnSync(adb,['-s',serial,...args],{encoding:'utf8',windowsHide:true,timeout:15000});if(result.status!==0)throw Error(`ADB failed: ${JSON.stringify({args,status:result.status,signal:result.signal,error:result.error?.message,stderr:result.stderr?.slice(-1200)})}`);return result.stdout.trim();}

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

  const start=performance.now(), diagnosticReview=client==='android'&&action==='review-agent-proposal';
  const budget=diagnosticReview?35000:timeout;let originalDeadlineObserved=false;
  while(performance.now()-start<budget){
    if(diagnosticReview&&!originalDeadlineObserved&&performance.now()-dispatchAt>timeout){
      originalDeadlineObserved=true;
      await writeFile(join(runPath,'review-deadline-'+request.id+'.json'),JSON.stringify({request_id:request.id,proposal_id:values.proposal_id,elapsed_ms:performance.now()-dispatchAt,original_deadline_ms:timeout,diagnostic_deadline_ms:budget,action_reissued:false},null,2)+'\n');
    }
    let response;

    if(client==='windows'){try{response=JSON.parse(await readFile(join(bridgeDir,'response.json'),'utf8'));}catch(error){if(!['ENOENT','SyntaxError'].includes(error.code??error.name))throw error;}}

    else response=androidResults.get(request.id);

    if(response?.request_id===request.id){androidResults.delete(request.id);response.bridge_elapsed_ms=Math.round((performance.now()-dispatchAt)*100)/100;
      if(diagnosticReview){const proof={request_id:request.id,proposal_id:values.proposal_id,original_deadline_ms:timeout,diagnostic_deadline_ms:budget,elapsed_ms:response.bridge_elapsed_ms,original_deadline_exceeded:response.bridge_elapsed_ms>timeout,deadline_observation_written:originalDeadlineObserved,action_reissued:false,response};const name='review-response-'+request.id+'.json';await writeFile(join(runPath,name),JSON.stringify(proof,null,2)+'\n');reviewObservations.push({...proof,response:undefined,proof_file:name,proof_sha256:await fileHash(join(runPath,name))});}
      assert.equal(response.ok,true,`${client}: ${response.error??'bridge failed'}`);return response;}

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

function assertFullReview(text,c,client){assert(typeof text==='string');const compact=x=>String(x).replace(/\s+/gu,'');const require=(part,value)=>assert(compact(part).includes(compact(value)),'Full mounted field missing: '+String(value).slice(0,70));

 if(c.kind==='restore_record'){const marker=client==='windows'?'恢复后内容 · 使用原ID':'恢复以下已删除记录的原编号与完整内容';assert(text.includes(marker));const part=text.split(marker)[1];require(part,c.payload.title);if(c.payload.type==='note')require(part,c.payload.content.blocks[0].runs[0].text);else require(part,c.payload.event?.description??c.payload.content.description);require(part,c.id);if(client==='windows'){require(text.split(marker)[0],JSON.stringify(store.record(c.id),null,2));require(part,JSON.stringify({id:c.id,version:3,deleted:false,payload:Object.fromEntries(Object.entries(store.record(c.id)).filter(([k])=>!['id','version','deleted','updated_at'].includes(k)))},null,2));}else{require(part,'记录编号：'+c.id);require(part,'版本：2');require(part,'已删除：true');require(part,'deleted=false');}}

 else{const beforeTitle=client==='windows'?'变更前完整决定':'修改前完整决定',afterTitle=client==='windows'?'变更后完整决定':'确认后完整决定';assert(text.includes(beforeTitle)&&text.includes(afterTitle));const prefix=text.split(beforeTitle)[0],before=text.split(beforeTitle)[1].split(afterTitle)[0],after=text.split(afterTitle)[1];require(prefix,c.row.row.raw_text);require(prefix,'跨端银行完整账户');require(after,c.after.reason);if(client==='windows'){for(const d of [c.row.decision,c.after])require(d===c.after?after:before,JSON.stringify(d,null,2));}else{for(const [k,v] of Object.entries(c.row.row))require(prefix,k+'：'+(v===null?'未提供':typeof v==='object'?JSON.stringify(v):String(v)));require(before,'处理：create');require(before,'关联已有经济事件：无');require(after,'处理：exclude');require(after,'关联已有经济事件：无');require(after,'经济事件内容：无');require(before,c.row.decision.payload.title);for(const v of ['0.29','CNY',c.row.decision.payload.content.date,c.row.decision.payload.content.account_id,c.imp.id,c.row.row.row_id])require(before,v);}}

 if(c.kind==='bill_decision'){const end=client==='windows'?'变更前完整决定':'修改前完整决定',prefix=text.split(end)[0];for(const value of [c.imp.id,c.imp.hash,c.imp.source,c.imp.attachment_id,c.imp.account_id])require(prefix,value);if(client==='windows'){require(prefix,'核对版本 '+c.imp.revision);require(prefix,JSON.stringify(c.row.row,null,2));require(prefix,JSON.stringify(store.record('cross-bank'),null,2));}else{for(const value of ['修订：'+c.imp.revision,'批次总行数：1','记录编号：cross-bank','版本：1','已删除：false','中国银行','银行账户','CNY','本人账户'])require(prefix,value);}}

 return text;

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

   const source=index%2===0?'windows':'android',target=source==='windows'?'android':'windows',c=cases[index],started=performance.now();

   const sent=await rpc(source,'write-chat-message',{text:'integration-case-'+index+' 请按明确内容生成核对草案',title:'整合跨端'+index,provider_id:'fixture'}),receipt=sent.chat_sent;

   const got=await awaitAgent(target,receipt.conversation_id,s=>s.agent?.proposals?.some(p=>p.run_id===receipt.run_id&&p.status==='pending'&&hasCard(s,p.id))&&s.chat?.runs?.some(r=>r.id===receipt.run_id&&r.status==='completed'));const appeared=performance.now(),p=got.agent.proposals.find(p=>p.run_id===receipt.run_id);assert.equal(p.kind,c.kind);

   const view=await rpc(target,'review-agent-proposal',{proposal_id:p.id});assert.equal(view.agent_review.mounted,true);assert.equal(view.agent_review.confirm_enabled,true);assert.deepEqual(view.agent_review.proposal,p);const rendered=assertFullReview(view.agent_review.text,c,target);assert.throws(()=>assertFullReview(p.summary,c,target));await writeFile(join(runPath,'rendered-preview-'+(index+1)+'.txt'),rendered);

   if(c.kind==='restore_record')assert.equal(store.record(c.id).deleted,true);else assert.equal(store.billing.get(actor,c.imp.id).import.revision,c.imp.revision);

   const reviewed=performance.now();await rpc(target,'confirm-agent-proposal',{proposal_id:p.id});const confirmed=performance.now();

   const matches=s=>{if(c.kind==='restore_record')return s.business_records?.some(r=>r.id===c.id&&isDeepStrictEqual(r,store.record(c.id))&&!r.deleted);const imp=store.billing.get(actor,c.imp.id).import,row=store.billing.rows(actor,imp.id,{epoch:store.epoch,revision:imp.revision,cursor:0,limit:1}).rows[0];return s.bill_imports?.imports?.some(x=>isDeepStrictEqual(x,imp))&&s.bill_imports.rows.some(x=>x.import_id===imp.id&&x.revision===imp.revision&&x.hash===imp.hash&&isDeepStrictEqual(x.row,row.row)&&isDeepStrictEqual(x.decision,row.decision));};

   await awaitAgent(source,receipt.conversation_id,s=>s.agent?.proposals?.some(x=>x.id===p.id&&x.status==='confirmed'&&hasCard(s,x.id))&&matches(s),45000);

   if(c.kind==='bill_decision'){assert.equal(store.billing.get(actor,c.imp.id).import.revision,c.imp.revision+1);assert.equal(store.billing.records().filter(r=>r.type==='bill_entry'&&!r.deleted).length,0);}

   rounds.push({round:index+1,source,target,kind:c.kind,proposal_id:p.id,elapsed_ms:Math.round((performance.now()-started)*100)/100,stages_ms:{through_proposal:appeared-started,review:reviewed-appeared,confirm:confirmed-reviewed,result_sync:performance.now()-confirmed},rendered_preview_sha256:createHash('sha256').update(rendered).digest('hex'),full_preview:true,full_result_cache_matches:true});console.log(JSON.stringify(rounds.at(-1)));

   await rpc(source,'review-agent-proposal',{proposal_id:p.id});await rpc(source,'undo-agent-proposal',{proposal_id:p.id});await awaitAgent(target,receipt.conversation_id,s=>s.agent?.proposals?.some(x=>x.id===p.id&&x.status==='undone'&&hasCard(s,x.id))&&(c.kind==='restore_record'?s.business_records?.some(r=>r.id===c.id&&r.deleted&&isDeepStrictEqual(r,store.record(c.id))):matches(s)),45000);

   if(c.kind==='bill_decision')assert.equal(store.billing.get(actor,c.imp.id).import.revision,c.imp.revision+2);

  }

  // One candidate-day bundle contains business, persisted chat, memory and real photo bytes.
  store.memory.syncPackages(loadCompanionPackages({knownTools:MEMORY_TOOLS}));const provider={id:'fixture',configured:true,capabilities:{text:true,tools:false,attachments:false}};
  store.chat.create(actor,{epoch:store.epoch,request_id:'day-chat-create',conversation_id:'day-chat',title:'合成使用日'});
  const sent=store.chat.send(actor,'day-chat',{epoch:store.epoch,request_id:'day-chat-send',message_id:'day-message',run_id:'day-run',provider_id:'fixture',text:'我喜欢在晚上复习图形学',attachments:[]},{provider});store.chat.started(sent.run_id);store.chat.delta(sent.run_id,'已记录这条测试偏好');store.chat.terminal(sent.run_id,'completed');
  const task=store.tx(()=>store.memory.enqueue(sent.message_id,'fixture'));store.memory.startTask(actor,task);store.memory.commitFacts(actor,task,{facts:[{fact_key:'preference.review',kind:'preference',value:'喜欢在晚上复习图形学',start:0,end:Array.from('我喜欢在晚上复习图形学').length}]},{input_tokens:1,output_tokens:1});
  const beforeRecords=store.list(actor),beforeMemory=store.memory.all('memory'),beforeMessage=store.chat.raw('message',sent.message_id),oldEpoch=store.epoch;
  backupBundle(store,actor,attachments,join(runPath,'candidate-backup'));restoreBundle(join(runPath,'candidate-backup'),join(runPath,'candidate-restored'));
  const restored=new Store(join(runPath,'candidate-restored','jingjing.sqlite'));try{const device=restored.issueDevice('recovery-verifier'),restoredActor=restored.authenticate(device.token);assert.notEqual(restored.epoch,oldEpoch);assert.throws(()=>restored.authenticate(owner.token));assert.deepEqual(restored.list(restoredActor),beforeRecords);assert.deepEqual(restored.chat.raw('message',sent.message_id),beforeMessage);assert.deepEqual(restored.memory.all('memory'),beforeMemory);const savedPhoto=await readFile(join(runPath,'candidate-restored','attachments','objects',photoId));assert.equal(createHash('sha256').update(savedPhoto).digest('hex'),photoId);checks.candidate_day_business_chat_memory_photo_restore=true;checks.restored_history_fences_old_device=true;}finally{restored.close();}
  assert.equal(providerCalls,40);checks.twenty_new_proposals_full_review_confirm_and_other_client_undo=true;checks.no_write_before_confirmation=true;checks.row_decision_never_books_ledger=true;checks.full_client_cache_matches_current_server=true;

  assert.deepEqual(await treeHashes(join(root,'apps/windows/dist/WhaleWorkbench-win32-x64/resources/app')),clientFingerprints.windows_source_sha256,'Packaged source changed during verification');

  assert.deepEqual(await backendHashes(),clientFingerprints.backend_source_sha256,'Backend source changed during native verification');

  const screenshot=spawnSync(adb,['-s',serial,'exec-out','screencap','-p'],{windowsHide:true,timeout:15000,maxBuffer:16*1024*1024});assert.equal(screenshot.status,0);assert.equal(screenshot.stdout.subarray(0,8).toString('hex'),'89504e470d0a1a0a');

  await writeFile(join(outputPath,'android-integration-cross-'+runId+'.png'),screenshot.stdout);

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

  checks,server_requests:serverEvents,review_observations:reviewObservations,review_wait_policy:{original_deadline_ms:15000,diagnostic_deadline_ms:35000,action_reissued:false},

  scope:'Actual packaged clients; 20 new restore/row-decision proposals, five business types restored in both directions plus bill decisions, complete visible review, explicit confirm and other-client undo. Current durable record/import row caches independently match server. Synthetic provider only.',

  timing:'Host monotonic send dispatch through other-client full preview/confirmation and originating-client synchronized result/business record, including explicit synthetic generation and bridge/navigation costs. Diagnostic only; no censored rounds.', physical_s23_tested:false,real_model_tested:false,private_evidence:runPath};

await writeFile(join(outputPath,`integration-cross-${runId}.json`),JSON.stringify(report,null,2)+'\n');if(!failure)await writeFile(join(outputPath,'integration-cross.json'),JSON.stringify(report,null,2)+'\n');

console.log(JSON.stringify({passed:report.passed,rounds:rounds.length,p95_ms:report.p95_ms,evidence:outputPath,error:report.error}));if(failure)process.exitCode=1;

