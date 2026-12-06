import test from 'node:test';
import assert from 'node:assert/strict';
import {EventEmitter} from 'node:events';
import {PassThrough,Writable} from 'node:stream';
import {mkdtemp} from 'node:fs/promises';
import {tmpdir} from 'node:os';
import {join} from 'node:path';
import {CodexProvider,CODEX_VERSION,DISABLED_FEATURES,initializeCodexHome} from '../providers/codex.mjs';

const collect=async iterable=>{const out=[];for await(const part of iterable)out.push(part);return out;};
const input={messages:[{role:'user',text:'你好',attachments:[{filename:'private.pdf',id:'private-hash'}]}]};
async function fixture({mode='success',env={},timeout=1000,cliVersion,dynamic}={}) {
  const home=await mkdtemp(join(tmpdir(),'jj-codex-rpc-'));initializeCodexHome(home);const calls=[];let child,spawnArgs;
  const spawnImpl=(...args)=>{
    spawnArgs=args;child=new EventEmitter();child.exitCode=null;child.stdout=new PassThrough();child.stderr=new PassThrough();child.killed=false;child.kill=()=>{child.killed=true;child.exitCode=0;queueMicrotask(()=>child.emit('exit',0));};
    const emit=value=>{if(!child.killed)child.stdout.write(JSON.stringify(value)+'\n');};
    const event=(method,params)=>emit({method,params:{threadId:'thread1',...params}});
    child.stdin=new Writable({write(chunk,encoding,callback){for(const line of chunk.toString().trim().split('\n')){const call=JSON.parse(line);calls.push(call);queueMicrotask(()=>{
      if(call.id==null||!call.method)return;
      const response=result=>emit({id:call.id,result});
      switch(call.method){
        case 'initialize':response({userAgent:'codex-cli '+(cliVersion??(mode==='version'?'999.0.0':CODEX_VERSION))});break;
        case 'config/read':response({config:{approval_policy:mode==='approval'?'on-request':'never',sandbox_mode:'read-only',web_search:'disabled',features:{...Object.fromEntries(DISABLED_FEATURES.map(x=>[x,false])),skip_host_skill_discovery:true,...(mode==='shell'?{shell_tool:true}:{})},...(mode==='mcp'?{mcp_servers:{unsafe:{command:'secret'}}}:{})}});break;
        case 'account/read':response({account:mode==='unauthenticated'?null:{type:'chatgpt',email:'do-not-expose@example.invalid'}});break;
        case 'thread/start':response({thread:{id:'thread1'}});break;
        case 'turn/start':{
          response({turn:{id:'turn1',status:'inProgress'}});
          if(mode==='stall')break;
          if(dynamic){event('item/started',{item:{id:'dynamic1',type:'dynamicToolCall'}});emit({id:'dynamic-request1',method:'item/tool/call',params:{threadId:'thread1',turnId:'turn1',callId:'call1',tool:'read_record',arguments:{id:'record1'},...dynamic}});break;}
          if(mode==='approval-request'){emit({id:'server1',method:'item/commandExecution/requestApproval',params:{secret:'never-expose'}});break;}
          if(mode==='tool-completed'){event('item/completed',{item:{id:'tool1',type:'commandExecution'}});break;}
          event('item/started',{item:{id:'message1',type:'agentMessage'}});
          event('item/reasoning/textDelta',{itemId:'reason1',delta:'private reasoning must not be shown'});
          event('item/agentMessage/delta',{itemId:'message1',delta:'鲸'});
          if(mode==='exit'){queueMicrotask(()=>child.emit('exit',2));break;}
          if(mode==='malformed'){child.stdout.write('{bad}\n');break;}
          event('item/agentMessage/delta',{itemId:'message1',delta:'鲸'});
          event('item/completed',{item:{id:'message1',type:'agentMessage',text:mode==='mismatch'?'changed':'鲸鲸你好'}});
          event('thread/tokenUsage/updated',{tokenUsage:{last:{inputTokens:5,outputTokens:3,totalTokens:8,secret:'not public'}}});
          event('turn/completed',{turn:{id:'turn1',status:mode==='interrupted'?'interrupted':'completed'}});break;
        }
        default:emit({id:call.id,error:{message:'unhandled secret'}});
      }
    });}callback();}});return child;
  };
  const provider=new CodexProvider({executable:join(home,'codex.exe'),home,timeout_ms:timeout},{spawnImpl,env:{PATH:'testpath',OPENAI_API_KEY:'must-not-inherit',...env}});
  return {provider,calls,get child(){return child;},get spawnArgs(){return spawnArgs;},home};
}
test('Codex text adapter uses one isolated child, ephemeral zero-environment turns and public text only',async()=>{
  const f=await fixture();const parts=await collect(f.provider.stream(input));assert.equal(parts.filter(x=>x.type==='delta').map(x=>x.text).join(''),'鲸鲸你好');assert.deepEqual(parts.at(-1),{type:'done',usage:{input_tokens:5,output_tokens:3,total_tokens:8}});assert.equal(f.child.killed,true);
  assert.equal(f.spawnArgs[2].shell,false);assert.equal(f.spawnArgs[2].windowsHide,true);assert.equal(f.spawnArgs[2].env.OPENAI_API_KEY,undefined);assert.equal(f.spawnArgs[2].env.CODEX_HOME,f.home);
  assert.deepEqual(f.calls.map(c=>c.method),['initialize','initialized','config/read','account/read','thread/start','turn/start']);
  const thread=f.calls.find(c=>c.method==='thread/start').params,turn=f.calls.find(c=>c.method==='turn/start').params;
  assert.equal(thread.ephemeral,true);assert.deepEqual(thread.environments,[]);assert.deepEqual(thread.dynamicTools,[]);assert.deepEqual(thread.selectedCapabilityRoots,[]);assert.deepEqual(turn.environments,[]);
  assert(!JSON.stringify(f.calls).includes('private.pdf'));assert(!JSON.stringify(f.calls).includes('private-hash'));assert(!JSON.stringify(parts).includes('reasoning'));
});

test('Codex plain chat and extraction accept server instructions with zero native capabilities',async()=>{
 for(const instructions of ['称呼狗修金，当前有效事实来自服务端。','只输出抽取JSON，不使用角色语气。']){
  const f=await fixture();await collect(f.provider.stream({...input,tools:[],system_instructions:instructions}));const thread=f.calls.find(c=>c.method==='thread/start').params;
  assert(thread.baseInstructions.includes(instructions));assert(thread.baseInstructions.includes('没有工具'));assert.deepEqual(thread.dynamicTools,[]);assert.deepEqual(thread.environments,[]);assert(f.child.killed);
 }
});
test('Codex rejects malformed instruction envelopes before child creation',async()=>{
 const f=await fixture();for(const system_instructions of [null,{},'x'.repeat(65537),'x\0y','\ud800'])await assert.rejects(collect(f.provider.stream({...input,system_instructions})),{code:'PROVIDER_PROTOCOL_ERROR'});assert.equal(f.child,undefined);assert.equal(f.calls.length,0);
});
for(const [mode,code] of [['version','PROVIDER_CLI_VERSION_UNSUPPORTED'],['approval','PROVIDER_CONFIG_REVIEW_REQUIRED'],['shell','PROVIDER_CONFIG_REVIEW_REQUIRED'],['mcp','PROVIDER_CONFIG_REVIEW_REQUIRED'],['unauthenticated','PROVIDER_AUTH_REQUIRED'],['approval-request','PROVIDER_TOOLS_UNSUPPORTED'],['tool-completed','PROVIDER_TOOLS_UNSUPPORTED'],['mismatch','PROVIDER_PROTOCOL_ERROR'],['malformed','PROVIDER_PROTOCOL_ERROR'],['exit','PROVIDER_STREAM_INTERRUPTED'],['interrupted','PROVIDER_STREAM_INTERRUPTED']])test('Codex '+mode+' cannot complete, leak details or leave owned child running',async()=>{
  const f=await fixture({mode}),parts=[];await assert.rejects(async()=>{for await(const part of f.provider.stream(input))parts.push(part);},error=>error.code===code&&!error.message.includes('secret'));
  assert.equal(f.child.killed,true);assert(!parts.some(p=>p.type==='done'));
});
test('Codex cancellation and timeout both kill owned children without retry',async()=>{
  for(const cancel of [true,false]){const f=await fixture({mode:'stall'}),controller=new AbortController(),keepAlive=setTimeout(()=>{},2000);try{const work=collect(f.provider.stream({...input,signal:controller.signal}));if(cancel)setTimeout(()=>controller.abort(),20);await assert.rejects(work,{code:cancel?'PROVIDER_CANCELLED':'PROVIDER_TIMEOUT'});assert.equal(f.child.killed,true);assert.equal(f.calls.filter(c=>c.method==='turn/start').length,1);}finally{clearTimeout(keepAlive);}}
});
test('Codex probe reports auth scope without generation, email, token or private home',async()=>{
  const f=await fixture({mode:'unauthenticated'});const result=await f.provider.probe();assert.equal(result.code,'PROVIDER_AUTH_REQUIRED');assert.equal(result.scope,'local_cli_handshake_and_auth_only_no_generation');assert(!f.calls.some(c=>c.method==='turn/start'));assert(!JSON.stringify(result).includes(f.home));assert.equal(f.child.killed,true);
});
test('Codex version pin rejects adjacent, prefixed and prerelease semver values',async()=>{
  for(const cliVersion of ['0.163.01','10.163.0','0.163.0-preview','0.163.0+changed']){const f=await fixture({cliVersion});await assert.rejects(collect(f.provider.stream(input)),{code:'PROVIDER_CLI_VERSION_UNSUPPORTED'});assert.equal(f.child.killed,true);assert(!f.calls.some(c=>c.method==='thread/start'));}
});

const agentTools=[{name:'read_record',description:'Read',input_schema:{type:'object',properties:{id:{type:'string'}}}}];
test('Codex dynamic request ends a round without executing tools or replying to native RPC',async()=>{
  const f=await fixture({dynamic:{}}),out=await collect(f.provider.stream({...input,tools:agentTools}));assert.deepEqual(out,[{type:'tool_call',id:'call1',name:'read_record',arguments:{id:'record1'}},{type:'done',usage:null}]);assert(f.child.killed);assert(!f.calls.some(c=>c.id==='dynamic-request1'));
  const params=f.calls.find(c=>c.method==='thread/start').params;assert.deepEqual(params.environments,[]);assert.deepEqual(params.dynamicTools,[{type:'function',name:'read_record',description:'Read',inputSchema:agentTools[0].input_schema}]);assert(!params.dynamicTools.some(t=>t.name==='shell'));
});
for(const [label,dynamic,code] of [['unknown tool',{tool:'shell'},'PROVIDER_TOOL_REJECTED'],['array arguments',{arguments:[]},'PROVIDER_TOOL_ARGUMENTS_INVALID'],['wrong turn',{turnId:'wrong'},'PROVIDER_PROTOCOL_ERROR'],['namespace',{namespace:'native'},'PROVIDER_PROTOCOL_ERROR']])test('Codex rejects dynamic '+label,async()=>{const f=await fixture({dynamic});await assert.rejects(collect(f.provider.stream({...input,tools:agentTools})),{code});assert(f.child.killed);});
test('Codex Agent context includes actual previous observation and still rejects shell approval',async()=>{const f=await fixture({mode:'approval-request'});await assert.rejects(collect(f.provider.stream({...input,tools:agentTools,messages:[{role:'tool',tool_call_id:'call1',text:'{"status":"pending"}',attachments:[]}]})),{code:'PROVIDER_TOOLS_UNSUPPORTED'});const turn=f.calls.find(c=>c.method==='turn/start');assert(turn.params.input[0].text.includes('pending'));assert(f.child.killed);});
