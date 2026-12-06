import {problem,fail,usage,requestSignal,normalizeFailure,limitedJson,sse} from './common.mjs';
import {AGENT_INSTRUCTIONS,TEXT_INSTRUCTIONS,validateSystemInstructions,toolDefinitions,validatedCall,agentContext} from './agent-context.mjs';

export class OpenAIChatProvider {
  constructor(config,{fetchImpl=fetch,secret}={}){this.config=config;this.fetch=fetchImpl;this.secret=secret;}
  async request(path,body,signal) {
    const key=this.secret();if(!key)fail('PROVIDER_NOT_CONFIGURED');
    const response=await this.fetch(this.config.base_url.replace(/\/+$/,'')+path,{method:body?'POST':'GET',redirect:'error',headers:{Authorization:'Bearer '+key,Accept:body?'text/event-stream':'application/json',...(body?{'Content-Type':'application/json'}:{})},...(body?{body:JSON.stringify(body)}:{}),signal});
    if(!response.ok){await response.body?.cancel().catch(()=>{});if([401,403].includes(response.status))fail('PROVIDER_AUTH_REQUIRED');if(response.status===429)fail('PROVIDER_RATE_LIMITED',true);fail(response.status>=500?'PROVIDER_UPSTREAM_ERROR':'PROVIDER_REQUEST_REJECTED',response.status>=500);}
    return response;
  }
  async probe({signal}={}) {
    const combined=requestSignal(signal,Math.min(15000,this.config.timeout_ms));
    try{const result=await limitedJson(await this.request('/models',null,combined));if(!Array.isArray(result.data))fail('PROVIDER_PROTOCOL_ERROR');const found=result.data.some(m=>m?.id===this.config.model);return {ok:found,status:found?'connected':'model_not_listed',code:found?null:'PROVIDER_MODEL_NOT_LISTED',scope:'models_endpoint_only_no_generation'};}
    catch(error){const e=normalizeFailure(error,combined);return {ok:false,status:'unavailable',code:e.code};}
  }
  async *stream({messages,signal,tools,system_instructions=''}) {
    system_instructions=validateSystemInstructions(system_instructions);
    const combined=requestSignal(signal,this.config.timeout_ms);let total=0,completed=false,finish=null,stats=null;const definitions=toolDefinitions(tools),calls=new Map();
    try{
      const input=[{role:'system',content:TEXT_INSTRUCTIONS+'\n'+system_instructions},...messages.map(m=>({role:m.role,content:m.text+(m.attachments?.length?'\n[用户为本消息关联了附件；当前提供方未接收附件内容。]':'')}))];
      if(definitions.length){input.splice(0,input.length,{role:'system',content:AGENT_INSTRUCTIONS+'\n'+system_instructions+'\n当前时间：'+new Date().toISOString()+'；默认显示时区 Asia/Shanghai。'},...agentContext(messages).map(m=>m.role==='tool'?{role:'tool',tool_call_id:m.tool_call_id,content:m.text}:{role:m.role,content:m.text+(m.attachments?.length?'\n[附件引用，内容尚未读取] '+JSON.stringify(m.attachments):''),...(m.tool_calls?{tool_calls:m.tool_calls.map(c=>({id:c.id,type:'function',function:{name:c.name,arguments:JSON.stringify(c.arguments)}}))}:{})}));}
      const response=await this.request('/chat/completions',{model:this.config.model,messages:input,stream:true,...(definitions.length?{tools:definitions.map(t=>({type:'function',function:{name:t.name,description:t.description,parameters:t.input_schema}})),parallel_tool_calls:false}:{}),...(this.config.include_usage?{stream_options:{include_usage:true}}:{}),...(this.config.max_completion_tokens?{max_completion_tokens:this.config.max_completion_tokens}:{})},combined);
      if(!/^text\/event-stream(?:;|$)/i.test(response.headers.get('content-type')??'')){await response.body?.cancel().catch(()=>{});fail('PROVIDER_STREAM_UNSUPPORTED');}
      for await(const data of sse(response.body,{signal:combined})){
        if(data==='[DONE]'){if(!((finish==='stop'&&total>0&&calls.size===0)||(finish==='tool_calls'&&calls.size>0)))fail('PROVIDER_PROTOCOL_ERROR');completed=true;break;}
        let event;try{event=JSON.parse(data);}catch{fail('PROVIDER_PROTOCOL_ERROR');}
        if(event.error)fail('PROVIDER_UPSTREAM_ERROR',true);
        if(event.usage)stats=usage(event.usage);
        if(!Array.isArray(event.choices)||event.choices.length>1)fail('PROVIDER_PROTOCOL_ERROR');
        for(const choice of event.choices){
          if(choice.index!==0||!choice.delta||typeof choice.delta!=='object')fail('PROVIDER_PROTOCOL_ERROR');
          if(choice.delta.function_call)fail('PROVIDER_TOOLS_UNSUPPORTED');
          if(choice.delta.tool_calls){
            if(!definitions.length)fail('PROVIDER_TOOLS_UNSUPPORTED');
            if(finish!==null||!Array.isArray(choice.delta.tool_calls))fail('PROVIDER_PROTOCOL_ERROR');
            for(const part of choice.delta.tool_calls){
              if(!Number.isSafeInteger(part.index)||part.index<0||part.index>=12||(part.type!==undefined&&part.type!=='function'))fail('PROVIDER_PROTOCOL_ERROR');
              let call=calls.get(part.index);if(!call){call={id:'',name:'',json:''};calls.set(part.index,call);}
              if(part.id!==undefined){if(typeof part.id!=='string'||call.id)fail('PROVIDER_PROTOCOL_ERROR');call.id=part.id;}
              if(part.function!==undefined){if(!part.function||typeof part.function!=='object')fail('PROVIDER_PROTOCOL_ERROR');for(const [key,target] of [['name','name'],['arguments','json']])if(part.function[key]!==undefined){if(typeof part.function[key]!=='string')fail('PROVIDER_PROTOCOL_ERROR');call[target]+=part.function[key];}}
              if(call.id.length>100||call.name.length>64||Buffer.byteLength(call.json)>65536)fail('PROVIDER_TOOL_ARGUMENTS_INVALID');
            }
          }
          const text=choice.delta.content??choice.delta.refusal??'';
          if(typeof text!=='string')fail('PROVIDER_PROTOCOL_ERROR');
          if(text){if(finish!==null)fail('PROVIDER_PROTOCOL_ERROR');total+=Buffer.byteLength(text,'utf8');if(total>65536)fail('CHAT_OUTPUT_TOO_LARGE');yield {type:'delta',text};}
          if(choice.finish_reason!=null){if(finish!==null)fail('PROVIDER_PROTOCOL_ERROR');finish=choice.finish_reason;if(finish!=='stop'&&!(definitions.length&&finish==='tool_calls'))fail(finish==='length'?'PROVIDER_OUTPUT_TRUNCATED':'PROVIDER_FINISH_REJECTED');}
        }
      }
      if(!completed)fail('PROVIDER_STREAM_INTERRUPTED',true);
      // Validate the entire batch before publishing any call. Partial or corrupt
      // upstream JSON can never reach a business handler.
      const ready=[],ids=new Set();for(let i=0;i<calls.size;i++){const c=calls.get(i);if(!c)fail('PROVIDER_PROTOCOL_ERROR');let args;try{args=JSON.parse(c.json);}catch{const invalid_calls=[];for(const entry of calls.values()){validatedCall(entry.id,entry.name,{},definitions);invalid_calls.push({id:entry.id,name:entry.name,raw_arguments:entry.json});}throw Object.assign(problem('PROVIDER_TOOL_ARGUMENTS_INVALID'),{invalid_calls});}const call=validatedCall(c.id,c.name,args,definitions);if(ids.has(call.id))fail('PROVIDER_PROTOCOL_ERROR');ids.add(call.id);ready.push(call);}for(const call of ready)yield call;
      yield {type:'done',usage:stats};
    }catch(error){throw normalizeFailure(error,combined);}
  }
}
