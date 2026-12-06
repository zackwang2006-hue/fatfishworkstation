import {spawn} from 'node:child_process';import {createInterface} from 'node:readline';import fs from 'node:fs';import {Gate} from './command-gate.mjs';
const gate=new Gate(),pending=new Map(),events=[];let id=0;let finish;
const done=new Promise(r=>finish=r);
const proc=spawn('codex',['app-server','--listen','stdio://'],{shell:false,windowsHide:true,stdio:['pipe','pipe','pipe']});
const write=o=>proc.stdin.write(JSON.stringify(o)+'\n');
const rpc=(method,params)=>new Promise((resolve,reject)=>{const n=++id;pending.set(n,{resolve,reject});write({id:n,method,params});});
proc.on('error',e=>finish({status:'failed',error:e.message}));
proc.stderr.on('data',()=>{}); // Never persist raw auth/runtime logs.
createInterface({input:proc.stdout}).on('line',line=>{let m;try{m=JSON.parse(line);}catch{return;}
  if(m.id!=null&&pending.has(m.id)&&!m.method){const p=pending.get(m.id);pending.delete(m.id);m.error?p.reject(Error(JSON.stringify(m.error))):p.resolve(m.result);return;}
  if(m.method==='item/tool/call'){
    const name=m.params.tool;let result;
    if(name==='jingjing_read')result={records:[...gate.records.values()]};
    else if(name==='jingjing_propose')result=gate.propose({title:m.params.arguments.title});
    else result={error:'UNSUPPORTED_TOOL'};
    events.push({kind:'tool',name,result});write({id:m.id,result:{contentItems:[{type:'inputText',text:JSON.stringify(result)}],success:!result.error}});
  }else if(m.method==='turn/completed')finish({status:m.params.turn.status});
  else if(m.id!=null&&m.method)write({id:m.id,error:{code:-32601,message:'No other tools are permitted in this probe'}});
});
const timer=setTimeout(()=>finish({status:'timeout'}),90000);
let report;
try{
  const init=await rpc('initialize',{clientInfo:{name:'jingjing_stage0',title:'鲸鲸接入验证',version:'0.0.1'},capabilities:{experimentalApi:true}});write({method:'initialized'});events.push({kind:'handshake',ok:!!init});
  if(process.argv.includes('--handshake'))report={status:'handshake-only'};
  else {
    const schema={type:'object',properties:{title:{type:'string'}},required:['title'],additionalProperties:false};
    const t=await rpc('thread/start',{cwd:process.cwd(),ephemeral:true,approvalPolicy:'never',sandbox:'read-only',baseInstructions:'This is a bounded synthetic integration test. Use only jingjing_read and jingjing_propose. Never use shell, file, network, apps or other tools. Read first, propose once, then stop. Proposal is not execution.',dynamicTools:[{type:'function',name:'jingjing_read',description:'Read synthetic schedules',inputSchema:{type:'object',properties:{},additionalProperties:false}},{type:'function',name:'jingjing_propose',description:'Propose a synthetic schedule. Does not write business data.',inputSchema:schema}]});
    await rpc('turn/start',{threadId:t.thread.id,input:[{type:'text',text:'Read my synthetic schedules, then propose exactly one item titled 测试报名截止. Do not execute it.',text_elements:[]}]});
    report=await done;
    const p=[...gate.proposals.values()][0];report.beforeConfirmation=gate.records.size;
    if(p){gate.decide({proposalId:p.id,decision:'cancel',commandId:'cancel'});report.afterCancel=gate.records.size;const q=gate.propose({title:p.title});gate.decide({proposalId:q.id,decision:'confirm',commandId:'confirm'});gate.decide({proposalId:q.id,decision:'confirm',commandId:'confirm'});report.afterHarnessConfirmation=gate.records.size;}
    report.toolCalls=events.filter(e=>e.kind==='tool').map(e=>e.name);
  }
}catch(e){report={status:'failed',error:e.message};}
finally{clearTimeout(timer);proc.kill();}
report={...report,scope:'Synthetic local tool integration; confirmation simulated by test harness, not a user authorization',events};
fs.writeFileSync('evidence/codex-probe.json',JSON.stringify(report,null,2));console.log(JSON.stringify(report,null,2));
