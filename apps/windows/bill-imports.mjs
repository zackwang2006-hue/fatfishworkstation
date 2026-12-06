import { randomUUID } from 'node:crypto';
import { join } from 'node:path';
import { AtomicJsonStorage, ServerCache, validateRecord, validatePayload, validateBillRawRow } from './shared.mjs';
import { commandChecksum } from './local-database.mjs';
const copy=v=>structuredClone(v);
const fail=code=>{throw Error(code);};
const integer=v=>Number.isSafeInteger(v)&&v>=0;
const metaValid=v=>v&&typeof v.id==='string'&&['parsing','draft','confirmed','cancelled','failed'].includes(v.status)&&integer(v.revision)&&integer(v.row_count)&&v.row_count<=50000;
/** Original requests and received pages stay bound to their server and epoch across restarts. */
export class BillImports {
  #serial=Promise.resolve();
  static async open({directory,context,request,cache,drafts,notify}) {
    const self=new BillImports();Object.assign(self,{context,request,cache,drafts,notify});self.storage=new AtomicJsonStorage(join(directory,'bill-imports.json'));
    self.document=await self.storage.load()??{version:1,imports:[],operations:[],pages:[],sources:[]};
    if(self.document.version!==1||['imports','operations','pages','sources'].some(k=>!Array.isArray(self.document[k])))fail('INVALID_BILL_CACHE');
    self.document.reports??=[];
    for(const op of self.document.operations)if(op.checksum!==commandChecksum({path:op.path,body:op.body,scope:op.scope,epoch:op.epoch}))fail('INVALID_BILL_JOURNAL');
    return self;
  }
  async drain(){await this.#serial;}
  awaitingRecordIds(){const c=this.context(),pending=this.document.operations.filter(o=>o.scope===c.scope&&o.epoch===c.epoch&&o.status!=='completed'&&o.receipt?.undone&&o.receipt?.bill_batch);if(!pending.length)return new Set();const records=this.cache.list({includeDeleted:true}),byId=new Map(records.map(r=>[r.id,r])),ids=new Set();for(const op of pending){for(const value of op.result_versions??[]){const row=byId.get(value.id);if(row&&!row.deleted&&row.version<=value.version)ids.add(value.id);}for(const row of records)if(!row.deleted&&row.version===1&&row.type==='bill_entry'&&row.content.sources.some(s=>s.import_id===op.receipt.bill_batch.import_id))ids.add(row.id);}return ids;}
  snapshot(){const c=this.context(),same=r=>r.scope===c.scope&&r.epoch===c.epoch,awaiting=new Set(this.document.operations.filter(o=>same(o)&&o.status!=='completed'&&o.receipt?.undone).map(o=>o.receipt.bill_batch?.import_id));return copy({imports:this.document.imports.filter(same).map(r=>awaiting.has(r.meta.id)?{...r.meta,awaiting_undo:true}:r.meta),operations:this.document.operations.filter(same),reports:this.document.reports.filter(same),cached_pages:this.document.pages.filter(same).map(p=>({import_id:p.data.import_id,revision:p.data.revision,cursor:p.from}))});}
  agentRows(proposals){const c=this.context(),imports=this.snapshot().imports,rows=[];for(const p of proposals.filter(p=>p.kind==='bill_decision')){const meta=imports.find(m=>m.id===p.plan.import_id);if(!meta)continue;for(const page of this.document.pages.filter(x=>x.scope===c.scope&&x.epoch===c.epoch&&x.data.import_id===meta.id&&x.data.revision===meta.revision&&x.data.hash===meta.hash)){const entry=page.data.rows.find(r=>r.row.row_id===p.plan.row.row_id);if(entry&&!rows.some(r=>r.import_id===meta.id&&r.row.row_id===entry.row.row_id))rows.push({import_id:meta.id,revision:meta.revision,hash:meta.hash,row:copy(entry.row),decision:copy(entry.decision)});}}return{imports,rows};}
  #run(fn){const next=this.#serial.then(fn);this.#serial=next.catch(()=>{});return next;}
  async #save(change){const next=copy(this.document);change(next);await this.storage.save(next);this.document=next;this.notify?.();}
  #context(){const c=this.context();if(!c.epoch)fail('INITIAL_SYNC_REQUIRED');return copy(c);}
  #check(c,value){const now=this.context();if(now.scope!==c.scope||now.epoch!==c.epoch||value?.epoch!==undefined&&value.epoch!==c.epoch)fail('SYNC_RESET_REQUIRED');}
  async #remember(c,value){this.#check(c,value);if(!metaValid(value.import))fail('INVALID_BILL_RESPONSE');await this.#save(d=>{const i=d.imports.findIndex(r=>r.scope===c.scope&&r.epoch===c.epoch&&r.meta.id===value.import.id);const row={scope:c.scope,epoch:c.epoch,meta:copy(value.import)};if(i<0)d.imports.push(row);else d.imports[i]=row;});return value.import;}
  async #get(c,path){this.#check(c);const value=await this.request(path);this.#check(c,value);if(value?.epoch!==c.epoch)fail('INVALID_BILL_RESPONSE');return value;}
  action(input){const c=this.#context();return this.#run(async()=>{
    this.#check(c);const {action,id}=input;
    if(action==='list'){
      let cursor=0;const found=[];for(let i=0;i<10000;i++){const p=await this.#get(c,'/v1/bills/imports?'+new URLSearchParams({epoch:c.epoch,cursor,limit:50}));this.#pageCheck(p,cursor,'imports',50);for(const m of p.imports){if(!metaValid(m))fail('INVALID_BILL_RESPONSE');found.push(m);}cursor=p.cursor;if(!p.has_more){await this.#save(d=>{d.imports=d.imports.filter(r=>r.scope!==c.scope||r.epoch!==c.epoch).concat(found.map(meta=>({...c,meta})));});return this.snapshot();}}fail('BILL_PAGING_LIMIT');
    }
    if(action==='get')return this.#remember(c,await this.#get(c,`/v1/bills/imports/${encodeURIComponent(id)}`));
    if(action==='retry'){const op=this.document.operations.find(r=>r.id===id);if(!op||op.scope!==c.scope||op.epoch!==c.epoch)fail('SYNC_RESET_REQUIRED');return this.#execute(op);}
    let path,body={epoch:c.epoch},key;
    if(action==='create'){path='/v1/bills/imports';body={...body,request_id:randomUUID(),attachment_id:input.attachment_id,source:input.source,account_id:input.account_id};key=`create:${input.attachment_id}:${input.account_id}:${input.source}`;}
    else {
      const current=this.document.imports.find(r=>r.scope===c.scope&&r.epoch===c.epoch&&r.meta.id===id)?.meta;
      if(!current)fail('BILL_IMPORT_NOT_FOUND');path=`/v1/bills/imports/${encodeURIComponent(id)}`;
      if(['confirm','refresh','row'].includes(action)){
        if(input.revision!==current.revision||input.hash!==current.hash)fail('BILL_REVISION_CHANGED');body={...body,revision:input.revision,hash:input.hash};
      }
      if(action==='confirm'){body.command_id=randomUUID();path+='/confirm';}
      else if(action==='undo'){body={...body,command_id:randomUUID(),target_command_id:input.target_command_id};path+='/undo';}
      else if(action==='row'){if(input.decision?.action==='create')validatePayload(input.decision.payload);body={...body,request_id:randomUUID(),decision:copy(input.decision)};path+=`/rows/${encodeURIComponent(input.row_id)}`;}
      else if(['cancel','refresh'].includes(action)){body.request_id=randomUUID();path+='/'+action;}
      else fail('INVALID_BILL_ACTION');key=`${action}:${id}:${input.revision??''}:${input.row_id??''}:${input.target_command_id??''}`;
    }
    const pending=this.document.operations.find(r=>r.key===key&&r.scope===c.scope&&r.epoch===c.epoch&&['pending','uncertain','materializing'].includes(r.status));
    if(pending){const prior=copy(pending.body),next=copy(body);delete prior.request_id;delete prior.command_id;delete next.request_id;delete next.command_id;if(commandChecksum(prior)!==commandChecksum(next))fail('UNRESOLVED_ONLINE_OPERATION');return this.#execute(pending);}
    const op={id:randomUUID(),key,action,path,body,...c,status:'pending',created_at:Date.now()};op.checksum=commandChecksum({path,body,scope:c.scope,epoch:c.epoch});await this.#save(d=>d.operations.push(op));return this.#execute(op);
  });}
  #pageCheck(p,cursor,key,limit){if(!Array.isArray(p?.[key])||p[key].length>limit||!integer(p.cursor)||p.cursor!==cursor+p[key].length||typeof p.has_more!=='boolean'||p.has_more&&p.cursor<=cursor||Buffer.byteLength(JSON.stringify(p))>512*1024)fail('INVALID_BILL_PAGE');}
  async #execute(original){let op=this.document.operations.find(r=>r.id===original.id);this.#check(op);if(op.status==='completed')return copy(op.receipt);try{
    let receipt=op.receipt;
    if(!receipt||receipt.bill_batch&&!receipt.undone){const previous=receipt;receipt=await this.request(op.path,op.body);if(previous){const before=copy(previous),after=copy(receipt);delete before.undone;delete after.undone;if(commandChecksum(before)!==commandChecksum(after))fail('INVALID_BILL_RECEIPT');}this.#check(op,receipt);await this.#save(d=>{const r=d.operations.find(r=>r.id===op.id);r.receipt=copy(receipt);r.status=receipt.bill_batch?'materializing':'pending';});}
    if(receipt.bill_batch){
      if(receipt.command_id!==op.body.command_id||!['completed','undone'].includes(receipt.status)||!integer(receipt.bill_batch.record_count)||receipt.bill_batch.record_count>50000)fail('INVALID_BILL_RECEIPT');
      let cursor=0;const records=[],ids=new Set();for(let i=0;;i++){
        if(i>=10000)fail('BILL_PAGING_LIMIT');const p=await this.#get(op,`/v1/bills/commands/${encodeURIComponent(receipt.command_id)}/records?`+new URLSearchParams({epoch:op.epoch,cursor,limit:200}));this.#pageCheck(p,cursor,'records',200);if(p.command_id!==receipt.command_id)fail('INVALID_BILL_PAGE');
        for(const r of p.records){validateRecord(r);if(!['bill_account','bill_entry'].includes(r.type)||ids.has(r.id))fail('INVALID_BILL_PAGE');ids.add(r.id);records.push(r);}cursor=p.cursor;if(!p.has_more)break;
      }
      if(records.length!==receipt.bill_batch.record_count)fail('INVALID_BILL_RECEIPT');this.#check(op);await this.#save(d=>{d.operations.find(r=>r.id===op.id).result_versions=records.map(r=>({id:r.id,version:r.version}));});
      if(receipt.undone){
        const shadow=await this.#shadowPull(op),current=shadow.list({includeDeleted:true}),byId=new Map(current.map(r=>[r.id,r]));for(const record of records){const value=byId.get(record.id);if(!value||value.version<=record.version)fail('BILL_CURRENT_STATE_INCOMPLETE');}
        await this.cache.applyRecords(current,{epoch:op.epoch});this.drafts.acceptRecords(current);
      }else{await this.cache.applyRecords(records,{epoch:op.epoch});this.drafts.acceptRecords(records);}
    }else if(receipt.import)await this.#remember(op,receipt);else fail('INVALID_BILL_RESPONSE');
    await this.#save(d=>{const r=d.operations.find(r=>r.id===op.id);r.status='completed';r.error=null;});
    if(receipt.bill_batch)try{await this.#remember(op,await this.#get(op,`/v1/bills/imports/${encodeURIComponent(receipt.bill_batch.import_id)}`));}catch{}
    return copy(receipt);
  }catch(error){await this.#save(d=>{const r=d.operations.find(r=>r.id===op.id);if(r.status!=='completed'){r.status=r.receipt?.bill_batch?'materializing':error.status>=400&&error.status<500?'failed':'uncertain';r.error=error.code??error.message;}});throw error;}}
  async #shadowPull(binding,{bootstrap=false}={}){
    const shadow=await ServerCache.open({storage:{load:async()=>bootstrap?{schema_version:1,epoch:null,cursor:0,records:[]}:{schema_version:1,epoch:this.cache.epoch,cursor:this.cache.cursor,records:this.cache.list({includeDeleted:true})},save:async()=>{}}});
    const result=await shadow.pull(async({epoch,cursor,limit})=>{const now=this.context();if(now.scope!==binding.scope||(!bootstrap&&now.epoch!==binding.epoch))fail('SYNC_RESET_REQUIRED');const page=await this.request('/v1/sync/pull?'+new URLSearchParams({cursor,limit,...(epoch?{epoch}:{})}));if(this.context().scope!==binding.scope||(!bootstrap&&page.epoch!==binding.epoch))fail('SYNC_RESET_REQUIRED');return page;},{maxPages:10000});if(result.has_more)fail('SYNC_PAGING_LIMIT');return shadow;
  }
  prepareSync(){return this.#run(async()=>{const c=this.context(),pending=this.document.operations.filter(r=>r.scope===c.scope&&['pending','uncertain','materializing'].includes(r.status));if(!c.epoch&&pending.length){const shadow=await this.#shadowPull(c,{bootstrap:true});if(this.context().scope!==c.scope)fail('SYNC_RESET_REQUIRED');const records=shadow.list({includeDeleted:true});await this.cache.applyRecords(records,{epoch:shadow.epoch});this.drafts.acceptRecords(records);}const now=this.context();for(const op of pending.filter(r=>r.epoch===now.epoch))await this.#execute(op);});}
  resume(){return this.#run(async()=>{const c=this.#context();for(const op of this.document.operations.filter(r=>r.scope===c.scope&&r.epoch===c.epoch&&['pending','uncertain','materializing'].includes(r.status)))await this.#execute(op);});}
  page({id,revision,hash,cursor=0,cached=false}){const c=this.#context();return this.#run(async()=>{this.#check(c);const prior=this.document.pages.find(p=>p.scope===c.scope&&p.epoch===c.epoch&&p.data.import_id===id&&p.data.revision===revision&&p.from===cursor);if(cached){if(!prior||prior.data.hash!==hash)fail('BILL_PAGE_NOT_CACHED');return copy(prior.data);}
    const p=await this.#get(c,`/v1/bills/imports/${encodeURIComponent(id)}/rows?`+new URLSearchParams({epoch:c.epoch,revision,cursor,limit:200}));this.#pageCheck(p,cursor,'rows',200);if(p.import_id!==id||p.revision!==revision||p.hash!==hash)fail('INVALID_BILL_PAGE');const ids=new Set();for(const r of p.rows){validateBillRawRow(r.row);if(ids.has(r.row.row_id)||!Array.isArray(r.issues)||!Array.isArray(r.candidates)||!['create','link','exclude','pending'].includes(r.decision?.action))fail('INVALID_BILL_PAGE');ids.add(r.row.row_id);if(r.decision.action==='create')validatePayload(r.decision.payload);}
    await this.#save(d=>{d.pages=d.pages.filter(x=>!(x.scope===c.scope&&x.epoch===c.epoch&&x.data.import_id===id&&x.data.revision===revision&&x.from===cursor));d.pages.push({...c,from:cursor,data:copy(p)});});return p;
  });}
  report({month,currency,cached=false}){const c=this.#context();return this.#run(async()=>{this.#check(c);if(!/^\d{4}-\d{2}$/.test(month)||!['CNY','USD','EUR','HKD','JPY'].includes(currency))fail('INVALID_BILL_REPORT');const old=this.document.reports.find(r=>r.scope===c.scope&&r.epoch===c.epoch&&r.month===month&&r.currency===currency);if(cached){if(!old)fail('BILL_PAGE_NOT_CACHED');return copy(old);}const data=await this.#get(c,'/v1/bills/report?'+new URLSearchParams({month,currency}));if(!Array.isArray(data.currencies)||!Array.isArray(data.categories)||!integer(data.pending_rows)||!Array.isArray(data.pending_currencies))fail('INVALID_BILL_RESPONSE');const saved={...c,month,currency,saved_at:Date.now(),data};await this.#save(d=>{d.reports=d.reports.filter(r=>!(r.scope===c.scope&&r.epoch===c.epoch&&r.month===month&&r.currency===currency));d.reports.push(saved);});return copy(saved);});}
  sources({id,cursor=0,cached=false}){const c=this.#context();return this.#run(async()=>{this.#check(c);const prior=this.document.sources.find(p=>p.scope===c.scope&&p.epoch===c.epoch&&p.id===id&&p.from===cursor);if(cached){if(!prior)fail('BILL_PAGE_NOT_CACHED');return copy(prior.data);}const p=await this.#get(c,`/v1/bills/entries/${encodeURIComponent(id)}/sources?`+new URLSearchParams({epoch:c.epoch,cursor,limit:200}));this.#pageCheck(p,cursor,'rows',200);await this.#save(d=>{d.sources=d.sources.filter(x=>!(x.scope===c.scope&&x.epoch===c.epoch&&x.id===id&&x.from===cursor));d.sources.push({...c,id,from:cursor,data:copy(p)});});return p;});}
}
