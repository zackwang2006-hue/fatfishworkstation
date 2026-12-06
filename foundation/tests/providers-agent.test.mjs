import test from 'node:test';
import assert from 'node:assert/strict';
import {OpenAIChatProvider} from '../providers/openai-chat.mjs';
import {createProviderRegistry} from '../providers/index.mjs';
const definitions=[{name:'read_record',description:'Read a record',input_schema:{type:'object',properties:{id:{type:'string'}},required:['id'],additionalProperties:false}}];
const frame=v=>'data: '+(typeof v==='string'?v:JSON.stringify(v))+'\n\n';
const choice=(delta,finish_reason=null)=>({choices:[{index:0,delta,finish_reason}]});
const chunk=(index,id,name,args)=>({index,...(id!==undefined?{id,type:'function'}:{}),function:{...(name!==undefined?{name}:{}),...(args!==undefined?{arguments:args}:{})}});
const finished=frame(choice({},'tool_calls'))+frame('[DONE]');
const collect=async it=>{const out=[];for await(const v of it)out.push(v);return out;};
const config={id:'api',name:'测试',kind:'openai_chat',base_url:'https://example.com/v1',model:'test',api_key_env:'TEST_KEY',timeout_ms:1000};
function adapter(body,onRequest=()=>{}){return new OpenAIChatProvider(config,{secret:()=> 'synthetic-secret',fetchImpl:async(u,o)=>{onRequest(JSON.parse(o.body));return new Response(body,{headers:{'Content-Type':'text/event-stream'}});}});}
const input={messages:[{role:'user',text:'读一下记录',attachments:[]}],tools:definitions};

test('API aggregates fragmented Unicode tool JSON and emits only after stop plus DONE',async()=>{
  const body=frame(choice({tool_calls:[chunk(0,'call1','read_','{"id":"鲸')]}))+frame(choice({tool_calls:[chunk(0,undefined,'record','鲸"}')]}))+finished;
  const bytes=Buffer.from(body),stream=new ReadableStream({start(c){for(const b of bytes)c.enqueue(Uint8Array.of(b));c.close();}});
  const out=await collect(adapter(stream).stream(input));assert.deepEqual(out,[{type:'tool_call',id:'call1',name:'read_record',arguments:{id:'鲸鲸'}},{type:'done',usage:null}]);
});
test('API forwards exact tool observations/history and reference metadata, never an invented attachment body',async()=>{
  let sent;await collect(adapter(frame(choice({content:'待确认'},'stop'))+frame('[DONE]'),b=>sent=b).stream({...input,messages:[...input.messages,{role:'assistant',text:'',tool_calls:[{id:'call1',name:'read_record',arguments:{id:'record'}}]},{role:'tool',tool_call_id:'call1',text:'{"status":"pending"}'},{role:'user',text:'查看',attachments:[{id:'hash',filename:'date.pdf',mime:'application/pdf',size:5,content:'DO_NOT_LEAK'}]}]}));
  assert.equal(sent.parallel_tool_calls,false);assert.equal(sent.tools[0].function.name,'read_record');assert.equal(sent.messages[2].tool_calls[0].function.arguments,'{"id":"record"}');assert.deepEqual(sent.messages[3],{role:'tool',tool_call_id:'call1',content:'{"status":"pending"}'});assert(sent.messages[4].content.includes('hash'));assert(!JSON.stringify(sent).includes('DO_NOT_LEAK'));assert(sent.messages[0].content.includes('pending'));
});
for(const [label,calls,tail,code] of [
  ['missing DONE',[chunk(0,'c','read_record','{}')],frame(choice({},'tool_calls')),'PROVIDER_STREAM_INTERRUPTED'],
  ['wrong finish',[chunk(0,'c','read_record','{}')],frame(choice({},'stop'))+frame('[DONE]'),'PROVIDER_PROTOCOL_ERROR'],
  ['invalid JSON',[chunk(0,'c','read_record','{')],finished,'PROVIDER_TOOL_ARGUMENTS_INVALID'],
  ['non-object',[chunk(0,'c','read_record','[]')],finished,'PROVIDER_TOOL_ARGUMENTS_INVALID'],
  ['unknown tool',[chunk(0,'c','execute_shell','{}')],finished,'PROVIDER_TOOL_REJECTED'],
  ['invalid ID',[chunk(0,'../bad','read_record','{}')],finished,'PROVIDER_TOOL_REJECTED'],
  ['sparse indices',[chunk(1,'c','read_record','{}')],finished,'PROVIDER_PROTOCOL_ERROR'],
  ['duplicate IDs',[chunk(0,'c','read_record','{}'),chunk(1,'c','read_record','{}')],finished,'PROVIDER_PROTOCOL_ERROR'],
  ['later bad JSON',[chunk(0,'c','read_record','{}'),chunk(1,'d','read_record','bad')],finished,'PROVIDER_TOOL_ARGUMENTS_INVALID'],
  ['argument bound',[chunk(0,'c','read_record',JSON.stringify({x:'x'.repeat(65536)}))],finished,'PROVIDER_TOOL_ARGUMENTS_INVALID'],
  ['call bound',[chunk(12,'c','read_record','{}')],finished,'PROVIDER_PROTOCOL_ERROR']
])test('API refuses '+label+' without publishing any partial tool',async()=>{const out=[];await assert.rejects(async()=>{for await(const v of adapter(frame(choice({tool_calls:calls}))+tail).stream(input))out.push(v);},{code});assert(!out.some(v=>v.type==='tool_call'||v.type==='done'));});
test('tool capability can be disabled for an incompatible provider and cannot be bypassed',async()=>{const registry=createProviderRegistry({config:{version:1,providers:[{...config,enable_tools:false}]},env:{TEST_KEY:'test'}});assert.equal(registry.catalog()[0].capabilities.tools,false);await assert.rejects(collect(registry.stream({...input,provider_id:'api'})),{code:'PROVIDER_TOOLS_UNSUPPORTED'});});
