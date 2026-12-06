import {setTimeout as delay} from 'node:timers/promises';
import {AGENT_TOOL_DEFINITIONS,AGENT_SYSTEM_INSTRUCTIONS,validateToolCall,validateToolEnvelope} from './agent-tools.mjs';
import {AGENT_LIMITS} from './contracts/agent.mjs';
import {CHAT_LIMITS,chatBytes,safeChatError,safeUsage} from './contracts/chat.mjs';

function safeError(error){const code=typeof error?.code==='string'&&/^[A-Z][A-Z0-9_]{0,79}$/.test(error.code)?error.code:'AGENT_TOOL_FAILED';return {code,retryable:false};}
function split(text,max){const chunks=[];let p='',bytes=0;for(const c of text){const n=chatBytes(c);if(bytes+n>max){chunks.push(p);p='';bytes=0;}p+=c;bytes+=n;}if(p)chunks.push(p);return chunks;}
export async function executeAgent(runtime,actor,id,controller){
 const {store,chat,agentTools}=runtime,g=store.agent,start=Date.now();let iterator,pending='',bytes=0,lastFlush=start,callsUsed=0,usage=null,activeTool=null;
 const flush=()=>{if(pending)for(const p of split(pending,4096)){if(!chat.delta(id,p))break;}pending='';lastFlush=Date.now();};
 const guard=()=>{store.owner(actor);if(runtime.closed||controller.signal.aborted||chat.raw('run',id)?.status!=='running')throw {code:'AGENT_CANCELLED'};if(Date.now()-start>runtime.maxRunMs)throw {code:'CHAT_RUN_TIMEOUT'};};
 const dispose=()=>{try{if(iterator?.return)Promise.resolve(iterator.return()).catch(()=>{});}catch{}iterator=null;};
 try{
  store.owner(actor);const run=chat.started(id);if(!run)return;const userSource=g.userSource(run);const messages=chat.context(actor,id,runtime.attachments);
  for(let round=1;round<=AGENT_LIMITS.rounds;round++){
   guard();if(chatBytes(JSON.stringify(messages))>AGENT_LIMITS.contextBytes)throw {code:'AGENT_CONTEXT_TOO_LARGE'};
   const calls=[];let roundText='',finished=false;
   iterator=runtime.providers.stream({provider_id:run.provider_id,messages,signal:controller.signal,run_id:id,tools:AGENT_TOOL_DEFINITIONS,round,system_instructions:AGENT_SYSTEM_INSTRUCTIONS+'\n'+store.memory.instructions(store.chat.raw('message',run.user_message_id).text)+' 本轮用户原文source_id='+userSource.id+'。创建前用describe_record_type查看完整payload示例。'})?.[Symbol.asyncIterator]();if(!iterator)throw {code:'PROVIDER_PROTOCOL_ERROR'};
   let next=Promise.resolve(iterator.next()).then(value=>({value}),error=>({error}));
   while(!finished){guard();const result=await Promise.race([next,delay(Math.max(1,runtime.flushMs-(Date.now()-lastFlush))).then(()=>({tick:true}))]);if(result.tick){flush();continue;}if(result.error){
     const invalid=result.error.invalid_calls;
     if(result.error.code==='PROVIDER_TOOL_ARGUMENTS_INVALID'&&Array.isArray(invalid)&&invalid.length&&invalid.length<=12){
      for(const c of invalid){if(typeof c.raw_arguments!=='string'||chatBytes(c.raw_arguments)>60000)throw result.error;const call={id:c.id,name:c.name,arguments:{raw_invalid_json:c.raw_arguments},invalid_json:true};validateToolEnvelope(call);if(calls.some(x=>x.id===call.id)||++callsUsed>AGENT_LIMITS.calls)throw {code:'AGENT_TOOL_LIMIT'};calls.push(call);}finished=true;flush();break;
     }
     throw result.error;
    }const {value,done}=result.value;if(done)throw {code:'CHAT_STREAM_INTERRUPTED'};
    if(value?.type==='delta'){if(typeof value.text!=='string'||!value.text||/[\uD800-\uDBFF](?![\uDC00-\uDFFF])|(?<![\uD800-\uDBFF])[\uDC00-\uDFFF]/u.test(value.text))throw {code:'PROVIDER_PROTOCOL_ERROR'};bytes+=chatBytes(value.text);if(bytes>CHAT_LIMITS.assistantBytes)throw {code:'CHAT_OUTPUT_TOO_LARGE'};pending+=value.text;roundText+=value.text;if(chatBytes(pending)>=4096)flush();}
    else if(value?.type==='tool_call'){validateToolEnvelope(value);if(calls.some(x=>x.id===value.id)||++callsUsed>AGENT_LIMITS.calls)throw {code:'AGENT_TOOL_LIMIT'};calls.push({id:value.id,name:value.name,arguments:value.arguments});}
    else if(value?.type==='done'){const part=safeUsage(value.usage);if(part){usage??={};for(const [k,v]of Object.entries(part)){const n=(usage[k]??0)+v;if(!Number.isSafeInteger(n))throw {code:'PROVIDER_PROTOCOL_ERROR'};usage[k]=n;}}finished=true;flush();}
    else if(value?.type==='error')throw safeChatError(value);else throw {code:'PROVIDER_PROTOCOL_ERROR'};
    if(!finished)next=Promise.resolve(iterator.next()).then(value=>({value}),error=>({error}));
   }
   dispose();guard();if(!calls.length){chat.terminal(id,'completed',null,usage);return;}
   messages.push({role:'assistant',text:roundText,attachments:[],tool_calls:calls});
   for(const call of calls){guard();activeTool=g.beginTool(run,round,call);const timeoutController=new AbortController(),signal=AbortSignal.any([controller.signal,timeoutController.signal]);let result;const remaining=Math.min(AGENT_LIMITS.toolMs,runtime.maxRunMs-(Date.now()-start));
    let timer;try{if(call.invalid_json)throw {code:'INVALID_AGENT_INPUT',details:{validation:{field:'arguments',reason:'invalid_json',message:'上一轮工具JSON语法无效，整批未执行。原始参数在raw_invalid_json。请重发完整合法JSON，核对所有括号闭合；不要把raw_invalid_json作为业务字段。'}}};validateToolCall(call);result=await Promise.race([agentTools.execute(actor,run,activeTool,signal),new Promise((_,reject)=>{timer=setTimeout(()=>{timeoutController.abort();reject({code:remaining<AGENT_LIMITS.toolMs?'CHAT_RUN_TIMEOUT':'AGENT_TOOL_TIMEOUT'});},Math.max(1,remaining));})]);guard();g.finishTool(activeTool.id,'completed',result);}
    catch(error){const safe=safeError(error),cancelled=controller.signal.aborted||runtime.closed;if(!g.closed)g.finishTool(activeTool.id,runtime.closed?'interrupted':cancelled?'cancelled':'failed',null,safe);result={ok:false,error:safe,...(error?.code==='INVALID_AGENT_INPUT'&&error?.details?.validation?{validation:error.details.validation,hint:'按工具schema修正字段后重新提出草案，失败调用未执行。'}:{})};if(cancelled)throw {code:'AGENT_CANCELLED'};}
    finally{clearTimeout(timer);timeoutController.abort();activeTool=null;}
    messages.push({role:'tool',tool_call_id:call.id,text:JSON.stringify(result),attachments:[]});
   }
  }
  throw {code:'AGENT_ROUND_LIMIT'};
 }catch(error){if(!chat.closed){try{flush();const run=chat.raw('run',id);if(run&&['queued','running'].includes(run.status))chat.terminal(id,error?.code==='CHAT_STREAM_INTERRUPTED'?'interrupted':'failed',safeChatError(error),usage);}catch{try{chat.terminal(id,'failed',{code:'PROVIDER_FAILED',retryable:false});}catch{}}}}
 finally{if(activeTool&&!g.closed)try{g.finishTool(activeTool.id,'interrupted',null,{code:'AGENT_INTERRUPTED',retryable:false});}catch{}controller.abort();dispose();}
}
