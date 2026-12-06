import {chatId,chatBytes,safeUsage} from './chat.mjs';
export const MEMORY_VERSION=1;
export const MEMORY_LIMITS={pageBytes:1048576,entityBytes:98304,valueBytes:4096,quoteBytes:2048,sourceBytes:32768,outputBytes:16384,jobMs:45000,facts:12,sources:8,alternatives:3,searchBytes:65536};
export const MEMORY_KINDS=['memory','task','suppression','settings','persona','skill'];
export const MEMORY_TOOLS=['describe_record_type','query_agent_proposals','query_records','read_record','read_url','read_attachment','propose_records','propose_branch','prepare_bill_import','get_bill_import','propose_bill_import','query_bills'];
export const MEMORY_FENCE_NOTICE='此次更正/删除后，之前的聊天仍可查看，但不再自动提供给模型；其他有效记忆保留';
export class MemoryValidationError extends Error{constructor(field='memory'){super('INVALID_MEMORY_INPUT');this.code='INVALID_MEMORY_INPUT';this.field=field;}}
const bad=(field)=>{throw new MemoryValidationError(field);};
const object=x=>!!x&&typeof x==='object'&&!Array.isArray(x);
function exact(x,keys){if(!object(x)||Object.keys(x).length!==keys.length||Object.keys(x).some(k=>!keys.includes(k)))bad('fields');}
function text(x,max,empty=true){if(typeof x!=='string'||chatBytes(x)>max||(!empty&&!x.trim())||/[\uD800-\uDBFF](?![\uDC00-\uDFFF])|(?<![\uD800-\uDBFF])[\uDC00-\uDFFF]/u.test(x)||/[\u0000]/.test(x))bad('text');}
function num(x,min=0){if(!Number.isSafeInteger(x)||x<min)bad('number');}
function bool(x){if(typeof x!=='boolean')bad('boolean');}
function id(x){if(!chatId(x))bad('id');}
function sha(x){if(typeof x!=='string'||!(/^[a-f0-9]{64}$/).test(x))bad('sha256');}
function one(x,list){if(!list.includes(x))bad('enum');}
function ids(x,max){if(!Array.isArray(x)||x.length>max||new Set(x).size!==x.length)bad('ids');x.forEach(id);}
function factKey(x){if(typeof x!=='string'||!(/^[a-z][a-z0-9_.-]{0,99}$/).test(x))bad('fact_key');}
export function validateMemorySource(s){exact(s,['conversation_id','message_id','message_sha256','start','end','quote']);id(s.conversation_id);id(s.message_id);sha(s.message_sha256);num(s.start);num(s.end,1);text(s.quote,2048,false);if(s.end<=s.start||Array.from(s.quote).length!==s.end-s.start)bad('span');return s;}
function sources(x){if(!Array.isArray(x)||!x.length||x.length>8)bad('sources');x.forEach(validateMemorySource);}
function error(x){if(x===null)return;exact(x,['code','retryable']);if(typeof x.code!=='string'||!(/^[A-Z][A-Z0-9_]{0,79}$/).test(x.code))bad('error');bool(x.retryable);}
function usage(x){if(x===null)return;if(!object(x)||Object.keys(x).some(k=>!['input_tokens','output_tokens','total_tokens'].includes(k)))bad('usage');for(const v of Object.values(x))num(v);}
export function validateMemoryEntity(kind,e){
 const common=['id','version','created_at','updated_at'];if(!object(e)||chatBytes(JSON.stringify(e))>MEMORY_LIMITS.entityBytes)bad('entity');id(e.id);num(e.version,1);num(e.created_at);num(e.updated_at,e.created_at);
 if(kind==='memory'){exact(e,[...common,'fact_key','kind','value','status','owner_locked','sources','alternatives']);factKey(e.fact_key);one(e.kind,['fact','preference']);text(e.value,4096,false);one(e.status,['active','conflict','deleted']);bool(e.owner_locked);sources(e.sources);if(!Array.isArray(e.alternatives)||e.alternatives.length>3)bad('alternatives');for(const a of e.alternatives){exact(a,['value','sources']);text(a.value,4096,false);sources(a.sources);}}
 else if(kind==='suppression'){exact(e,[...common,'memory_id','fact_key','reason','message_ids','history_cutoff']);id(e.memory_id);factKey(e.fact_key);one(e.reason,['corrected','deleted']);ids(e.message_ids,32);num(e.history_cutoff);}
 else if(kind==='task'){exact(e,[...common,'conversation_id','message_id','message_sha256','extractor_version','provider_id','status','attempt','generation','memory_ids','usage','error','started_at','finished_at']);id(e.conversation_id);id(e.message_id);sha(e.message_sha256);one(e.extractor_version,['1']);id(e.provider_id);one(e.status,['queued','running','completed','failed','interrupted','suppressed']);num(e.attempt);num(e.generation);ids(e.memory_ids,12);usage(e.usage);error(e.error);if(e.started_at!==null)num(e.started_at);if(e.finished_at!==null)num(e.finished_at);}
 else if(kind==='settings'){exact(e,[...common,'auto_extract','paused','retrieval_enabled','history_cutoff','generation','extractor_version']);if(e.id!=='memory-settings')bad('settings.id');bool(e.auto_extract);bool(e.paused);bool(e.retrieval_enabled);num(e.history_cutoff);num(e.generation);one(e.extractor_version,['1']);}
 else if(kind==='persona'){exact(e,[...common,'package_id','package_version','name','description','owner_address','sha256','available']);if(e.id!=='persona')bad('persona.id');id(e.package_id);text(e.owner_address,200,false);text(e.package_version,100,false);text(e.name,200,false);text(e.description,2000);sha(e.sha256);bool(e.available);}
 else if(kind==='skill'){exact(e,[...common,'package_version','name','description','sha256','available','enabled','allowed_tools']);text(e.package_version,100,false);text(e.name,200,false);text(e.description,2000);sha(e.sha256);bool(e.available);bool(e.enabled);if(e.enabled&&!e.available)bad('skill.available');if(!Array.isArray(e.allowed_tools)||e.allowed_tools.length>12||new Set(e.allowed_tools).size!==e.allowed_tools.length)bad('tools');for(const t of e.allowed_tools)one(t,MEMORY_TOOLS);}
 else bad('kind');return e;
}
export function validateMemoryMutation(kind,v){
 const base=['epoch','request_id'];if(!object(v))bad();id(v.epoch);id(v.request_id);
 if(kind==='decision'){exact(v,[...base,'base_version','action','value']);num(v.base_version,1);one(v.action,['correct','delete']);if(v.action==='delete'){if(v.value!==null)bad('value');}else text(v.value,4096,false);}
 else if(kind==='settings'){exact(v,[...base,'base_version','auto_extract','paused','retrieval_enabled']);num(v.base_version,1);bool(v.auto_extract);bool(v.paused);bool(v.retrieval_enabled);}
 else if(kind==='skill'){exact(v,[...base,'base_version','enabled','package_version','package_sha256']);num(v.base_version,1);bool(v.enabled);text(v.package_version,100,false);sha(v.package_sha256);}
 else if(kind==='backfill'){exact(v,[...base,'cursor','limit']);num(v.cursor);num(v.limit,1);if(v.limit>50)bad('limit');}
 else if(kind==='retry'){exact(v,[...base,'base_version']);num(v.base_version,1);}
 else bad('operation');return v;
}
export function validateMemoryReceipt(v){exact(v,['epoch','request_id','result']);id(v.epoch);id(v.request_id);const r=v.result;exact(r,['status','entity_ids','task_ids','next_cursor','has_more','history_cutoff','generation']);one(r.status,['applied','queued']);ids(r.entity_ids,50);ids(r.task_ids,50);if(r.next_cursor!==null)num(r.next_cursor);bool(r.has_more);num(r.history_cutoff);num(r.generation);return v;}
export function validateExtractedFacts(v){exact(v,['facts']);if(!Array.isArray(v.facts)||v.facts.length>12)bad('facts');const keys=new Set();for(const f of v.facts){exact(f,['fact_key','kind','value','start','end']);factKey(f.fact_key);if(keys.has(f.fact_key))bad('duplicate_fact');keys.add(f.fact_key);one(f.kind,['fact','preference']);text(f.value,4096,false);num(f.start);num(f.end,1);if(f.end<=f.start)bad('span');}return v;}
