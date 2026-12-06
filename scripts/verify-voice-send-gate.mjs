/** Test the exact root-driver helper with explicit fake RPCs, never a native coverage claim. */
import assert from 'node:assert/strict';
import {readFile,writeFile} from 'node:fs/promises';
import {createHash} from 'node:crypto';
import {join} from 'node:path';
const sourceUrl=new URL('./verify-voice-cross.mjs',import.meta.url),source=await readFile(sourceUrl,'utf8');
const sha=s=>createHash('sha256').update(s).digest('hex');
const start=source.indexOf('  async function sendOriginalDraft('),end=source.indexOf('  for(let index=0;index<20;index++){',start);assert(start>0&&end>start);
const body=source.slice(start,end),checks={};
const exact='AssertionError: return from voice did not show exact saved draft';
const draft={text:'完整草稿 🐳 0.29元',attachments:['attachment'],provider_id:'fixture',message_id:'message',run_id:'run',request_id:'request'};
async function scenario(mode,client='android'){
 let sends=0,reads=0,clock=0,mutated=false;const files=new Map();
 const counts=()=>({records:0,commands:0,chat_messages:mutated?1:0,chat_runs:0,chat_requests:0,memory_jobs:0});
 const rpc=async(_client,action)=>{
  if(action==='send-chat-draft'){sends++;if(mode==='ordinary'||sends===2)return {chat_sent:{conversation_id:'conversation',run_id:'run'}};mutated=mode==='already_sent';const e=new Error('explicit fake bridge failure');e.bridge_response_error=mode==='unknown'?'some other failure':exact;e.bridge_request_id='bridge';throw e;}
  assert.equal(action,'read-voice-status');reads++;const observed={conversation_id:'conversation',voice:{local:{conversation_id:'conversation'},draft:structuredClone(draft)},chat_visible:{mounted:true,conversation_id:'conversation',input:draft.text}};
  if(mode==='wrong_message')observed.voice.draft.message_id='other';if(mode==='wrong_conversation')observed.voice.local.conversation_id='other';return observed;
 };
 const factory=new Function('assert','rpc','writeCounts','performance','writeFile','join','runPath','fileHash','delay',body+'\nreturn sendOriginalDraft;');
 const fn=factory(assert,rpc,counts,{now:()=>clock+=1000},async(path,value)=>files.set(path,value),join,'fake-private',async p=>sha(files.get(p)),async()=>{});
 let result,error;try{result=await fn(client,'conversation',draft);}catch(e){error=e;}
 return {sends,reads,files,result,error};
}
let r=await scenario('ordinary');assert(!r.error);assert.equal(r.sends,1);assert.equal(r.reads,0);assert.equal(r.result.pre_send_ui_wait,null);checks.ordinary_send_once=true;
r=await scenario('ready');assert(!r.error);assert.equal(r.sends,2);assert.equal(r.reads,1);assert.equal(r.result.pre_send_ui_wait.send_clicked_before_wait,false);assert.equal(r.files.size,1);const proof=JSON.parse([...r.files.values()][0]);assert.deepEqual(proof.draft,draft);assert(!Object.hasOwn(proof.draft,'conversation_id'));assert.equal(proof.voice_conversation_id,'conversation');assert.deepEqual(proof.server_counts_before,proof.server_counts_after);checks.exact_pre_send_wait_preserves_android_six_field_draft=true;
for(const mode of ['unknown','already_sent']){r=await scenario(mode);assert(r.error);assert.equal(r.sends,1);assert.equal(r.reads,0);checks[mode+'_never_retries']=true;}
r=await scenario('ready','windows');assert(r.error);assert.equal(r.sends,1);assert.equal(r.reads,0);checks.other_client_never_retries=true;
r=await scenario('wrong_message');assert(r.error);assert.equal(r.sends,1);checks.changed_original_ids_rejected=true;
r=await scenario('wrong_conversation');assert(r.error);assert.equal(r.sends,1);assert([...r.files.keys()].some(p=>p.includes('pre-send-timeout-')));checks.wrong_conversation_times_out_and_preserves_observation=true;
assert.equal(await readFile(sourceUrl,'utf8'),source);
const version=JSON.parse(await readFile(new URL('../foundation/package.json',import.meta.url),'utf8')).version;
const report={version,at:new Date().toISOString(),passed:true,checks,harness_sha256:sha(source),verifier_sha256:sha(await readFile(new URL(import.meta.url))),helper_sha256:sha(body),native_tested:false,real_asr_tested:false,scope:'Exact extracted root test-driver helper; deterministic fake RPC, clock, counters and in-memory evidence writes. Does not change or replace native results.'};
await writeFile(new URL('../foundation/evidence/'+version+'/voice-send-gate.json',import.meta.url),JSON.stringify(report,null,2)+'\n');console.log(JSON.stringify(report));
