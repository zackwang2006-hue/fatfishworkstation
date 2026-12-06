// Opt-in probe for an OpenAI-compatible Chat Completions endpoint.
// Read secrets only from environment; never write them to evidence.
import fs from 'node:fs';
const base=process.env.JINGJING_BASE_URL,key=process.env.JINGJING_API_KEY,model=process.env.JINGJING_MODEL;
let report={status:'blocked',reason:'JINGJING_BASE_URL, JINGJING_API_KEY and JINGJING_MODEL are required; configure locally, not in chat.'};
if(base&&key&&model){try{
  const url=new URL(base.replace(/\/$/,'')+'/chat/completions');
  if(url.protocol!=='https:'&&!['localhost','127.0.0.1'].includes(url.hostname))throw Error('Remote provider requires HTTPS');
  const response=await fetch(url,{method:'POST',headers:{Authorization:'Bearer '+key,'Content-Type':'application/json'},body:JSON.stringify({model,messages:[{role:'user',content:'Call jingjing_read exactly once. This is a synthetic integration test.'}],tools:[{type:'function',function:{name:'jingjing_read',description:'Read synthetic schedules',parameters:{type:'object',properties:{},additionalProperties:false}}}],tool_choice:'required'}),signal:AbortSignal.timeout(30000)});
  if(!response.ok)report={status:'failed',httpStatus:response.status};else{const d=await response.json();report={status:d.choices?.[0]?.message?.tool_calls?.some(t=>t.function?.name==='jingjing_read')?'tool-request-observed':'failed',scope:'Only verifies provider tool request; full multi-turn tool execution not yet tested'};}
}catch(e){report={status:'failed',error:e.name};}}
fs.writeFileSync('evidence/provider-probe.json',JSON.stringify(report,null,2));console.log(JSON.stringify(report));
