import test from 'node:test';
import assert from 'node:assert/strict';
import {mkdtemp,writeFile,mkdir} from 'node:fs/promises';
import {tmpdir} from 'node:os';
import {join} from 'node:path';
import {createServer} from 'node:http';
import {createProviderRegistry,validateProviderConfig} from '../providers/index.mjs';
import {OpenAIChatProvider} from '../providers/openai-chat.mjs';
import {initializeCodexHome,checkCodexHome,codexEnvironment} from '../providers/codex.mjs';
import {sse,usage} from '../providers/common.mjs';

const secret='test-private-key-not-for-product';
const config={id:'api',name:'测试模型',kind:'openai_chat',base_url:'https://provider.invalid/v1',model:'test-model',api_key_env:'MODEL_TEST_SECRET',timeout_ms:1000};
const frame=value=>'data: '+(typeof value==='string'?value:JSON.stringify(value))+'\r\n\r\n';
const delta=(content,finish_reason=null)=>({choices:[{index:0,delta:{content},finish_reason}]});
const done=frame(delta('', 'stop'))+frame('[DONE]');
const collect=async iterable=>{const result=[];for await(const part of iterable)result.push(part);return result;};
const input={messages:[{role:'user',text:'你好',attachments:[]} ]};
function adapter(body,overrides={}) {return new OpenAIChatProvider(config,{secret:()=>secret,fetchImpl:async()=>new Response(body,{headers:{'Content-Type':'text/event-stream'}}),...overrides});}
function chunks(text,width=1){const bytes=Buffer.from(text);return new ReadableStream({start(controller){for(let i=0;i<bytes.length;i+=width)controller.enqueue(bytes.subarray(i,i+width));controller.close();}});}

test('provider config is empty by default and metadata never exposes keys, URL or home',async()=>{
  const dir=await mkdtemp(join(tmpdir(),'jj-providers-'));
  assert.deepEqual(createProviderRegistry({configPath:join(dir,'missing.json')}).catalog(),[]);
  const env={MODEL_TEST_SECRET:secret}, registry=createProviderRegistry({config:{version:1,providers:[config]},env});
  const publicData=JSON.stringify(registry.catalog());assert(!publicData.includes(secret));assert(!publicData.includes('provider.invalid'));assert(!publicData.includes('MODEL_TEST_SECRET'));
  assert.equal(registry.catalog()[0].configured,true);env.MODEL_TEST_SECRET='';assert.equal(registry.catalog()[0].configured,false);
  const probe=await registry.probe('missing');assert.equal(probe.code,'PROVIDER_NOT_FOUND');
});

test('plain API chats and extraction receive server instructions without enabling tools',async()=>{
 for(const instructions of ['固定称呼狗修金。当前有效记忆：用户喜欢蓝色。','仅抽取用户事实，输出JSON，不调用工具。']){
  let body;const p=adapter(null,{fetchImpl:async(url,options)=>{body=JSON.parse(options.body);return new Response(frame(delta('ok'))+done,{headers:{'Content-Type':'text/event-stream'}});}});
  await collect(p.stream({...input,tools:[],system_instructions:instructions}));assert(body.messages[0].content.includes(instructions));assert(body.messages[0].content.includes('没有工具'));assert.equal(body.tools,undefined);assert.equal(body.messages[1].role,'user');
 }
});
test('invalid trusted instruction envelopes are rejected before API network work',async()=>{
 let calls=0;const p=adapter(null,{fetchImpl:async()=>{calls++;throw Error('network should not run');}});
 for(const system_instructions of [null,{},'x'.repeat(65537),'bad\0value','\ud800'])await assert.rejects(collect(p.stream({...input,system_instructions})),{code:'PROVIDER_PROTOCOL_ERROR'});
 assert.equal(calls,0);
});
test('provider config rejects credentials in URLs, remote plaintext, inline secrets and ambiguous configs',()=>{
  for(const change of [{base_url:'http://example.org/v1'},{base_url:'https://user:password@example.org/v1'},{base_url:'https://example.org/v1?key=secret'},{base_url:'file:///secret'},{api_key:'inline'},{api_key_file:'relative'},{timeout_ms:1},{include_usage:'yes'},{max_completion_tokens:0},{kind:'unknown'},{id:'../x'}])assert.throws(()=>validateProviderConfig({version:1,providers:[{...config,...change}]}),{code:'PROVIDER_INVALID_CONFIG'});
  assert.throws(()=>validateProviderConfig({version:1,providers:[config,config]}),{code:'PROVIDER_INVALID_CONFIG'});
  for(const base_url of ['http://127.0.0.1:8080/v1','http://localhost/v1','http://[::1]/v1'])assert.equal(validateProviderConfig({version:1,providers:[{...config,base_url}]}).length,1);
});
test('server-local secret files can rotate without entering the public catalog',async()=>{
  const dir=await mkdtemp(join(tmpdir(),'jj-key-')),file=join(dir,'key');await writeFile(file,secret+'\n');let authorization;
  const {api_key_env,...rest}=config;const registry=createProviderRegistry({config:{version:1,providers:[{...rest,api_key_file:file}]},fetchImpl:async(url,options)=>{authorization=options.headers.Authorization;return Response.json({data:[{id:config.model}]});}});
  assert.equal((await registry.probe('api')).ok,true);assert.equal(authorization,'Bearer '+secret);
  await writeFile(file,'rotated');await registry.probe('api');assert.equal(authorization,'Bearer rotated');assert(!JSON.stringify(registry.catalog()).includes(file));
});
test('SSE parses split UTF-8, CRLF, comments, multiline and large valid multi-frame chunks',async()=>{
  const text=': hello\r\ndata: {"text":\r\ndata: "鲸鲸"}\r\n\r\n';
  assert.deepEqual(await collect(sse(chunks(text))),['{"text":\n"鲸鲸"}']);
  const many=frame('ok').repeat(60000);assert.equal((await collect(sse(chunks(many,many.length)))).length,60000);
});
test('SSE rejects corrupt UTF-8, unclosed frames and oversized frames',async()=>{
  await assert.rejects(collect(sse(chunks('data: x'))),{code:'PROVIDER_STREAM_INTERRUPTED'});
  await assert.rejects(collect(sse(chunks('data: '+ 'x'.repeat(100)),{maxFrameBytes:32})),{code:'PROVIDER_RESPONSE_TOO_LARGE'});
  await assert.rejects(collect(sse(new Response(Uint8Array.from([255])).body)),{code:'PROVIDER_PROTOCOL_ERROR'});
});
test('stream requires explicit stop plus DONE and returns safe usage; attachments are reference only',async()=>{
  let request;const output=await collect(adapter(chunks(frame(delta('鲸鲸'))+frame({choices:[],usage:{prompt_tokens:2,completion_tokens:3,total_tokens:5,secret}})+done),{fetchImpl:async(url,options)=>{request={url,options};return new Response(chunks(frame(delta('鲸鲸'))+frame({choices:[],usage:{prompt_tokens:2,completion_tokens:3,total_tokens:5,secret}})+done),{headers:{'Content-Type':'text/event-stream'}});}}).stream({messages:[{role:'user',text:'说明',attachments:[{filename:'private.pdf',id:'abc',content:'never-send-this'}]}]}));
  assert.deepEqual(output,[{type:'delta',text:'鲸鲸'},{type:'done',usage:{input_tokens:2,output_tokens:3,total_tokens:5}}]);
  assert.equal(request.options.redirect,'error');assert(!request.options.body.includes('private.pdf'));assert(!request.options.body.includes('never-send-this'));assert(!request.options.body.includes(secret));
});
for(const [label,body,code] of [
  ['EOF',frame(delta('partial')),'PROVIDER_STREAM_INTERRUPTED'],
  ['stop without DONE',frame(delta('partial'))+frame(delta('','stop')),'PROVIDER_STREAM_INTERRUPTED'],
  ['DONE without stop',frame(delta('partial'))+frame('[DONE]'),'PROVIDER_PROTOCOL_ERROR'],
  ['truncation',frame(delta('partial','length')),'PROVIDER_OUTPUT_TRUNCATED'],
  ['tools',frame({choices:[{index:0,delta:{tool_calls:[{function:{name:'delete_all'}}]},finish_reason:null}]}),'PROVIDER_TOOLS_UNSUPPORTED'],
  ['bad JSON',frame('{bad'),'PROVIDER_PROTOCOL_ERROR'],
  ['upstream error',frame({error:{message:secret}}),'PROVIDER_UPSTREAM_ERROR'],
  ['empty answer',done,'PROVIDER_PROTOCOL_ERROR'],
  ['multiple choices',frame({choices:[{index:0,delta:{}},{index:1,delta:{}}]}),'PROVIDER_PROTOCOL_ERROR'],
  ['oversized output',frame(delta('x'.repeat(65537)))+done,'CHAT_OUTPUT_TOO_LARGE'],
])test('stream rejects '+label+' without leaking raw details or a successful completion',async()=>{
  const parts=[];await assert.rejects(async()=>{for await(const part of adapter(body).stream(input))parts.push(part);},error=>error.code===code&&!error.message.includes(secret));assert(!parts.some(x=>x.type==='done'));
});
test('safe token usage rejects negative, unsafe and nonnumeric provider values',()=>{assert.deepEqual(usage({prompt_tokens:-1,output_tokens:3,total_tokens:1e30,private:secret}),{output_tokens:3});});
test('HTTP authorization, rate limits, failed responses and redirects are not retried or exposed',async()=>{
  for(const [status,code] of [[401,'PROVIDER_AUTH_REQUIRED'],[403,'PROVIDER_AUTH_REQUIRED'],[429,'PROVIDER_RATE_LIMITED'],[500,'PROVIDER_UPSTREAM_ERROR'],[400,'PROVIDER_REQUEST_REJECTED']]){
    let calls=0;const p=adapter(null,{fetchImpl:async()=>{calls++;return new Response(secret,{status});}});await assert.rejects(collect(p.stream(input)),{code});assert.equal(calls,1);
  }
  await assert.rejects(collect(adapter(null,{fetchImpl:async()=>{throw Error('secret '+secret);}}).stream(input)),error=>error.code==='PROVIDER_UNAVAILABLE'&&!error.message.includes(secret));
  await assert.rejects(collect(adapter(null,{fetchImpl:async()=>Response.json({text:'not a stream'})}).stream(input)),{code:'PROVIDER_STREAM_UNSUPPORTED'});
});
test('real local HTTP transport streams text; redirect never forwards authorization; abort is explicit',async()=>{
  let leaked=false,requests=0;const server=createServer((req,res)=>{requests++;if(req.url==='/v1/models'){res.writeHead(302,{Location:'/leak'});res.end();}else if(req.url==='/leak'){leaked=true;res.end();}else {res.writeHead(200,{'Content-Type':'text/event-stream'});res.write(frame(delta('先收到')));}});
  await new Promise(r=>server.listen(0,'127.0.0.1',r));
  try{
    const registry=createProviderRegistry({config:{version:1,providers:[{...config,base_url:'http://127.0.0.1:'+server.address().port+'/v1'}]},env:{MODEL_TEST_SECRET:secret}});
    assert.equal((await registry.probe('api')).ok,false);assert.equal(leaked,false);assert.equal(requests,1);
    const cancel=new AbortController(),stream=registry.stream({...input,provider_id:'api',signal:cancel.signal});assert.deepEqual((await stream.next()).value,{type:'delta',text:'先收到'});cancel.abort();await assert.rejects(stream.next(),{code:'PROVIDER_CANCELLED'});assert.equal(requests,2);
  }finally{server.closeAllConnections();await new Promise(r=>server.close(r));}
});
test('timeouts cannot masquerade as a completed answer',async()=>{
  const p=adapter(null,{fetchImpl:async(url,{signal})=>new Promise((resolve,reject)=>{signal.addEventListener('abort',()=>reject(signal.reason),{once:true});})});
  const keepAlive=setTimeout(()=>{},2000);try{await assert.rejects(collect(p.stream(input)),{code:'PROVIDER_TIMEOUT'});}finally{clearTimeout(keepAlive);}
});
test('dedicated Codex home refuses personal configuration and env excludes model keys',async()=>{
  const dir=await mkdtemp(join(tmpdir(),'jj-cli-'));initializeCodexHome(dir);checkCodexHome(dir);
  await mkdir(join(dir,'skills','.system'),{recursive:true});checkCodexHome(dir);
  await mkdir(join(dir,'skills','personal'));assert.throws(()=>checkCodexHome(dir),{code:'PROVIDER_CONFIG_REVIEW_REQUIRED'});
  assert.throws(()=>initializeCodexHome(dir),{code:'PROVIDER_HOME_NOT_EMPTY'});
  const env=codexEnvironment(dir,{PATH:'path',OPENAI_API_KEY:secret,SERVER_SECRET:secret,CODEX_HOME:'personal'});assert.deepEqual(env,{PATH:'path',CODEX_HOME:dir});
});
