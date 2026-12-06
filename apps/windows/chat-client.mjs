import { randomUUID, createHash } from 'node:crypto';
import { isDeepStrictEqual } from 'node:util';
import { validateChatEntity } from './shared.mjs';

const copy = value => structuredClone(value);
const id = value => typeof value === 'string' && /^[A-Za-z0-9_-]{1,100}$/.test(value);
const textBytes = text => Buffer.byteLength(text, 'utf8');
const problem = code => { throw Object.assign(Error(code), { code }); };
const safeError = error => /^[A-Z][A-Z0-9_]{1,80}$/.test(error?.code ?? error?.message ?? '') ? error.code ?? error.message : 'CHAT_NETWORK_UNAVAILABLE';
const equal = isDeepStrictEqual;
const terminals = new Set(['completed','failed','cancelled','interrupted']);
const permanent = new Set(['UNAUTHORIZED','FORBIDDEN','CLIENT_UPGRADE_REQUIRED','SYNC_RESET_REQUIRED','CURSOR_AHEAD','CHAT_PROTOCOL_UNSUPPORTED','INVALID_CHAT_PAGE','INVALID_CHAT_ENTITY','INVALID_CHAT_RECEIPT','CHAT_HISTORY_CHANGED']);
const validateDraft = draft => {
  if (!id(draft.conversation_id) || typeof draft.title !== 'string' || !draft.title.trim() || draft.title.length > 120 || textBytes(draft.title)>512 || typeof draft.text !== 'string' || textBytes(draft.text)>16384 || !(draft.provider_id===null || id(draft.provider_id)) || !Array.isArray(draft.attachments) || draft.attachments.length>8 || new Set(draft.attachments).size!==draft.attachments.length || draft.attachments.some(x=>!/^[a-f0-9]{64}$/.test(x))) problem('INVALID_CHAT_INPUT');
};

/** Durable, server/epoch scoped chat. Changes are a resumable streaming transport. */
export class ChatClient {
  constructor({ database, context, request, attachments=()=>null, notify=()=>{} }) {
    this.database=database;this.db=database.db;this.context=context;this.request=request;this.attachments=attachments;this.notify=notify;
    this.running=null;this.closed=false;this.status={online:false,syncing:false,error:null,last_sync:null};
  }
  connection(scope=this.context().scope) { const row=this.db.prepare('SELECT * FROM chat_connections WHERE scope=?').get(scope);return row?{...row,providers:JSON.parse(row.providers_json??'[]'),capability:JSON.parse(row.capability_json??'null')}:{scope,epoch:null,cursor:0,providers:[],capability:null}; }
  #context() { const c=this.context();if(!c.configured)problem('IMPORT_CREDENTIALS');if(!c.epoch)problem('INITIAL_SYNC_REQUIRED');return {scope:c.scope,epoch:c.epoch}; }
  #guard(c) { const now=this.context();if(now.scope!==c.scope||now.epoch!==c.epoch||!now.configured)problem('CHAT_HISTORY_CHANGED'); }
  #rows(kind, c={scope:this.context().scope,epoch:this.connection().epoch??this.context().epoch??''}) {return this.db.prepare('SELECT body_json FROM chat_entities WHERE scope=? AND epoch=? AND kind=? ORDER BY id').all(c.scope,c.epoch,kind).map(r=>JSON.parse(r.body_json));}
  #drafts(c) {return this.db.prepare('SELECT body_json,saved_at FROM chat_drafts WHERE scope=? AND epoch=? ORDER BY saved_at DESC').all(c.scope,c.epoch).map(r=>({...JSON.parse(r.body_json),saved_at:r.saved_at}));}
  #requests(c) {return this.db.prepare('SELECT * FROM chat_requests WHERE scope=? AND epoch=? ORDER BY created_at,rowid').all(c.scope,c.epoch).map(r=>({...r,body:JSON.parse(r.body_json),result:r.result_json?JSON.parse(r.result_json):null}));}
  snapshot() {
    const ctx=this.context(),conn=this.connection(),epoch=conn.epoch??ctx.epoch??'',c={scope:ctx.scope,epoch};
    const drafts=this.#drafts(c),unbound=epoch?this.#drafts({scope:ctx.scope,epoch:''}):[];
    const runRows=this.#rows('run',c);const requests=this.#requests(c).map(({request_id,kind,state,error,body,created_at,result,path})=>({request_id,kind,state,error,body,created_at,result,conversation_id:kind==='create'?body.conversation_id:kind==='send'?path.split('/')[4]:runRows.find(r=>r.id===path.split('/')[4])?.conversation_id??null}));
    const retained=this.db.prepare('SELECT epoch FROM chat_drafts WHERE scope=? AND epoch<>? UNION SELECT epoch FROM chat_entities WHERE scope=? AND epoch<>? UNION SELECT epoch FROM chat_requests WHERE scope=? AND epoch<>?').all(c.scope,epoch,c.scope,epoch,c.scope,epoch);
    return {epoch,cursor:conn.cursor,supported:[1,2].includes(conn.capability?.version),protocol_version:conn.capability?.version??null,providers:conn.providers,conversations:this.#rows('conversation',c).sort((a,b)=>b.updated_at-a.updated_at),messages:this.#rows('message',c).sort((a,b)=>a.seq-b.seq),runs:this.#rows('run',c),drafts:[...drafts,...unbound.filter(d=>!drafts.some(x=>x.conversation_id===d.conversation_id))],requests,status:copy(this.status),history_changed:Boolean(conn.epoch&&ctx.epoch&&conn.epoch!==ctx.epoch),retained_epochs:retained.filter(r=>r.epoch)};
  }
  saveDraft(input={}) {
    const scope=input.server_scope??this.context().scope,epoch=input.epoch??this.context().epoch??'',conversation_id=input.conversation_id??randomUUID();if(typeof scope!=='string'||typeof epoch!=='string'||epoch.length>100||(scope!==this.context().scope&&!this.db.prepare('SELECT 1 FROM chat_connections WHERE scope=?').get(scope)))problem('CHAT_HISTORY_CHANGED');
    const prior=this.db.prepare('SELECT body_json FROM chat_drafts WHERE scope=? AND epoch=? AND conversation_id=?').get(scope,epoch,conversation_id);
    const previous=prior?JSON.parse(prior.body_json):{};
    const draft={conversation_id,title:input.title??previous.title??'新对话',text:input.text??previous.text??'',attachments:input.attachments??previous.attachments??[],provider_id:input.provider_id??previous.provider_id??null,revision:(previous.revision??0)+1};validateDraft(draft);
    const saved_at=Date.now();this.database.chatTransaction(db=>db.prepare('INSERT INTO chat_drafts VALUES(?,?,?,?,?) ON CONFLICT(scope,epoch,conversation_id) DO UPDATE SET body_json=excluded.body_json,saved_at=excluded.saved_at').run(scope,epoch,conversation_id,JSON.stringify(draft),saved_at));
    this.notify();return {...copy(draft),saved_at};
  }
  #queue(c,kind,path,body) {
    const old=this.db.prepare('SELECT * FROM chat_requests WHERE scope=? AND epoch=? AND request_id=?').get(c.scope,c.epoch,body.request_id);
    if(old){if(old.kind!==kind||old.path!==path||old.body_json!==JSON.stringify(body))problem('IDEMPOTENCY_CONFLICT');return;}
    this.db.prepare('INSERT INTO chat_requests VALUES(?,?,?,?,?,?,?,?,?,?)').run(c.scope,c.epoch,body.request_id,kind,path,JSON.stringify(body),'pending',null,null,Date.now());
  }
  send({conversation_id,revision}) {
    const c=this.#context(),conn=this.connection(c.scope);if(conn.epoch!==c.epoch)problem('CHAT_HISTORY_CHANGED');if(![1,2].includes(conn.capability?.version))problem('CHAT_PROTOCOL_UNSUPPORTED');
    const row=this.db.prepare('SELECT body_json FROM chat_drafts WHERE scope=? AND epoch=? AND conversation_id=?').get(c.scope,c.epoch,conversation_id);if(!row)problem('CHAT_DRAFT_NOT_FOUND');const draft=JSON.parse(row.body_json);validateDraft(draft);if(draft.revision!==revision)problem('CHAT_DRAFT_CHANGED');if(!draft.text.trim()&&!draft.attachments.length)problem('INVALID_CHAT_INPUT');
    const provider=conn.providers.find(p=>p.id===draft.provider_id);if(!provider?.configured)problem('PROVIDER_NOT_CONFIGURED');
    if(this.#rows('run',c).some(r=>r.conversation_id===conversation_id&&!terminals.has(r.status))||this.#requests(c).some(r=>r.kind==='send'&&r.path===`/v1/chat/conversations/${conversation_id}/messages`&&['pending','uncertain'].includes(r.state)))problem('CHAT_BUSY');
    const request_id=randomUUID(),message_id=randomUUID(),run_id=randomUUID();
    this.database.chatTransaction(db=>{
      if(!this.#rows('conversation',c).some(r=>r.id===conversation_id))this.#queue(c,'create','/v1/chat/conversations',{epoch:c.epoch,request_id:'create-'+createHash('sha256').update(conversation_id).digest('hex'),conversation_id,title:draft.title});
      this.#queue(c,'send',`/v1/chat/conversations/${conversation_id}/messages`,{epoch:c.epoch,request_id,message_id,run_id,provider_id:draft.provider_id,text:draft.text,attachments:draft.attachments});
      db.prepare('UPDATE chat_drafts SET body_json=?,saved_at=? WHERE scope=? AND epoch=? AND conversation_id=?').run(JSON.stringify({...draft,text:'',attachments:[],revision:draft.revision+1}),Date.now(),c.scope,c.epoch,conversation_id);
    });this.notify();return {request_id,message_id,run_id,conversation_id};
  }
  action({kind,run_id,provider_id,request_id=randomUUID()}) {
    const c=this.#context();if(!['cancel','retry'].includes(kind)||!id(run_id)||!id(request_id))problem('INVALID_CHAT_INPUT');if(this.connection().epoch!==c.epoch)problem('CHAT_HISTORY_CHANGED');
    const run=this.#rows('run',c).find(r=>r.id===run_id);if(!run)problem('CHAT_RUN_NOT_FOUND');
    if(kind==='retry'&&run.error?.code==='CHAT_CONTEXT_CHANGED')problem('CHAT_CONTEXT_CHANGED');
    if(kind==='retry'&&!['failed','cancelled','interrupted'].includes(run.status))problem('CHAT_RETRY_NOT_ALLOWED');
    const body={epoch:c.epoch,request_id,...(kind==='retry'?{run_id:randomUUID(),provider_id:provider_id??run.provider_id}:{})};
    this.database.chatTransaction(()=>this.#queue(c,kind,`/v1/chat/runs/${run_id}/${kind}`,body));this.notify();return {request_id};
  }
  retryRequest({request_id}) {const c=this.#context();this.database.chatTransaction(db=>{const row=db.prepare('SELECT * FROM chat_requests WHERE scope=? AND epoch=? AND request_id=?').get(c.scope,c.epoch,request_id);if(!row)problem('CHAT_REQUEST_NOT_FOUND');if(row.state==='completed')return;db.prepare("UPDATE chat_requests SET state='pending',error=NULL WHERE scope=? AND epoch=? AND request_id=?").run(c.scope,c.epoch,request_id);});this.notify();}
  resetHistory() {const c=this.#context();this.database.chatTransaction(db=>db.prepare('INSERT INTO chat_connections VALUES(?,?,0,NULL,NULL) ON CONFLICT(scope) DO UPDATE SET epoch=excluded.epoch,cursor=0,providers_json=NULL,capability_json=NULL').run(c.scope,c.epoch));this.status.error=null;this.notify();}
  retainedDrafts({epoch}) {const scope=this.context().scope;if(typeof epoch!=='string'||epoch.length>100)problem('INVALID_CHAT_INPUT');const c={scope,epoch};return {epoch,drafts:this.#drafts(c),conversations:this.#rows('conversation',c),messages:this.#rows('message',c).sort((a,b)=>a.seq-b.seq),requests:this.#requests(c).map(({body,kind,state,error})=>({body,kind,state,error}))};}
  #applyPage(c,page) {
    const conn=this.connection(c.scope);if(page?.epoch!==c.epoch)problem('SYNC_RESET_REQUIRED');if(!Number.isSafeInteger(page.cursor)||page.cursor<conn.cursor||typeof page.has_more!=='boolean'||!Array.isArray(page.changes)||page.changes.length>100||textBytes(JSON.stringify(page))>512*1024)problem('INVALID_CHAT_PAGE');
    let sequence=conn.cursor;const validated=[];
    for(const change of page.changes){if(!Number.isSafeInteger(change.seq)||change.seq<=sequence||change.seq>page.cursor||!['conversation','message','run'].includes(change.kind))problem('INVALID_CHAT_PAGE');sequence=change.seq;try{validateChatEntity(change.kind,change.entity);}catch{problem('INVALID_CHAT_ENTITY');}validated.push(change);}
    if((page.changes.length&&sequence!==page.cursor)||(!page.changes.length&&(page.cursor!==conn.cursor||page.has_more)))problem('INVALID_CHAT_PAGE');
    this.#guard(c);this.database.chatTransaction(db=>{
      for(const {kind,entity} of validated){const prior=db.prepare('SELECT version,body_json FROM chat_entities WHERE scope=? AND epoch=? AND kind=? AND id=?').get(c.scope,c.epoch,kind,entity.id);if(prior?.version===entity.version&&!equal(JSON.parse(prior.body_json),entity))problem('INVALID_CHAT_ENTITY');if(!prior||entity.version>prior.version)db.prepare('INSERT INTO chat_entities VALUES(?,?,?,?,?,?) ON CONFLICT(scope,epoch,kind,id) DO UPDATE SET version=excluded.version,body_json=excluded.body_json').run(c.scope,c.epoch,kind,entity.id,entity.version,JSON.stringify(entity));}
      db.prepare('UPDATE chat_connections SET cursor=? WHERE scope=? AND epoch=?').run(page.cursor,c.scope,c.epoch);
    });this.notify();
  }
  async #pull(c) {for(let page=0;page<10000;page++){this.#guard(c);const cursor=this.connection(c.scope).cursor;const result=await this.request('/v1/chat/changes?'+new URLSearchParams({epoch:c.epoch,cursor,limit:100}),undefined,c.scope);this.#applyPage(c,result);if(!result.has_more)return;}problem('CHAT_PAGING_LIMIT');}
  async sync() {
    if(this.closed)return;if(this.running)return this.running;
    this.running=this.#sync().finally(()=>{this.running=null;});return this.running;
  }
  async #sync() {
    const current=this.context();if(!current.configured||!current.epoch)return;const c=this.#context();this.status.syncing=true;this.notify();
    try {
      const caps=await this.request('/v1/capabilities',undefined,c.scope);this.#guard(c);const conn=this.connection(c.scope);if(conn.epoch&&conn.epoch!==c.epoch)problem('CHAT_HISTORY_CHANGED');
      this.database.chatTransaction(db=>db.prepare('INSERT INTO chat_connections VALUES(?,?,0,NULL,?) ON CONFLICT(scope) DO UPDATE SET capability_json=excluded.capability_json').run(c.scope,c.epoch,JSON.stringify(caps.chat??null)));
      if(![1,2].includes(caps.chat?.version))problem('CHAT_PROTOCOL_UNSUPPORTED');
      const catalog=await this.request('/v1/chat/providers?'+new URLSearchParams({epoch:c.epoch}),undefined,c.scope);this.#guard(c);
      if(catalog.epoch!==c.epoch||!Array.isArray(catalog.providers)||catalog.providers.length>100)problem('INVALID_PROVIDER_CATALOG');
      const providers=catalog.providers.map(p=>{if(!id(p.id)||typeof p.name!=='string'||p.name.length>200||typeof p.configured!=='boolean'||p.capabilities?.text!==true||typeof p.capabilities?.tools!=='boolean'||typeof p.capabilities?.attachments!=='boolean')problem('INVALID_PROVIDER_CATALOG');return {id:p.id,name:p.name,configured:p.configured,capabilities:{text:true,attachments:p.capabilities.attachments,tools:p.capabilities.tools},...Object.fromEntries(['kind','model','status'].filter(k=>typeof p[k]==='string').map(k=>[k,p[k].slice(0,200)]))};});
      if(new Set(providers.map(p=>p.id)).size!==providers.length)problem('INVALID_PROVIDER_CATALOG');this.database.chatTransaction(db=>db.prepare('UPDATE chat_connections SET providers_json=? WHERE scope=? AND epoch=?').run(JSON.stringify(providers),c.scope,c.epoch));
      await this.#pull(c);
      for(const row of this.#requests(c).filter(r=>['pending','uncertain'].includes(r.state))){
        this.#guard(c);
        if(row.kind==='send'){
          const conversation_id=row.path.split('/')[4];const create=this.#requests(c).find(r=>r.kind==='create'&&r.body.conversation_id===conversation_id);if(create&&create.state!=='completed')continue;
          if(row.body.attachments.some(key=>!this.attachments()?.ready(key)))continue;
        }
        try {
          const result=await this.request(row.path,row.body,c.scope);this.#guard(c);
          const expected={epoch:c.epoch,request_id:row.request_id};
          if(row.kind==='create')expected.conversation_id=row.body.conversation_id;
          else if(row.kind==='cancel')expected.run_id=row.path.split('/')[4];
          else {expected.run_id=row.body.run_id;expected.conversation_id=row.kind==='send'?row.path.split('/')[4]:this.#rows('run',c).find(r=>r.id===row.path.split('/')[4])?.conversation_id;if(row.kind==='send')expected.message_id=row.body.message_id;}
          const keys=['epoch','request_id',...(row.kind==='create'?['conversation_id']:row.kind==='cancel'?['run_id']:['conversation_id','run_id','message_id','assistant_message_id'])];
          if(!result||Object.keys(result).length!==keys.length||Object.keys(result).some(k=>!keys.includes(k))||keys.some(k=>k!=='epoch'&&!id(result[k]))||Object.entries(expected).some(([k,value])=>result[k]!==value))problem('INVALID_CHAT_RECEIPT');
          this.database.chatTransaction(db=>db.prepare("UPDATE chat_requests SET state='completed',error=NULL,result_json=? WHERE scope=? AND epoch=? AND request_id=?").run(JSON.stringify(result),c.scope,c.epoch,row.request_id));
        } catch(error){const err=safeError(error);const needsReview=error.status>=400&&error.status<500&&![401,403,408,429].includes(error.status);this.database.chatTransaction(db=>db.prepare('UPDATE chat_requests SET state=?,error=? WHERE scope=? AND epoch=? AND request_id=?').run(needsReview?'needs_review':'uncertain',err,c.scope,c.epoch,row.request_id));if(permanent.has(err)||!needsReview)throw error;}
      }
      await this.#pull(c);this.status.online=true;this.status.error=null;this.status.last_sync=Date.now();
      const files=this.#rows('message',c).flatMap(m=>m.attachments);if(files.length&&this.attachments()){await this.attachments().refresh();await this.attachments().cacheReferences(files);}
    }catch(error){this.status.online=false;this.status.error=safeError(error);throw error;}finally{this.status.syncing=false;this.notify();}
  }
  async probe({provider_id}) {const c=this.#context();if(!id(provider_id))problem('INVALID_CHAT_INPUT');const result=await this.request(`/v1/chat/providers/${provider_id}/probe`,{epoch:c.epoch,request_id:randomUUID()},c.scope);this.#guard(c);return result.result;}
  async close(){this.closed=true;await this.running?.catch(()=>{});}
}
