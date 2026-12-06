/** Real local HTTP upstream + production provider adapter + chat HTTP + SQLite/restore. */
import assert from 'node:assert/strict';
import {createServer as httpServer} from 'node:http';
import {mkdtemp,mkdir,readFile,writeFile,readdir} from 'node:fs/promises';
import {join,resolve} from 'node:path';
import {fileURLToPath} from 'node:url';
import {randomUUID,createHash} from 'node:crypto';
import {setTimeout as delay} from 'node:timers/promises';
import {Store} from '../foundation/store.mjs';
import {Attachments} from '../foundation/attachments.mjs';
import {createServer} from '../foundation/server.mjs';
import {createProviderRegistry} from '../foundation/providers/index.mjs';
import {backupBundle,restoreBundle} from '../foundation/bundle.mjs';

const root=fileURLToPath(new URL('../',import.meta.url)),version=JSON.parse(await readFile(join(root,'foundation/package.json'),'utf8')).version,runId=randomUUID();
const privateRoot=join(root,'foundation/evidence/private');await mkdir(privateRoot,{recursive:true});const dir=await mkdtemp(join(privateRoot,'chat-http-'));
async function hashes(directory=join(root,'foundation'),prefix='foundation/') {const out={};for(const e of await readdir(directory,{withFileTypes:true})){if(['data','evidence','node_modules'].includes(e.name))continue;const p=join(directory,e.name),name=prefix+e.name;if(e.isDirectory())Object.assign(out,await hashes(p,name+'/'));else if(/\.(mjs|json|py|sha256)$/.test(e.name))out[name]=createHash('sha256').update(await readFile(p)).digest('hex');}if(prefix==='foundation/')out['scripts/verify-chat-regression.mjs']=createHash('sha256').update(await readFile(fileURLToPath(import.meta.url))).digest('hex');return out;}
const sourceSha=await hashes(),key='synthetic-server-only-'+randomUUID(),checks={},upstreamCalls=[],upstreamClosed=new Set();
const sse=value=>'data: '+(typeof value==='string'?value:JSON.stringify(value))+'\n\n';
const part=text=>sse({choices:[{index:0,delta:{content:text},finish_reason:null}]});
const upstream=httpServer(async(req,res)=>{
  try{
    assert.equal(req.headers.authorization,'Bearer '+key);
    if(req.url==='/v1/models'){res.writeHead(200,{'Content-Type':'application/json'});res.end(JSON.stringify({data:[{id:'integration-model'}],secret:key}));return;}
    assert.equal(req.url,'/v1/chat/completions');let body='';for await(const chunk of req)body+=chunk;const input=JSON.parse(body),text=input.messages.at(-1).content;upstreamCalls.push(text);res.once('close',()=>upstreamClosed.add(text));
    res.writeHead(200,{'Content-Type':'text/event-stream'});res.write(part('已落盘的前半句 🐳'));
    if(text==='restart'||text==='cancel'){await new Promise(r=>{const timer=setTimeout(r,30000);res.once('close',()=>{clearTimeout(timer);r();});});if(res.destroyed)return;}
    await delay(200);if(text==='EOF'){res.end();return;}
    res.write(part('\n回复完成。'));res.write(sse({choices:[{index:0,delta:{},finish_reason:'stop'}]}));res.write(sse({choices:[],usage:{prompt_tokens:7,completion_tokens:9,total_tokens:16,private:key}}));res.end(sse('[DONE]'));
  }catch{res.destroy();}
});
await new Promise(r=>upstream.listen(0,'127.0.0.1',r));
const registry=createProviderRegistry({config:{version:1,providers:[{id:'api',name:'明确合成的HTTP服务',kind:'openai_chat',enable_tools:false,base_url:`http://127.0.0.1:${upstream.address().port}/v1`,model:'integration-model',api_key_env:'INTEGRATION_KEY',include_usage:true,timeout_ms:60000}]},env:{INTEGRATION_KEY:key}});
let store=new Store(join(dir,'database.sqlite')),attachments=new Attachments(store,{directory:join(dir,'attachments')}),device=store.issueDevice('integration'),actor=store.authenticate(device.token),server,origin,failure;
async function start(){server=createServer(store,{attachments,chatProviders:registry,chatOptions:{memoryOptions:{automatic:false}},logger:()=>{}});await new Promise(r=>server.listen(0,'127.0.0.1',r));origin=`http://127.0.0.1:${server.address().port}`;}
async function stop(){server.chatRuntime.close();server.closeAllConnections();await new Promise(r=>server.close(r));await Promise.allSettled([...server.chatRuntime.running.values()].map(r=>r.promise));}
async function api(path,body,token=device.token){const res=await fetch(origin+path,{method:body===undefined?'GET':'POST',headers:{Authorization:'Bearer '+token,'X-Jingjing-Protocol':'4','Content-Type':'application/json'},...(body===undefined?{}:{body:JSON.stringify(body)})});return {status:res.status,value:await res.json()};}
async function create(id){assert.equal((await api('/v1/chat/conversations',{epoch:store.epoch,request_id:'create-'+id,conversation_id:id,title:'集成测试'})).status,200);}
const sendInput=(id,text)=>({epoch:store.epoch,request_id:'send-'+id,message_id:'user-'+id,run_id:'run-'+id,provider_id:'api',text,attachments:[]});
async function waitRun(id,predicate){for(let i=0;i<300;i++){const run=store.chat.raw('run',id);if(run&&predicate(run))return run;await delay(20);}throw Error('run did not reach required state '+id);}
try{
  await start();const catalog=await api('/v1/chat/providers?epoch='+store.epoch);assert.equal(catalog.status,200);assert(!JSON.stringify(catalog).includes(key));assert(!JSON.stringify(catalog).includes('127.0.0.1'));checks.public_catalog_contains_no_secret_or_private_endpoint=true;
  const probe=await api('/v1/chat/providers/api/probe',{epoch:store.epoch,request_id:'probe'});assert.equal(probe.value.result.scope,'models_endpoint_only_no_generation');assert.equal(upstreamCalls.length,0);checks.probe_is_not_generation=true;
  await create('full');const input=sendInput('full','普通消息');const first=await api('/v1/chat/conversations/full/messages',input);assert.equal(first.status,200);
  const streamAbort=new AbortController();const stream=await fetch(origin+`/v1/chat/runs/run-full/stream?epoch=${store.epoch}`,{headers:{Authorization:'Bearer '+device.token,'X-Jingjing-Protocol':'4'},signal:streamAbort.signal});const reader=stream.body.getReader();assert.equal(stream.status,200);await reader.read();streamAbort.abort();await reader.cancel().catch(()=>{});
  const completed=await waitRun('run-full',r=>r.status==='completed');assert.equal(store.chat.raw('message',completed.assistant_message_id).text,'已落盘的前半句 🐳\n回复完成。');assert.deepEqual(completed.usage,{input_tokens:7,output_tokens:9,total_tokens:16});checks.sse_disconnect_does_not_cancel_and_full_reply_persists=true;
  assert.deepEqual(await api('/v1/chat/conversations/full/messages',input),first);assert.equal(upstreamCalls.length,1);checks.lost_receipt_replays_without_second_model_request=true;
  const events=await api(`/v1/chat/runs/run-full/events?epoch=${store.epoch}&cursor=1`);assert(events.value.events.every(e=>e.seq>1));assert.equal(events.value.events.at(-1).type,'completed');checks.durable_event_cursor_resumes_after_disconnect=true;
  await create('eof');await api('/v1/chat/conversations/eof/messages',sendInput('eof','EOF'));const interrupted=await waitRun('run-eof',r=>!['queued','running'].includes(r.status));assert.notEqual(interrupted.status,'completed');assert.equal(interrupted.error.code,'PROVIDER_STREAM_INTERRUPTED');assert.equal(store.chat.raw('message',interrupted.assistant_message_id).text,'已落盘的前半句 🐳');checks.upstream_eof_keeps_partial_and_does_not_claim_success=true;
  await create('cancel');await api('/v1/chat/conversations/cancel/messages',sendInput('cancel','cancel'));await waitRun('run-cancel',r=>r.last_event_seq>=2);await api('/v1/chat/runs/run-cancel/cancel',{epoch:store.epoch,request_id:'cancel'});const cancelled=store.chat.raw('run','run-cancel');assert.equal(cancelled.status,'cancelled');assert.equal(store.chat.raw('message',cancelled.assistant_message_id).text,'已落盘的前半句 🐳');assert.equal(store.chat.raw('message',cancelled.assistant_message_id).status,'cancelled');for(let i=0;i<100&&!upstreamClosed.has('cancel');i++)await delay(20);assert(upstreamClosed.has('cancel'),'Cancelled model connection remained open');checks.cancel_keeps_partial_and_stops_request=true;
  await create('restart');const oldInput=sendInput('restart','restart');await api('/v1/chat/conversations/restart/messages',oldInput);await waitRun('run-restart',r=>r.last_event_seq>=2);
  backupBundle(store,actor,attachments,join(dir,'bundle'));const originalEpoch=store.epoch,callCount=upstreamCalls.length;await stop();store.close();store=null;
  store=new Store(join(dir,'database.sqlite'));attachments=new Attachments(store,{directory:join(dir,'attachments')});actor=store.authenticate(device.token);await start();assert.equal(store.chat.raw('run','run-restart').status,'interrupted');assert.equal(store.epoch,originalEpoch);await delay(150);assert.equal(upstreamCalls.length,callCount);checks.server_restart_marks_interrupted_without_paid_retry=true;
  await stop();store.close();store=null;restoreBundle(join(dir,'bundle'),join(dir,'restored'));store=new Store(join(dir,'restored','jingjing.sqlite'));attachments=new Attachments(store,{directory:join(dir,'restored','attachments')});const oldDevice=device;device=store.issueDevice('restored-owner');actor=store.authenticate(device.token);await start();assert.notEqual(store.epoch,originalEpoch);assert.equal((await api('/v1/chat/providers?epoch='+store.epoch,undefined,oldDevice.token)).status,401);assert.notEqual((await api('/v1/chat/conversations/restart/messages',oldInput)).status,200);assert.equal(store.chat.raw('run','run-restart').status,'interrupted');assert.equal(upstreamCalls.length,callCount);checks.bundle_restore_retains_chat_revokes_old_device_and_fences_old_requests=true;
  assert.deepEqual(await hashes(),sourceSha);checks.runtime_sources_unchanged_during_test=true;
}catch(error){failure=error;}
finally{
  try{if(server?.listening)await stop();}catch(error){failure??=error;}
  try{store?.close();}catch(error){failure??=error;}
  try{upstream.closeAllConnections();await new Promise(r=>upstream.close(r));}catch(error){failure??=error;}
}
const report={version,run_id:runId,at:new Date().toISOString(),passed:!failure,error:failure?.message??null,checks,upstream_generation_requests:upstreamCalls.length,source_sha256:sourceSha,scope:'Actual local HTTP upstream plus production API provider and chat runtime, SQLite/SSE/backup/restore. Synthetic credentials/model; no real paid service or S23.',private_evidence:dir};
const output=join(root,'foundation/evidence',version);await mkdir(output,{recursive:true});await writeFile(join(output,'chat-integration-'+runId+'.json'),JSON.stringify(report,null,2)+'\n');if(!failure)await writeFile(join(output,'chat-integration.json'),JSON.stringify(report,null,2)+'\n');console.log(JSON.stringify(report));if(failure)process.exitCode=1;
