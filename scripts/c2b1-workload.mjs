/** Headless synthetic workload. Imports production storage/runtime, never Electron or credentials. */
import assert from 'node:assert/strict';
import {existsSync, mkdirSync, lstatSync, realpathSync, readFileSync, readdirSync, rmSync} from 'node:fs';
import {resolve, join, relative, sep, isAbsolute} from 'node:path';
import {createHash} from 'node:crypto';
import {Readable} from 'node:stream';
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
const sorted = rows => rows.toSorted((a,b)=>a.id.localeCompare(b.id));
const provider = {id:'b1_fixture',name:'B1 in-process synthetic provider',configured:true,capabilities:{text:true,tools:false,attachments:false}};
async function until(fn, label, timeout=10000) {const start=performance.now();for(;;){const value=fn();if(value)return value;if(performance.now()-start>timeout)throw Error('B1_TIMEOUT_'+label);await delay(10);}}
function inspectTree(path) {const s=lstatSync(path);if(s.isSymbolicLink())throw Error('B1_SYMLINK_REJECTED');if(s.isDirectory())for(const entry of readdirSync(path))inspectTree(join(path,entry));else if(!s.isFile())throw Error('B1_SPECIAL_FILE_REJECTED');}
function under(root,path) {const rel=relative(root,resolve(path));if(!rel||isAbsolute(rel)||rel==='..'||rel.startsWith('..'+sep))throw Error('B1_OUTSIDE_WORKLOAD');return resolve(path);}

/** Root must already be a fresh, supervisor-owned run directory. No personal path defaults. */
export async function createWorkload({root,runId,backupEvery=10}={}) {
  if(typeof root!=='string'||!isAbsolute(root)||typeof runId!=='string'||!(/^[a-zA-Z0-9_-]{1,80}$/).test(runId)||!Number.isInteger(backupEvery)||backupEvery<1)throw Error('B1_INVALID_OPTIONS');
  if(!lstatSync(root).isDirectory()||lstatSync(root).isSymbolicLink())throw Error('B1_INVALID_ROOT');root=realpathSync(root);
  const directory=under(root,join(root,'workload'));
  if(existsSync(directory))inspectTree(directory);else mkdirSync(directory,{mode:0o700});
  const storage=new AtomicJsonStorage(join(directory,'checkpoint.json'));
  let state=await storage.load(),store,local,queue,cache,server,scheduler,actor,attachments,origin,offline=false,closed=false,providerCalls=0,syncCompleted=0;
  if(state&&(state.kind!=='jingjing-b1-synthetic'||state.runId!==runId))throw Error('B1_WORKLOAD_BINDING_MISMATCH');
  if(!state&&readdirSync(directory).length)throw Error('B1_WORKLOAD_DIRECTORY_NOT_EMPTY');
  const reportChecks={};
  const safeRemove=path=>{under(directory,path);inspectTree(path);rmSync(path,{recursive:true,force:false});};
  const persist=()=>storage.save(state);
  const fields=record=>Object.fromEntries(Object.entries(record).filter(([key])=>!['id','version','deleted','updated_at'].includes(key)));
  const note=(index,suffix='')=>{const p=plainNotePayload({title:`合成记录 ${index}${suffix}`,text:`完整内容 第${index}轮 🐳\n`+'中文颜色正文 '.repeat(40)});p.content.blocks[0].runs[0].marks={...p.content.blocks[0].runs[0].marks,bold:true,color:'#3366cc'};return p;};
  const command=(index,tag,payload=note(index))=>({epoch:store.epoch,command_id:`b1-${tag}-${index}`,entity_id:`b1-${tag}-${index}`,base_version:0,action:'create',payload});
  const responseHash=()=>digest({records:sorted(store.db.prepare('SELECT * FROM records').all().map(r=>store.publicRecord(r))),messages:store.db.prepare('SELECT * FROM chat_messages ORDER BY id').all(),memories:store.memory.all('memory').sort((a,b)=>a.id.localeCompare(b.id))});
  async function api(path,body,{allowOffline=false}={}) {
    if(offline&&!allowOffline)throw Object.assign(Error('SYNTHETIC_TRANSPORT_OFFLINE'),{code:'SYNTHETIC_TRANSPORT_OFFLINE'});
    // Construct URLs only from our ephemeral loopback listener and a fixed local path.
    assert(path.startsWith('/v1/')&&!path.includes('://'));
    const r=await fetch(origin+path,{method:body===undefined?'GET':'POST',headers:{Authorization:'Bearer '+state.device.token,'X-Jingjing-Protocol':'4','Content-Type':'application/json',Connection:'close'},body:body===undefined?undefined:JSON.stringify(body),signal:AbortSignal.timeout(5000)});
    const value=await r.json();if(!r.ok)throw Object.assign(Error(value.error??'B1_HTTP_ERROR'),{code:value.error,status:r.status});return value;
  }
  async function startServer() {
    const providers={catalog:()=>[provider],async *stream(input){providerCalls++;const source=input.messages.at(-1)?.text??'';yield {type:'delta',text:input.purpose==='memory_extract'?JSON.stringify({facts:[{fact_key:'preference.b1_fixture_'+digest(source).slice(0,12),kind:'preference',value:'喜欢在晚上复习图形学',start:0,end:Array.from(source).length}]}):'已收到这条合成聊天。'};yield {type:'done',usage:{input_tokens:1,output_tokens:1}};}};
    server=createServer(store,{attachments,logger:()=>{},chatProviders:providers,voiceProviders:{catalog:()=>({providers:[],configuration_error:null})},agentSources:{async readUrl(){throw Error('B1_EXTERNAL_SOURCE_DISABLED');}},chatOptions:{memoryOptions:{automatic:true},flushMs:10}});
    await new Promise((ok,bad)=>{server.once('error',bad);server.listen(0,'127.0.0.1',()=>{server.off('error',bad);ok();});});
    origin='http://127.0.0.1:'+server.address().port;
  }
  async function stopServer() {if(!server)return;server.chatRuntime.close();server.voiceRuntime.close();server.closeAllConnections();await new Promise(r=>server.close(r));await Promise.allSettled([...server.chatRuntime.running.values()].map(r=>r.promise));server=null;}
  async function openResources() {
    store=new Store(join(directory,'server.sqlite'));attachments=new Attachments(store,{directory:join(directory,'attachments')});
    if(!state){state={kind:'jingjing-b1-synthetic',runId,lastCycle:0,epoch:store.epoch,device:store.issueDevice('B1 synthetic owner'),pending:null,backups:[],recoveryCount:0,expectedDigest:null};await persist();}
    assert.equal(store.epoch,state.epoch);actor=store.authenticate(state.device.token);
    local=await LocalDatabase.open({directory:join(directory,'desktop')});
    queue=await OfflineQueue.open({storage:local.adapter('queue')});cache=await ServerCache.open({storage:local.adapter('cache')});
    await startServer();
  }
  async function sync() {
    const push=await queue.flush(body=>api('/v1/sync/push',body));
    if(push.retry_pending)throw Object.assign(Error('SYNTHETIC_TRANSPORT_OFFLINE'),{code:'SYNTHETIC_TRANSPORT_OFFLINE'});
    const pull=await cache.pull(({epoch,cursor,limit})=>api(`/v1/sync/pull?cursor=${cursor}&limit=${limit}${epoch?'&epoch='+epoch:''}`),{maxPages:10000});
    assert.equal(pull.has_more,false);syncCompleted++;return push;
  }
  async function autoDrain() {
    const before=syncCompleted;scheduler??=new AutoSync({sync,interval:100});scheduler.start();
    await until(()=>syncCompleted>before&&queue.list().every(r=>r.state==='acked')&&!scheduler.running&&scheduler.state.failures===0,'automatic_sync');
    await scheduler.stop();
  }
  async function chat(index) {
    const conversation_id='b1-chat-'+index,text='我喜欢在晚上复习图形学，合成轮次 '+index;
    await api('/v1/chat/conversations',{epoch:store.epoch,request_id:'create-'+conversation_id,conversation_id,title:'合成聊天'});
    const body={epoch:store.epoch,request_id:'send-'+conversation_id,message_id:'b1-message-'+index,run_id:'b1-run-'+index,provider_id:provider.id,text,attachments:[]};
    const sent=await api(`/v1/chat/conversations/${conversation_id}/messages`,body);
    assert.deepEqual(await api(`/v1/chat/conversations/${conversation_id}/messages`,body),sent);
    await until(()=>store.chat.raw('run',body.run_id)?.status==='completed','chat');
    const task=await until(()=>store.memory.all('task').find(t=>t.message_id===body.message_id&&t.status==='completed'),'memory');
    assert.equal(store.chat.raw('message',body.message_id).text,text);
    assert(store.memory.all('memory').some(m=>m.sources.some(s=>s.message_id===body.message_id)));
    return {message:body.message_id,run:body.run_id,task:task.id};
  }
  async function verifyBackup(index) {
    await scheduler?.stop();await until(()=>server.chatRuntime.running.size===0&&!server.chatRuntime.memoryRuntime.running,'backup_quiescent');
    const name='backup-'+index,path=under(directory,join(directory,name)),restore=under(directory,join(directory,'restore-'+index));
    const before={records:sorted(store.db.prepare('SELECT * FROM records').all().map(r=>store.publicRecord(r))),messages:store.db.prepare('SELECT * FROM chat_messages ORDER BY id').all(),memories:store.memory.all('memory').sort((a,b)=>a.id.localeCompare(b.id)),commands:store.db.prepare('SELECT * FROM commands ORDER BY id').all()};
    const manifest=backupBundle(store,actor,attachments,path),result=restoreBundle(path,restore),reopened=new Store(join(restore,'jingjing.sqlite'));
    try{assert.notEqual(result.epoch,store.epoch);assert.throws(()=>reopened.authenticate(state.device.token));assert.deepEqual(sorted(reopened.db.prepare('SELECT * FROM records').all().map(r=>reopened.publicRecord(r))),before.records);assert.deepEqual(reopened.db.prepare('SELECT * FROM chat_messages ORDER BY id').all(),before.messages);assert.deepEqual(reopened.memory.all('memory').sort((a,b)=>a.id.localeCompare(b.id)),before.memories);assert.deepEqual(reopened.db.prepare('SELECT * FROM commands ORDER BY id').all(),before.commands);for(const f of manifest.attachments.files)assert.equal(digest(readFileSync(join(restore,'attachments','objects',f.id))),f.id);assert.equal(reopened.db.prepare('PRAGMA integrity_check').get().integrity_check,'ok');}finally{reopened.close();}
    state.backups.push({index,name,restore:'restore-'+index,files:manifest.attachments.files.length,digest:digest(before)});
    while(state.backups.length>2){const old=state.backups.shift();safeRemove(join(directory,old.name));safeRemove(join(directory,old.restore));}
    return {backup:name,records:before.records.length,attachments:manifest.attachments.files.length};
  }
  async function undoBoundary() {
    let now=1000;const boundary=new Store(':memory:',{clock:()=>now});try{const a=boundary.authenticate(boundary.issueDevice('synthetic-clock-owner').token);for(const id of ['before','exact','after'])boundary.manual(a,{epoch:boundary.epoch,command_id:id,entity_id:id,base_version:0,action:'create',payload:note(0,id)});now+=72*3600000-1;assert.equal(boundary.undo(a,'before',{epoch:boundary.epoch,command_id:'undo-before'}).status,'undone');now++;assert.equal(boundary.undo(a,'exact',{epoch:boundary.epoch,command_id:'undo-exact'}).status,'undone');now++;assert.throws(()=>boundary.undo(a,'after',{epoch:boundary.epoch,command_id:'undo-after'}),{code:'UNDO_EXPIRED'});assert.equal(boundary.record('after').version,1);return {before_ms:72*3600000-1,exact_ms:72*3600000,after_ms:72*3600000+1,clock:'injected-not-wall-time'};}finally{boundary.close();}
  }
  async function cycle(index) {
    assert(!closed&&!state.pending);assert.equal(index,state.lastCycle+1);const started=performance.now(),checks={};
    const cmd=command(index,'sync');await queue.enqueue(cmd);offline=true;
    scheduler=new AutoSync({sync,interval:100});scheduler.start();await until(()=>scheduler.state.failures>0&&!scheduler.running,'offline_observed');
    assert.deepEqual(queue.list().find(r=>r.command.command_id===cmd.command_id).command,cmd);assert.equal(store.record(cmd.entity_id),null);checks.offline_original_command_preserved=true;
    offline=false;scheduler.trigger('network');await until(()=>queue.list().find(r=>r.command.command_id===cmd.command_id)?.state==='acked'&&!scheduler.running,'network_reconnected');await scheduler.stop();
    assert.deepEqual(fields(cache.get(cmd.entity_id)),cmd.payload);assert.equal(store.record(cmd.entity_id).version,1);checks.automatic_reconnect_sqlite_payload=true;
    for(const decision of ['confirm','cancel']){const id=`b1-${decision}-${index}`,p=await api('/v1/proposals',{epoch:store.epoch,request_id:id,mutations:[{entity_id:id,base_version:0,action:'create',payload:note(index,decision)}]});assert.equal(store.record(id),null);const body={epoch:store.epoch,command_id:id,decision},receipt=await api(`/v1/proposals/${p.id}/decision`,body);assert.deepEqual(await api(`/v1/proposals/${p.id}/decision`,body),receipt);assert.equal(receipt.status,decision==='confirm'?'completed':'cancelled');assert.equal(store.record(id)?.version??null,decision==='confirm'?1:null);}checks.confirm_cancel_and_replay=true;
    const chatResult=await chat(index);checks.chat_and_automatic_memory=true;
    await autoDrain();assert.deepEqual(sorted(cache.list({includeDeleted:true})),sorted(store.db.prepare('SELECT * FROM records').all().map(r=>store.publicRecord(r))));checks.complete_cache_server_match=true;
    let backup=null;if(index===1||index%backupEvery===0){backup=await verifyBackup(index);checks.backup_restore_full_payload_and_old_identity_rejected=true;}
    if(index===1){await undoBoundary();checks.undo_72h_injected_boundary=true;}
    state.lastCycle=index;state.expectedDigest=responseHash();await persist();Object.assign(reportChecks,checks);
    return {index,checks,latency_ms:performance.now()-started,chat:chatResult,backup,records:cache.count(),queue_pending:queue.list().filter(r=>r.state!=='acked').length,provider_calls:providerCalls};
  }
  async function prepareInterrupted(index) {
    assert(!state.pending);assert.equal(index,state.lastCycle+1);await scheduler?.stop();
    const cmd=command(index,'interrupted');await queue.enqueue(cmd);
    state.pending={index,command:cmd,command_sha256:digest(cmd),chat_id:'b1-interrupted-chat-'+index,run_id:'b1-interrupted-run-'+index,message_id:'b1-interrupted-message-'+index,task_id:null,committed:false};await persist();
    const result=await queue.flush(async body=>{await api('/v1/sync/push',body);throw Error('SYNTHETIC_POST_COMMIT_REPLY_LOSS');});assert.equal(result.retry_pending,1);assert.equal(store.record(cmd.entity_id).version,1);
    const p=state.pending;store.chat.create(actor,{epoch:store.epoch,request_id:p.chat_id,conversation_id:p.chat_id,title:'中断合成聊天'});const sent=store.chat.send(actor,p.chat_id,{epoch:store.epoch,request_id:p.message_id,message_id:p.message_id,run_id:p.run_id,provider_id:provider.id,text:'这是一条仅用于强杀恢复的合成消息',attachments:[]},{provider});store.chat.started(sent.run_id);store.chat.delta(sent.run_id,'已经持久化的部分回复');p.task_id=store.tx(()=>store.memory.enqueue(p.message_id,provider.id));store.memory.startTask(actor,p.task_id);
    p.committed=true;p.message=store.chat.raw('message',p.message_id);p.assistant=store.chat.raw('message',store.chat.raw('run',p.run_id).assistant_message_id);await persist();
    return {pending:true,index,command_id:cmd.command_id,command_sha256:p.command_sha256,queue_state:queue.list().find(r=>r.command.command_id===cmd.command_id).state,server_version:1,chat_run:p.run_id,memory_task:p.task_id};
  }
  async function recover() {
    const checks={};if(state.pending){const p=state.pending;assert(p.committed,'Interruption fixture incomplete; preserve evidence and fail');const queued=queue.list().find(r=>r.command.command_id===p.command.command_id);assert(queued);assert.deepEqual(queued.command,p.command);assert.equal(digest(queued.command),p.command_sha256);assert.equal(store.record(p.command.entity_id).version,1);assert.equal(store.chat.raw('run',p.run_id).status,'interrupted');assert.equal(store.memory.raw(p.task_id).status,'interrupted');assert.deepEqual(store.chat.raw('message',p.message_id),p.message);assert.equal(store.chat.raw('message',p.assistant.id).text,p.assistant.text);assert.equal(providerCalls,0);await autoDrain();assert.equal(store.record(p.command.entity_id).version,1);assert.equal(queue.list().find(r=>r.command.command_id===p.command.command_id).state,'acked');assert.deepEqual(fields(cache.get(p.command.entity_id)),p.command.payload);state.lastCycle=p.index;state.pending=null;state.recoveryCount++;state.expectedDigest=responseHash();await persist();Object.assign(checks,{crash_original_command_and_payload:true,post_commit_reply_loss_exactly_once:true,chat_partial_preserved_and_interrupted:true,memory_task_interrupted_without_model_retry:true});}
    else if(state.expectedDigest){assert.equal(responseHash(),state.expectedDigest);checks.records_chat_memory_reopen_digest=true;}
    await sync();Object.assign(reportChecks,checks);return {lastCycle:state.lastCycle,recoveryCount:state.recoveryCount,checks,records:cache.count(),pending:queue.list().filter(r=>r.state!=='acked').length};
  }
  async function checkpoint(){await persist();return {runId,lastCycle:state.lastCycle,recoveryCount:state.recoveryCount,pending:Boolean(state.pending),backups:state.backups.map(x=>({...x})),checks:{...reportChecks},records:cache.count(),queue_pending:queue.list().filter(r=>r.state!=='acked').length,provider_calls:providerCalls};}
  async function close(){if(closed)return;closed=true;await scheduler?.stop();await stopServer();local?.close();store?.close();}
  try{await openResources();const bytes=Buffer.from('B1 synthetic attachment\n鲸鲸🐳');const id=digest(bytes);if(!attachments.manifest(actor).files.some(f=>f.id===id))await attachments.upload(actor,Readable.from([bytes]),{expectedSha256:id,filename:'b1-synthetic.txt',mime:'text/plain',epoch:store.epoch});return {cycle,checkpoint,prepareInterrupted,recover,close,undoBoundary};}catch(error){try{await close();}catch{}throw error;}
}
