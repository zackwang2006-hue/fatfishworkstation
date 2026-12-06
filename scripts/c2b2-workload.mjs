/** Headless synthetic workload. Imports production storage/runtime, never Electron or credentials. */
import assert from 'node:assert/strict';
import {existsSync, mkdirSync, lstatSync, realpathSync, readFileSync, readdirSync, rmSync} from 'node:fs';
import {resolve, join, relative, sep, isAbsolute} from 'node:path';
import {createHash} from 'node:crypto';
import {Readable} from 'node:stream';
import {createServer as httpServer,request as httpRequest} from 'node:http';
import {setTimeout as delay} from 'node:timers/promises';
import {Store, canonical} from '../foundation/store.mjs';
import {createServer} from '../foundation/server.mjs';
import {Attachments} from '../foundation/attachments.mjs';
import {backupBundle, restoreBundle} from '../foundation/bundle.mjs';
import {OfflineQueue, AtomicJsonStorage} from '../foundation/client/offline-queue.mjs';
import {ServerCache} from '../foundation/client/server-cache.mjs';
import {LocalDatabase} from '../apps/windows/local-database.mjs';
import {AutoSync} from '../apps/windows/auto-sync.mjs';
import {plainNotePayload} from '../foundation/contracts/draft.mjs';

const digest = value => createHash('sha256').update(typeof value === 'string' || Buffer.isBuffer(value) ? value : canonical(value)).digest('hex');
const FIXTURE_ROWS=384, SLOT_COUNT=64, MAX_CYCLES=1024;
function rowHash(db,table,{where='',args=[]}={}){const hash=createHash('sha256');let rows=0;for(const row of db.prepare(`SELECT * FROM ${table} ${where} ORDER BY id`).iterate(...args)){const value=canonical(row);hash.update(String(Buffer.byteLength(value)));hash.update(':');hash.update(value);hash.update('\n');rows++;}return {rows,sha256:hash.digest('hex')};}
function databaseFingerprint(store){return {records:rowHash(store.db,'records'),messages:rowHash(store.db,'chat_messages'),conversations:rowHash(store.db,'chat_conversations'),chatRuns:rowHash(store.db,'chat_runs'),memories:rowHash(store.db,'memory_entities',{where:"WHERE kind='memory'"}),memoryTasks:rowHash(store.db,'memory_entities',{where:"WHERE kind='task'"}),commands:rowHash(store.db,'commands'),proposals:rowHash(store.db,'proposals')};}
const provider = {id:'b2_fixture',name:'B2 in-process synthetic provider',configured:true,capabilities:{text:true,tools:false,attachments:false}};
async function until(fn, label, timeout=10000) {const start=performance.now();for(;;){const value=fn();if(value)return value;if(performance.now()-start>timeout)throw Error('B2_TIMEOUT_'+label);await delay(10);}}
function inspectTree(path) {const s=lstatSync(path);if(s.isSymbolicLink())throw Error('B2_SYMLINK_REJECTED');if(s.isDirectory())for(const entry of readdirSync(path))inspectTree(join(path,entry));else if(!s.isFile())throw Error('B2_SPECIAL_FILE_REJECTED');}
function under(root,path) {const rel=relative(root,resolve(path));if(!rel||isAbsolute(rel)||rel==='..'||rel.startsWith('..'+sep))throw Error('B2_OUTSIDE_WORKLOAD');return resolve(path);}

/** Root must already be a fresh, supervisor-owned run directory. No personal path defaults. */
export async function createWorkload({root,runId,backupEvery=10,warmupCycles=20}={}) {
  if(typeof root!=='string'||!isAbsolute(root)||typeof runId!=='string'||!(/^[a-zA-Z0-9_-]{1,80}$/).test(runId)||!Number.isInteger(backupEvery)||backupEvery<1||!Number.isInteger(warmupCycles)||warmupCycles<1||warmupCycles>100)throw Error('B2_INVALID_OPTIONS');
  if(!lstatSync(root).isDirectory()||lstatSync(root).isSymbolicLink())throw Error('B2_INVALID_ROOT');root=realpathSync(root);
  const directory=under(root,join(root,'workload'));
  if(existsSync(directory))inspectTree(directory);else mkdirSync(directory,{mode:0o700});
  const storage=new AtomicJsonStorage(join(directory,'checkpoint.json'));
  let state=await storage.load(),store,local,queue,cache,server,proxy,scheduler,actor,attachments,origin,dropMode=null,closed=false,providerCalls=0,syncCompleted=0,socketFaults={before:0,after:0};
  if(state&&(state.kind!=='jingjing-b2-synthetic'||state.runId!==runId))throw Error('B2_WORKLOAD_BINDING_MISMATCH');
  if(!state&&readdirSync(directory).length)throw Error('B2_WORKLOAD_DIRECTORY_NOT_EMPTY');
  const reportChecks={};
  const safeRemove=path=>{under(directory,path);inspectTree(path);rmSync(path,{recursive:true,force:false});};
  const persist=()=>storage.save(state);
  const fields=record=>Object.fromEntries(Object.entries(record).filter(([key])=>!['id','version','deleted','updated_at'].includes(key)));
  const note=(index,suffix='')=>{const p=plainNotePayload({title:`合成记录 ${index}${suffix}`,text:`完整内容 第${index}轮 🐳\n`+'中文颜色正文 '.repeat(40)});p.content.blocks[0].runs[0].marks={...p.content.blocks[0].runs[0].marks,bold:true,color:'#3366cc'};return p;};
  const command=(index,tag,payload=note(index))=>{const id=tag==='sync'?`b2-sync-slot-${index%SLOT_COUNT}`:`b2-${tag}-${index}`,current=store.record(id);return {epoch:store.epoch,command_id:`b2-${tag}-${index}`,entity_id:id,base_version:current?.version??0,action:current?'update':'create',payload};};
  const responseHash=()=>digest(databaseFingerprint(store));
  async function api(path,body,{allowOffline=false}={}) {
    // Construct URLs only from our ephemeral loopback listener and a fixed local path.
    assert(path.startsWith('/v1/')&&!path.includes('://'));
    const r=await fetch(origin+path,{method:body===undefined?'GET':'POST',headers:{Authorization:'Bearer '+state.device.token,'X-Jingjing-Protocol':'4','Content-Type':'application/json',Connection:'close'},body:body===undefined?undefined:JSON.stringify(body),signal:AbortSignal.timeout(5000)});
    const value=await r.json();if(!r.ok)throw Object.assign(Error(value.error??'B2_HTTP_ERROR'),{code:value.error,status:r.status});return value;
  }
  async function startServer() {
    const providers={catalog:()=>[provider],async *stream(input){providerCalls++;const source=input.messages.at(-1)?.text??'';yield {type:'delta',text:input.purpose==='memory_extract'?JSON.stringify({facts:[{fact_key:'preference.b2_fixture_'+digest(source).slice(0,12),kind:'preference',value:'喜欢在晚上复习图形学',start:0,end:Array.from(source).length}]}):'已收到这条合成聊天。'};yield {type:'done',usage:{input_tokens:1,output_tokens:1}};}};
    server=createServer(store,{attachments,logger:()=>{},chatProviders:providers,voiceProviders:{catalog:()=>({providers:[],configuration_error:null})},agentSources:{async readUrl(){throw Error('B2_EXTERNAL_SOURCE_DISABLED');}},chatOptions:{memoryOptions:{automatic:true},flushMs:10}});
    await new Promise((ok,bad)=>{server.once('error',bad);server.listen(0,'127.0.0.1',()=>{server.off('error',bad);ok();});});
    proxy=httpServer((req,res)=>{
      if(!req.url.startsWith('/v1/')||req.url.includes('://')){res.writeHead(400);res.end();return;}
      const applies=req.method==='POST'&&req.url==='/v1/sync/push';
      const fault=applies?dropMode:null;if(applies)dropMode=null;
      if(fault==='before'){socketFaults.before++;req.socket.destroy();return;}
      const upstream=httpRequest({host:'127.0.0.1',port:server.address().port,path:req.url,method:req.method,headers:{...req.headers,host:`127.0.0.1:${server.address().port}`},agent:false},incoming=>{
        if(fault==='after'){incoming.resume();incoming.once('end',()=>{socketFaults.after++;req.socket.destroy();});return;}
        res.writeHead(incoming.statusCode,incoming.headers);incoming.pipe(res);
      });upstream.on('error',()=>res.destroy());req.on('error',()=>upstream.destroy());req.pipe(upstream);
    });
    await new Promise((ok,bad)=>{proxy.once('error',bad);proxy.listen(0,'127.0.0.1',()=>{proxy.off('error',bad);ok();});});
    origin='http://127.0.0.1:'+proxy.address().port;
  }
  async function stopServer() {if(proxy){proxy.closeAllConnections();await new Promise(r=>proxy.close(r));proxy=null;}if(!server)return;server.chatRuntime.close();server.voiceRuntime.close();server.closeAllConnections();await new Promise(r=>server.close(r));await Promise.allSettled([...server.chatRuntime.running.values()].map(r=>r.promise));server=null;}
  async function openResources() {
    store=new Store(join(directory,'server.sqlite'));attachments=new Attachments(store,{directory:join(directory,'attachments')});
    if(!state){state={kind:'jingjing-b2-synthetic',runId,lastCycle:0,epoch:store.epoch,device:store.issueDevice('B2 synthetic owner'),pending:null,backups:[],recoveryCount:0,expectedDigest:null,inFlight:null,fixtureStatus:'new',warmupDone:false,warmupCycles:0};await persist();}
    assert.equal(store.epoch,state.epoch);actor=store.authenticate(state.device.token);
    local=await LocalDatabase.open({directory:join(directory,'desktop')});
    queue=await OfflineQueue.open({storage:local.adapter('queue')});cache=await ServerCache.open({storage:local.adapter('cache')});
    await startServer();
  }
  async function sync() {
    const push=await queue.flush(body=>api('/v1/sync/push',body));
    if(push.retry_pending)throw Object.assign(Error('REAL_LOOPBACK_SOCKET_INTERRUPTED'),{code:'REAL_LOOPBACK_SOCKET_INTERRUPTED'});
    const pull=await cache.pull(({epoch,cursor,limit})=>api(`/v1/sync/pull?cursor=${cursor}&limit=${limit}${epoch?'&epoch='+epoch:''}`),{maxPages:10000});
    assert.equal(pull.has_more,false);syncCompleted++;return push;
  }
  async function autoDrain() {
    const before=syncCompleted;scheduler??=new AutoSync({sync,interval:100});scheduler.start();
    await until(()=>syncCompleted>before&&queue.pendingCount()===0&&!scheduler.running&&scheduler.state.failures===0,'automatic_sync');
    await scheduler.stop();
  }
  async function chat(index) {
    const conversation_id='b2-chat-'+index,text='我喜欢在晚上复习图形学，合成轮次 '+index;
    await api('/v1/chat/conversations',{epoch:store.epoch,request_id:'create-'+conversation_id,conversation_id,title:'合成聊天'});
    const body={epoch:store.epoch,request_id:'send-'+conversation_id,message_id:'b2-message-'+index,run_id:'b2-run-'+index,provider_id:provider.id,text,attachments:[]};
    const sent=await api(`/v1/chat/conversations/${conversation_id}/messages`,body);
    assert.deepEqual(await api(`/v1/chat/conversations/${conversation_id}/messages`,body),sent);
    await until(()=>store.chat.raw('run',body.run_id)?.status==='completed','chat');
    const taskQuery=store.db.prepare("SELECT json FROM memory_entities WHERE kind='task' AND json_extract(json,'$.message_id')=?");
    const task=await until(()=>{const raw=taskQuery.get(body.message_id);if(!raw)return null;const t=JSON.parse(raw.json);return t.status==='completed'?t:null;},'memory');
    assert.equal(store.chat.raw('message',body.message_id).text,text);
    assert(store.db.prepare("SELECT 1 FROM memory_entities m,json_each(m.json,'$.sources') s WHERE m.kind='memory' AND json_extract(s.value,'$.message_id')=? LIMIT 1").get(body.message_id));
    return {message:body.message_id,run:body.run_id,task:task.id};
  }
  async function verifyBackup(index) {
    await scheduler?.stop();await until(()=>server.chatRuntime.running.size===0&&!server.chatRuntime.memoryRuntime.running,'backup_quiescent');
    const name='backup-'+index,path=under(directory,join(directory,name)),restore=under(directory,join(directory,'restore-'+index));
    const before=databaseFingerprint(store);
    const manifest=backupBundle(store,actor,attachments,path),result=restoreBundle(path,restore),reopened=new Store(join(restore,'jingjing.sqlite'));
    try{assert.notEqual(result.epoch,store.epoch);assert.throws(()=>reopened.authenticate(state.device.token));assert.deepEqual(databaseFingerprint(reopened),before);for(const f of manifest.attachments.files)assert.equal(digest(readFileSync(join(restore,'attachments','objects',f.id))),f.id);assert.equal(reopened.db.prepare('PRAGMA integrity_check').get().integrity_check,'ok');}finally{reopened.close();}
    state.backups.push({index,name,restore:'restore-'+index,files:manifest.attachments.files.length,digest:digest(before)});
    while(state.backups.length>2){const old=state.backups.shift();safeRemove(join(directory,old.name));safeRemove(join(directory,old.restore));}
    return {backup:name,records:before.records.rows,attachments:manifest.attachments.files.length};
  }
  async function undoBoundary() {
    let now=1000;const boundary=new Store(':memory:',{clock:()=>now});try{const a=boundary.authenticate(boundary.issueDevice('synthetic-clock-owner').token);for(const id of ['before','exact','after'])boundary.manual(a,{epoch:boundary.epoch,command_id:id,entity_id:id,base_version:0,action:'create',payload:note(0,id)});now+=72*3600000-1;assert.equal(boundary.undo(a,'before',{epoch:boundary.epoch,command_id:'undo-before'}).status,'undone');now++;assert.equal(boundary.undo(a,'exact',{epoch:boundary.epoch,command_id:'undo-exact'}).status,'undone');now++;assert.throws(()=>boundary.undo(a,'after',{epoch:boundary.epoch,command_id:'undo-after'}),{code:'UNDO_EXPIRED'});assert.equal(boundary.record('after').version,1);return {before_ms:72*3600000-1,exact_ms:72*3600000,after_ms:72*3600000+1,clock:'injected-not-wall-time'};}finally{boundary.close();}
  }
  function verifyCompleteCache(){
    const persisted=local.db.prepare('SELECT record_json FROM cache_records WHERE id=?');let count=0;
    for(const row of store.db.prepare('SELECT * FROM records ORDER BY id').iterate()){
      const expected=store.publicRecord(row);assert.deepEqual(cache.get(row.id),expected);const raw=persisted.get(row.id);assert(raw);assert.deepEqual(JSON.parse(raw.record_json),expected);count++;
    }
    assert.equal(cache.count(),count);assert.equal(local.db.prepare('SELECT count(*) AS n FROM cache_records').get().n,count);return count;
  }
  async function seedFixture(){
    if(state.fixtureStatus==='ready')return;
    assert.equal(state.fixtureStatus,'new','B2_INCOMPLETE_FIXTURE');state.fixtureStatus='building';await persist();
    for(let n=0;n<FIXTURE_ROWS;n++){
      const id=n<256?'b2-base-'+n:n<320?'b2-sync-slot-'+(n-256):'b2-confirm-slot-'+(n-320);
      const result=store.manual(actor,{epoch:store.epoch,command_id:'seed-'+id,entity_id:id,base_version:0,action:'create',payload:note(-n,'基线')});assert.equal(result.status,'completed');
    }
    await sync();assert.equal(verifyCompleteCache(),FIXTURE_ROWS);state.fixtureStatus='ready';state.expectedDigest=responseHash();await persist();
  }
  async function warmup({shouldStop=()=>false}={}){
    assert.equal(typeof shouldStop,'function','B2_INVALID_STOP_CALLBACK');
    if(state.warmupDone)return {alreadyCompleted:true,cycles:state.warmupCycles,records:cache.count(),lastCycle:state.lastCycle};
    const started=performance.now(),resumeFrom=state.warmupCycles;
    const interrupted=()=>({interrupted:true,alreadyCompleted:false,cycles:state.warmupCycles,resumeFrom,durationMs:performance.now()-started,records:cache.count(),lastCycle:state.lastCycle});
    if(shouldStop())return interrupted();await seedFixture();
    while(state.warmupCycles<warmupCycles){
      if(shouldStop())return interrupted();await cycle(state.lastCycle+1);state.warmupCycles++;await persist();
    }
    if(shouldStop())return interrupted();
    state.warmupDone=true;await persist();return {interrupted:false,alreadyCompleted:false,cycles:state.warmupCycles,resumeFrom,durationMs:performance.now()-started,records:cache.count(),lastCycle:state.lastCycle,paths:['real_socket_disconnect','automatic_reconnect','confirm','cancel','chat','automatic_memory','bundle_backup_restore','full_payload_comparison']};
  }
  async function cycle(index) {
    assert(!closed&&!state.pending&&!state.inFlight);assert.equal(index,state.lastCycle+1);assert(index<=MAX_CYCLES,'B2_CYCLE_BUDGET_EXCEEDED');
    await seedFixture();const started=performance.now(),checks={};state.inFlight={index,startedAt:new Date().toISOString()};await persist();
    const cmd=command(index,'sync'),prior=store.record(cmd.entity_id);await queue.enqueue(cmd);const oldFaults=socketFaults.before;dropMode='before';
    scheduler=new AutoSync({sync,interval:100});scheduler.start();await until(()=>scheduler.state.failures>0&&!scheduler.running,'offline_observed');
    assert.equal(socketFaults.before,oldFaults+1);assert.deepEqual(queue.get(cmd.command_id).command,cmd);assert.deepEqual(store.record(cmd.entity_id),prior);checks.real_tcp_disconnect_preserves_original_command=true;
    scheduler.trigger('network');await until(()=>queue.state(cmd.command_id)==='acked'&&!scheduler.running,'network_reconnected');await scheduler.stop();
    assert.deepEqual(fields(cache.get(cmd.entity_id)),cmd.payload);assert.equal(store.record(cmd.entity_id).version,cmd.base_version+1);checks.automatic_reconnect_sqlite_payload=true;
    for(const decision of ['confirm','cancel']){
      const commandId=`b2-${decision}-${index}`,id=`b2-confirm-slot-${index%SLOT_COUNT}`,before=store.record(id);
      const p=await api('/v1/proposals',{epoch:store.epoch,request_id:commandId,mutations:[{entity_id:id,base_version:before.version,action:'update',payload:note(index,decision)}]});
      assert.deepEqual(store.record(id),before);const body={epoch:store.epoch,command_id:commandId,decision},receipt=await api(`/v1/proposals/${p.id}/decision`,body);assert.deepEqual(await api(`/v1/proposals/${p.id}/decision`,body),receipt);assert.equal(receipt.status,decision==='confirm'?'completed':'cancelled');
      if(decision==='confirm')assert.equal(store.record(id).version,before.version+1);else assert.deepEqual(store.record(id),before);
    }checks.confirm_cancel_and_replay=true;
    const chatResult=await chat(index);checks.chat_and_automatic_memory=true;
    await autoDrain();const count=verifyCompleteCache();checks.complete_memory_sqlite_server_payloads_match=true;
    let backup=null;if(index===1||index%backupEvery===0){backup=await verifyBackup(index);checks.backup_restore_full_payload_and_old_identity_rejected=true;}
    if(index===1){await undoBoundary();checks.undo_72h_injected_boundary=true;}
    state.lastCycle=index;state.inFlight=null;state.expectedDigest=responseHash();await persist();Object.assign(reportChecks,checks);
    return {index,checks,latency_ms:performance.now()-started,chat:chatResult,backup,records:count,queue_pending:queue.pendingCount(),provider_calls:providerCalls,socket_faults:{...socketFaults},growthBudget:{businessRecords:FIXTURE_ROWS,maximumCycles:MAX_CYCLES,chatPerCycle:1,commandHistoryRetained:true}};
  }
  async function prepareInterrupted(index) {
    assert(!state.pending&&!state.inFlight);assert.equal(index,state.lastCycle+1);await seedFixture();await scheduler?.stop();
    const cmd=command(index,'interrupted');await queue.enqueue(cmd);
    state.pending={index,command:cmd,command_sha256:digest(cmd),chat_id:'b2-interrupted-chat-'+index,run_id:'b2-interrupted-run-'+index,message_id:'b2-interrupted-message-'+index,task_id:null,committed:false};await persist();
    const oldFaults=socketFaults.after;dropMode='after';const result=await queue.flush(body=>api('/v1/sync/push',body));assert.equal(socketFaults.after,oldFaults+1);assert.equal(result.retry_pending,1);assert.equal(store.record(cmd.entity_id).version,1);
    const p=state.pending;store.chat.create(actor,{epoch:store.epoch,request_id:p.chat_id,conversation_id:p.chat_id,title:'中断合成聊天'});const sent=store.chat.send(actor,p.chat_id,{epoch:store.epoch,request_id:p.message_id,message_id:p.message_id,run_id:p.run_id,provider_id:provider.id,text:'这是一条仅用于强杀恢复的合成消息',attachments:[]},{provider});store.chat.started(sent.run_id);store.chat.delta(sent.run_id,'已经持久化的部分回复');p.task_id=store.tx(()=>store.memory.enqueue(p.message_id,provider.id));store.memory.startTask(actor,p.task_id);
    p.committed=true;p.message=store.chat.raw('message',p.message_id);p.assistant=store.chat.raw('message',store.chat.raw('run',p.run_id).assistant_message_id);await persist();
    return {pending:true,index,command_id:cmd.command_id,command_sha256:p.command_sha256,queue_state:queue.get(cmd.command_id).state,server_version:1,chat_run:p.run_id,memory_task:p.task_id};
  }
  async function recover() {
    assert(!state.inFlight,'B2_INCOMPLETE_CYCLE_PRESERVED');assert(state.fixtureStatus!=='building','B2_INCOMPLETE_FIXTURE');const checks={};if(state.pending){const p=state.pending;assert(p.committed,'Interruption fixture incomplete; preserve evidence and fail');const queued=queue.get(p.command.command_id);assert(queued);assert.deepEqual(queued.command,p.command);assert.equal(digest(queued.command),p.command_sha256);assert.equal(store.record(p.command.entity_id).version,1);assert.equal(store.chat.raw('run',p.run_id).status,'interrupted');assert.equal(store.memory.raw(p.task_id).status,'interrupted');assert.deepEqual(store.chat.raw('message',p.message_id),p.message);assert.equal(store.chat.raw('message',p.assistant.id).text,p.assistant.text);assert.equal(providerCalls,0);await autoDrain();assert.equal(store.record(p.command.entity_id).version,1);assert.equal(queue.get(p.command.command_id).state,'acked');assert.deepEqual(fields(cache.get(p.command.entity_id)),p.command.payload);state.lastCycle=p.index;state.pending=null;state.recoveryCount++;state.expectedDigest=responseHash();await persist();Object.assign(checks,{crash_original_command_and_payload:true,post_commit_reply_loss_exactly_once:true,chat_partial_preserved_and_interrupted:true,memory_task_interrupted_without_model_retry:true});}
    else if(state.expectedDigest){assert.equal(responseHash(),state.expectedDigest);checks.records_chat_memory_reopen_digest=true;}
    await sync();Object.assign(reportChecks,checks);return {lastCycle:state.lastCycle,recoveryCount:state.recoveryCount,checks,records:cache.count(),pending:queue.pendingCount()};
  }
  async function checkpoint(){await persist();return {runId,lastCycle:state.lastCycle,warmupDone:state.warmupDone,warmupCycles:state.warmupCycles,inFlight:state.inFlight,recoveryCount:state.recoveryCount,pending:Boolean(state.pending),backups:state.backups.map(x=>({...x})),checks:{...reportChecks},records:cache.count(),queue_pending:queue.pendingCount(),provider_calls:providerCalls};}
  async function close(){if(closed)return;closed=true;await scheduler?.stop();await stopServer();local?.close();store?.close();}
  try{await openResources();const bytes=Buffer.from('B2 synthetic attachment\n鲸鲸🐳');const id=digest(bytes);if(!attachments.manifest(actor).files.some(f=>f.id===id))await attachments.upload(actor,Readable.from([bytes]),{expectedSha256:id,filename:'b2-synthetic.txt',mime:'text/plain',epoch:store.epoch});return {warmup,cycle,checkpoint,prepareInterrupted,recover,close,undoBoundary,stats:()=>({records:cache.count(),messages:store.db.prepare('SELECT count(*) AS n FROM chat_messages').get().n,memories:store.db.prepare("SELECT count(*) AS n FROM memory_entities WHERE kind='memory'").get().n,socketFaults:{...socketFaults},lastCycle:state.lastCycle})};}catch(error){try{await close();}catch{}throw error;}
}
