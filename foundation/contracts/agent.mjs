import {validatePayload,validateRecord} from './record.mjs';
import {chatId,chatBytes,chatObject} from './chat.mjs';
import {validateBillRawRow} from './bill.mjs';
export const AGENT_VERSION=3;
export const AGENT_LIMITS=Object.freeze({page:100,pageBytes:1048576,entityBytes:196608,planBytes:131072,jsonBytes:65536,sourceBytes:65536,rounds:8,calls:12,toolMs:20000,contextBytes:524288});
export const AGENT_KINDS=['tool_call','source','proposal'];
export const AGENT_TOOLS=['run_skill_tool','describe_record_type','query_agent_proposals','query_records','read_record','read_url','read_attachment','propose_records','propose_branch','prepare_bill_import','get_bill_import','propose_bill_import','query_bills','read_bill_rows','propose_bill_decision','propose_record_restore'];
export class AgentValidationError extends Error{constructor(field='input'){super('INVALID_AGENT_INPUT');this.code='INVALID_AGENT_INPUT';this.field=field;}}
const fail=f=>{throw new AgentValidationError(f);};
const integer=(x,min=0)=>Number.isSafeInteger(x)&&x>=min;
const object=x=>x!==null&&typeof x==='object'&&!Array.isArray(x);
const sha=x=>typeof x==='string'&&/^[a-f0-9]{64}$/.test(x);
function exact(x,keys){try{chatObject(x,keys);}catch{fail('fields');}}
function text(x,n){if(typeof x!=='string'||chatBytes(x)>n||/[\uD800-\uDBFF](?![\uDC00-\uDFFF])|(?<![\uD800-\uDBFF])[\uDC00-\uDFFF]/u.test(x))fail('text');}
function ids(x){if(!Array.isArray(x)||x.length>50||new Set(x).size!==x.length||x.some(v=>!chatId(v)))fail('ids');}
function json(x,max){if(!object(x)||chatBytes(JSON.stringify(x))>max)fail('json');}
export function validateAgentMutation(kind,x){if(!['decision','undo'].includes(kind))fail('kind');exact(x,kind==='decision'?['epoch','request_id','proposal_version','review_hash','decision']:['epoch','request_id','proposal_version','review_hash']);if(typeof x.epoch!=='string'||!x.epoch||!chatId(x.request_id)||!integer(x.proposal_version,1)||!sha(x.review_hash)||kind==='decision'&&!['confirm','cancel'].includes(x.decision))fail('mutation');return x;}
export function validateAgentResult(r){exact(r,['command_id','status','record_ids','undo_until','error']);if(!chatId(r.command_id)||!['completed','cancelled','conflict','undone'].includes(r.status)||!Array.isArray(r.record_ids)||r.record_ids.length>10000||r.record_ids.some(x=>!chatId(x))||!(r.undo_until===null||integer(r.undo_until))||!(r.error===null||typeof r.error==='string'&&/^[A-Z][A-Z0-9_]{0,79}$/.test(r.error)))fail('result');return r;}
export function validateAgentBillDecision(d,{import_id,row_id}={}){
 exact(d,['action','payload','entry_id','reason']);if(!['create','link','exclude','pending'].includes(d.action))fail('decision.action');text(d.reason,8000);if(d.reason.length>2000)fail('decision.reason');
 if(d.action==='create'){if(d.entry_id!==null)fail('decision.entry_id');validatePayload(d.payload);if(d.payload.type!=='bill_entry')fail('decision.payload');if(import_id&&(d.payload.content.sources.length!==1||d.payload.content.sources[0].import_id!==import_id||d.payload.content.sources[0].row_id!==row_id))fail('decision.sources');}
 else if(d.action==='link'){if(!chatId(d.entry_id)||d.payload!==null)fail('decision.link');}
 else if(d.payload!==null||d.entry_id!==null||!d.reason.trim())fail('decision.empty');return d;
}
export function validateAgentPlan(kind,p,issues=[]){
 json(p,AGENT_LIMITS.planBytes);
 if(kind==='records'){exact(p,['proposal_id','mutations','before']);if(!(p.proposal_id===null||chatId(p.proposal_id))||!Array.isArray(p.mutations)||p.mutations.length>20||(!p.mutations.length&&!issues.length)||!Array.isArray(p.before)||p.before.length!==p.mutations.length)fail('mutations');const seen=new Set();p.mutations.forEach((m,i)=>{exact(m,['entity_id','base_version','action','payload']);if(!chatId(m.entity_id)||seen.has(m.entity_id)||!integer(m.base_version)||!['create','update','delete'].includes(m.action))fail('mutation');seen.add(m.entity_id);validatePayload(m.payload,{action:m.action});const old=p.before[i];if(old!==null)validateRecord(old);if(m.action==='create'?(old!==null||m.base_version!==0):(!old||old.id!==m.entity_id||old.version!==m.base_version))fail('before');});}
 else if(kind==='branch'){exact(p,['root_id','action','archive_command_id','records']);if(!chatId(p.root_id)||!['archive','restore'].includes(p.action)||!(p.archive_command_id===null||chatId(p.archive_command_id))||!Array.isArray(p.records)||!p.records.length||!p.records.some(x=>x.id===p.root_id)||new Set(p.records.map(x=>x.id)).size!==p.records.length)fail('branch');p.records.forEach(x=>{validateRecord(x);if(x.type!=='life_node')fail('branch.type');});}
 else if(kind==='bill_import'){exact(p,['import_id','revision','hash','summary','row_count','source','account_id','attachment_id']);if(!chatId(p.import_id)||!integer(p.revision,1)||!sha(p.hash)||!object(p.summary)||!integer(p.row_count)||!['wechat','alipay','boc','cmb','jxrcb'].includes(p.source)||!chatId(p.account_id)||!sha(p.attachment_id))fail('bill_import');}
 else if(kind==='restore_record'){exact(p,['before']);validateRecord(p.before);if(!p.before.deleted)fail('restore_record.deleted');}
 else if(kind==='bill_decision'){exact(p,['import_id','revision','hash','source','account_id','attachment_id','row_count','account','row','before','after']);if(!chatId(p.import_id)||!integer(p.revision,1)||!sha(p.hash)||!['wechat','alipay','boc','cmb','jxrcb'].includes(p.source)||!chatId(p.account_id)||!sha(p.attachment_id)||!integer(p.row_count,1))fail('bill_decision');validateRecord(p.account);if(p.account.id!==p.account_id||p.account.type!=='bill_account'||p.account.deleted)fail('bill_decision.account');validateBillRawRow(p.row);validateAgentBillDecision(p.before,{import_id:p.import_id,row_id:p.row.row_id});validateAgentBillDecision(p.after,{import_id:p.import_id,row_id:p.row.row_id});}
 else fail('kind');return p;
}
export function validateAgentEntity(kind,e){
 const common=['id','version','created_at','updated_at','conversation_id','run_id'];const extra={tool_call:['round','call_id','name','arguments','status','result','error','source_ids','proposal_ids'],source:['tool_call_id','kind','locator','title','text','sha256','fetched_at'],proposal:['tool_call_id','kind','status','summary','source_ids','issues','plan','review_hash','expires_at','result']}[kind];if(!extra)fail('kind');exact(e,[...common,...extra]);if(!chatId(e.id)||!chatId(e.conversation_id)||!chatId(e.run_id)||!integer(e.version,1)||!integer(e.created_at)||!integer(e.updated_at)||e.updated_at<e.created_at||chatBytes(JSON.stringify(e))>AGENT_LIMITS.entityBytes)fail('metadata');
 if(kind==='tool_call'){if(!integer(e.round,1)||e.round>8||!AGENT_TOOLS.includes(e.name)||!['running','completed','failed','cancelled','interrupted'].includes(e.status))fail('tool');text(e.call_id,200);if(!e.call_id)fail('call_id');json(e.arguments,65536);if(e.result!==null)json(e.result,65536);if(e.error!==null){exact(e.error,['code','retryable']);if(!/^[A-Z][A-Z0-9_]{0,79}$/.test(e.error.code)||typeof e.error.retryable!=='boolean')fail('error');}ids(e.source_ids);ids(e.proposal_ids);}
 if(kind==='source'){if(!(e.tool_call_id===null||chatId(e.tool_call_id))||!['message','url','attachment'].includes(e.kind)||!sha(e.sha256)||!integer(e.fetched_at))fail('source');text(e.locator,4096);text(e.title,512);text(e.text,65536);}
 if(kind==='proposal'){if(!chatId(e.tool_call_id)||!['records','branch','bill_import','restore_record','bill_decision'].includes(e.kind)||!['pending','needs_review','confirmed','cancelled','expired','conflict','undone'].includes(e.status)||!sha(e.review_hash)||!integer(e.expires_at)||!Array.isArray(e.issues)||e.issues.length>30)fail('proposal');text(e.summary,4000);e.issues.forEach(x=>text(x,1000));ids(e.source_ids);validateAgentPlan(e.kind,e.plan,e.issues);if(e.result!==null)validateAgentResult(e.result);}
 return e;
}
