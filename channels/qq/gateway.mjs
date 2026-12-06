import {DatabaseSync} from 'node:sqlite';
import {createHash,randomBytes} from 'node:crypto';
import {Backend,OneBot,GatewayError,fail,localUrl} from './http.mjs';

export const hash=x=>createHash('sha256').update(typeof x==='string'||Buffer.isBuffer(x)?x:JSON.stringify(x)).digest('hex');
export const bindingHash=c=>hash(Object.fromEntries(Object.keys(c).sort().map(k=>[k,c[k]])));
const id=(...parts)=>'qq-'+hash(parts).slice(0,56);
const pages=text=>{const chars=Array.from(text),out=[];for(let i=0;i<chars.length;i+=700)out.push(chars.slice(i,i+700).join(''));return out.length?out:['（无正文）'];};
const terminal=new Set(['completed','failed','cancelled','interrupted']);
const HELP='鲸鲸 QQ：直接输入文字或链接聊天。\n/新对话\n/查看 草案ID（逐页核对）\n/下一页 核对编号 页码\n/确认 核对编号\n/取消 核对编号\n/撤销 核对编号（确认后重新查看，72小时内以服务器判断为准）\n/提醒 开启|关闭 全部|日程|节点\n/状态\nQQ 暂不接收文件/图片/语音；账单整批确认请用客户端。';
export function validateConfig(c){
  for(const k of ['selfQQ','ownerQQ'])if(typeof c[k]!=='string'||!/^\d{5,12}$/.test(c[k])||!Number.isSafeInteger(Number(c[k])))fail('INVALID_QQ_BINDING');
  if(c.ownerQQ===c.selfQQ)fail('SAME_QQ_BINDING');
  for(const k of ['backendToken','onebotToken','webhookSecret'])if(typeof c[k]!=='string'||c[k].length<24||c[k].length>4096||/[\r\n]/.test(c[k]))fail('INVALID_SECRET');
  for(const k of ['epoch','providerId'])if(typeof c[k]!=='string'||!c[k]||c[k].length>100)fail('INVALID_BACKEND_CONFIG');
  localUrl(c.backendUrl);localUrl(c.onebotUrl);return c;
}
export class Gateway {
  constructor(path,config,{backend,transport,clock=Date.now,rateLimit=30,sendIntervalMs=1000}={}){
    this.config=validateConfig(config);this.clock=clock;this.rateLimit=rateLimit;this.sendIntervalMs=sendIntervalMs;this.backend=backend??new Backend(config);this.transport=transport??new OneBot(config);
    this.db=new DatabaseSync(path);this.db.exec('PRAGMA journal_mode=WAL; PRAGMA synchronous=FULL; PRAGMA busy_timeout=5000; CREATE TABLE IF NOT EXISTS objects(kind TEXT NOT NULL,id TEXT NOT NULL,json TEXT NOT NULL,PRIMARY KEY(kind,id));');
    const binding=bindingHash(config),old=this.get('meta','binding');
    if(old&&old.hash!==binding){this.db.close();fail('BINDING_CHANGED_NEW_DIRECTORY_REQUIRED');}
    this.put('meta','binding',{hash:binding});
    for(const row of this.all('outbox'))if(row.state==='sending'){row.state='uncertain';row.error='RESTART_DURING_SEND';this.put('outbox',row.id,row);}
  }
  get(kind,key){const row=this.db.prepare('SELECT json FROM objects WHERE kind=? AND id=?').get(kind,key);return row?JSON.parse(row.json):null;}
  all(kind){return this.db.prepare('SELECT json FROM objects WHERE kind=? ORDER BY rowid').all(kind).map(x=>JSON.parse(x.json));}
  put(kind,key,value){this.db.prepare('INSERT INTO objects VALUES(?,?,?) ON CONFLICT(kind,id) DO UPDATE SET json=excluded.json').run(kind,key,JSON.stringify(value));return value;}
  tx(fn){this.db.exec('BEGIN IMMEDIATE');try{const result=fn();this.db.exec('COMMIT');return result;}catch(e){this.db.exec('ROLLBACK');throw e;}}
  close(){this.db.close();}
  async verify(){const actor=await this.backend.verify(),old=this.get('meta','actor');if(old&&old.id!==actor)fail('BACKEND_ACTOR_CHANGED',503);this.put('meta','actor',{id:actor});await this.transport.verify();}
  accept(e){
    if(!e||e.post_type!=='message'||e.message_type!=='private'||e.sub_type!=='friend'||String(e.self_id)!==this.config.selfQQ||String(e.user_id)!==this.config.ownerQQ)fail('OWNER_PRIVATE_ONLY',403);
    if(!Number.isSafeInteger(e.message_id)||!Number.isSafeInteger(e.time))fail('INVALID_EVENT');
    let text,unsupported=false;
    if(Array.isArray(e.message)){unsupported=e.message.some(x=>x?.type!=='text'||typeof x.data?.text!=='string');text=unsupported?'':e.message.map(x=>x.data.text).join('');}
    else if(typeof e.message==='string'){text=e.message;unsupported=/\[CQ:/.test(text);}
    else fail('INVALID_MESSAGE');
    if(Buffer.byteLength(text)>16000)fail('MESSAGE_TOO_LARGE',413);
    const key=id(e.self_id,e.user_id,e.message_id),fingerprint=hash({time:e.time,message:e.message}),old=this.get('event',key);
    if(old){if(old.fingerprint!==fingerprint)fail('EVENT_ID_CONFLICT',409);return old;}
    if(Math.abs(this.clock()-e.time*1000)>300000)fail('STALE_EVENT',409);
    const all=this.all('event');if(all.filter(x=>x.status!=='done'&&x.status!=='failed').length>=1000)fail('QUEUE_FULL',429);
    if(all.filter(x=>x.received>this.clock()-60000).length>=this.rateLimit)fail('RATE_LIMIT',429);
    return this.put('event',key,{id:key,fingerprint,received:this.clock(),time:e.time,text:text.trim(),unsupported,status:'queued',attempts:0,next:0});
  }
  enqueue(key,text,extra={}){
    const parts=pages(text);if(parts.length>200)fail('OUTPUT_TOO_LARGE');
    for(let n=0;n<parts.length;n++){const oid=key+':'+n;if(!this.get('outbox',oid))this.put('outbox',oid,{id:oid,batch:key,part:n,text:`[${n+1}/${parts.length}] ${parts[n]}`,state:'pending',attempts:0,next:0,created:this.clock(),...extra});}
  }
  batchAccepted(batch){const rows=this.all('outbox').filter(x=>x.batch===batch);return rows.length>0&&rows.every(x=>x.state==='accepted');}
  complete(e,text){this.tx(()=>{this.enqueue(e.id,text);e.status='done';this.put('event',e.id,e);});}
  async tick(){
    if(this.busy)return;this.busy=true;
    try{
      await this.verify();
      for(const e of this.all('event').filter(e=>!['done','failed'].includes(e.status)&&e.next<=this.clock()).slice(0,50)){
        try{await this.process(e);}catch(error){
          const code=error instanceof GatewayError?error.code:'UPSTREAM_UNAVAILABLE';
          if(code==='CHAT_BUSY'){e.next=this.clock()+2000;this.put('event',e.id,e);continue;}
          // Backend request IDs are fixed before the call: lost receipts may safely retry.
          const transient=!(error instanceof GatewayError)||error.status>=500;
          e.attempts++;e.error=code;
          if(transient&&e.attempts<8){e.next=this.clock()+Math.min(60000,1000*2**e.attempts);this.put('event',e.id,e);}
          else this.complete(e,`操作未完成：${code}。未把失败当成功；发送 /状态 查看。需要继续时先检查客户端结果。`);
        }
      }
      await this.planReminders();
      await this.flush();
      this.put('meta','health',{at:this.clock(),ok:true});
    }catch(error){this.put('meta','health',{at:this.clock(),ok:false,code:error instanceof GatewayError?error.code:'UPSTREAM_UNAVAILABLE'});}
    finally{this.busy=false;}
  }
  async process(e){
    if(e.unsupported){this.complete(e,'QQ 首版只接收文字和链接，文件、图片和语音请使用鲸鲸客户端。');return;}
    if(!e.text||e.text==='/帮助'){this.complete(e,HELP);return;}
    if(e.intent){await this.executeIntent(e);return;}
    const tokens=e.text.split(/\s+/),cmd=tokens[0];
    if(cmd==='/状态'){const out=this.all('outbox');this.complete(e,JSON.stringify({提醒:this.get('meta','rules')??{event:false,checkpoint:false},发送状态:out.reduce((r,x)=>(r[x.state]=(r[x.state]??0)+1,r),{}),说明:'accepted 仅表示渠道受理；没有已读证据。uncertain 需人工核对，禁止自动重发。'}));return;}
    if(cmd==='/提醒'){
      if(tokens.length!==3||!['开启','关闭'].includes(tokens[1])||!['全部','日程','节点'].includes(tokens[2])){this.complete(e,HELP);return;}
      this.tx(()=>{const rules=this.get('meta','rules')??{};for(const kind of tokens[2]==='全部'?['event','checkpoint']:[tokens[2]==='日程'?'event':'checkpoint'])if(!rules[kind]||rules[kind].enabled!==(tokens[1]==='开启'))rules[kind]={enabled:tokens[1]==='开启',since:this.clock()};this.put('meta','rules',rules);this.enqueue(e.id,`已${tokens[1]}${tokens[2]} QQ 提醒。Windows/Android 本地提醒仍独立运行。`);e.status='done';this.put('event',e.id,e);});return;
    }
    if(cmd==='/新对话'){this.tx(()=>{this.put('meta','conversation',{id:id(e.id,'conversation')});this.enqueue(e.id,'已切换新对话。此前草案仍可按编号核对；未取消正在进行的旧对话。');e.status='done';this.put('event',e.id,e);});return;}
    if(cmd==='/查看'&&tokens.length===2){await this.review(e,tokens[1]);return;}
    if(cmd==='/下一页'&&tokens.length===3){this.nextPage(e,tokens[1],Number(tokens[2]));return;}
    if(['/确认','/取消','/撤销'].includes(cmd)&&tokens.length===2){await this.authorize(e,tokens[1],{'/确认':'confirm','/取消':'cancel','/撤销':'undo'}[cmd]);return;}
    if(cmd.startsWith('/')||['确认','取消','撤销'].includes(e.text)){this.complete(e,HELP);return;}
    if(!e.chat){const conversation=this.get('meta','conversation')??{id:id('first-conversation')};this.put('meta','conversation',conversation);e.chat={cid:conversation.id,request:{epoch:this.config.epoch,request_id:id(e.id,'send'),message_id:id(e.id,'message'),run_id:id(e.id,'run'),provider_id:this.config.providerId,text:e.text,attachments:[]}};this.put('event',e.id,e);}
    const {cid,request}=e.chat;
    if(e.status!=='waiting'){
      await this.backend.request('/v1/chat/conversations',{epoch:this.config.epoch,request_id:id(cid,'create'),conversation_id:cid,title:'QQ 本人私聊'});
      await this.backend.request(`/v1/chat/conversations/${cid}/messages`,request);e.status='waiting';this.put('event',e.id,e);
    }
    const {run}=await this.backend.query('/v1/chat/runs/'+request.run_id);
    if(!terminal.has(run.status))return;
    const messages=await this.backend.messages(cid),answer=messages.find(x=>x.id===run.assistant_message_id),changes=await this.backend.changes();
    const proposals=new Map();for(const c of changes)if(c.kind==='proposal'&&c.entity.run_id===run.id)proposals.set(c.entity.id,c.entity);
    this.complete(e,`${run.status==='completed'?'鲸鲸回复':'对话终止：'+run.status}\n${answer?.text??'（无回复）'}${[...proposals.values()].map(p=>`\n待核对草案：${p.id}\n/查看 ${p.id}`).join('')}`);
  }
  async review(e,pid){
    if(!/^[A-Za-z0-9_-]{1,100}$/.test(pid))fail('INVALID_PROPOSAL_ID');
    const {proposal:p}=await this.backend.proposal(pid);
    if(p.kind==='bill_import'){this.complete(e,'整批账单需要逐行核对，请在鲸鲸客户端打开草案 '+pid+'。QQ 未签发确认编号。');return;}
    const changes=await this.backend.changes(),sources=new Map();for(const c of changes)if(c.kind==='source')sources.set(c.entity.id,c.entity);
    const selected=p.source_ids.map(s=>sources.get(s));if(selected.some(s=>!s||s.conversation_id!==p.conversation_id))fail('REVIEW_SOURCE_MISSING',409);
    const full=JSON.stringify({草案:p,完整来源:selected},null,2),parts=pages(full);
    if(parts.length>80){this.complete(e,'完整草案超过 QQ 核对上限，请在客户端核对 '+pid+'。QQ 未签发确认编号。');return;}
    const token=randomBytes(12).toString('hex'),expires=Math.min(this.clock()+600000,p.status==='confirmed'?(p.result?.undo_until??0):p.expires_at);
    const review={id:token,proposal:p.id,version:p.version,review_hash:p.review_hash,full_hash:hash(full),expires,pages:parts,page:1,used:false,status:p.status};
    this.tx(()=>{this.put('review',token,review);this.enqueue(e.id,this.reviewPage(review),{review:token,reviewPage:1,expires});e.status='done';this.put('event',e.id,e);});
  }
  reviewPage(r){return `核对编号 ${r.id} · 第 ${r.page}/${r.pages.length} 页\n${r.pages[r.page-1]}\n${r.page<r.pages.length?`读完后发送 /下一页 ${r.id} ${r.page+1}`:`完整内容已展示。确认请发 /确认 ${r.id}；取消 /取消 ${r.id}；已执行草案的撤销 /撤销 ${r.id}。编号10分钟内有效，以服务器期限为准。`}`;}
  reviewReady(token){const r=this.get('review',token);if(!r||r.used||r.expires<=this.clock())fail('REVIEW_EXPIRED_OR_USED',409);return r;}
  pageAccepted(r){const out=this.all('outbox').filter(x=>x.review===r.id&&x.reviewPage===r.page);return out.length>0&&out.every(x=>x.state==='accepted');}
  nextPage(e,token,page){const r=this.reviewReady(token);if(!Number.isInteger(page)||page!==r.page+1||page>r.pages.length||!this.pageAccepted(r))fail('REVIEW_PAGE_NOT_DELIVERED',409);r.page=page;this.tx(()=>{this.put('review',r.id,r);this.enqueue(e.id,this.reviewPage(r),{review:r.id,reviewPage:page,expires:r.expires});e.status='done';this.put('event',e.id,e);});}
  async authorize(e,token,decision){
    const r=this.reviewReady(token);if(r.page!==r.pages.length||!this.pageAccepted(r))fail('REVIEW_INCOMPLETE',409);
    const {proposal:p}=await this.backend.proposal(r.proposal);
    if(p.version!==r.version||p.review_hash!==r.review_hash)fail('REVIEW_CHANGED',409);
    if(decision==='confirm'&&(p.status!=='pending'||p.issues.length)||decision==='undo'&&p.status!=='confirmed')fail('REVIEW_NOT_ACTIONABLE',409);
    e.intent={path:`/v1/agent/proposals/${r.proposal}/${decision==='undo'?'undo':'decision'}`,body:{epoch:this.config.epoch,request_id:id(e.id,'decision'),proposal_version:r.version,review_hash:r.review_hash,...(decision==='undo'?{}:{decision})}};
    this.tx(()=>{r.used=true;this.put('review',r.id,r);this.put('event',e.id,e);});await this.executeIntent(e);
  }
  async executeIntent(e){const result=await this.backend.request(e.intent.path,e.intent.body);this.complete(e,'服务器操作回执（撤销请重新 /查看 草案ID）：\n'+JSON.stringify(result,null,2));}
  async planReminders(){
    const now=this.clock(),rules=this.get('meta','rules')??{};this.currentReminders=new Map();
    if(!Object.values(rules).some(x=>x.enabled)){for(const row of this.all('outbox'))if(row.reminder&&row.state==='pending'){row.state='cancelled';this.put('outbox',row.id,row);}return;}
    // Fresh plan is mandatory. No cached send if backend is unavailable or a page overflows.
    const rows=await this.backend.reminders(now-300000,now+60000);
    for(const r of rows){const rule=rules[r.checkpoint_id===null?'event':'checkpoint'];if(!rule?.enabled||r.fire_at<rule.since||r.fire_at>now||r.fire_at+300000<=now)continue;this.currentReminders.set(r.id,r);}
    this.tx(()=>{
      for(const old of this.all('outbox'))if(old.reminder&&old.state==='pending'){
        const current=this.currentReminders.get(old.reminder);if(!current||hash(current)!==old.snapshot){old.state='cancelled';this.put('outbox',old.id,old);}
      }
      for(const r of this.currentReminders.values()){
        const prior=this.all('outbox').filter(x=>x.reminder===r.id);
        if(prior.some(x=>['accepted','sending','uncertain'].includes(x.state)))continue;
        const snapshot=hash(r),key=id('reminder',r.id,snapshot);
        this.enqueue(key,`鲸鲸提醒：${r.event_title} / ${r.title}\n时间：${new Date(r.target_at).toLocaleString('zh-CN',{timeZone:'Asia/Shanghai',hour12:false})}（北京时间）\n提前 ${r.minutes} 分钟；${r.checkpoint_id===null?'日程':'关键节点'}\n仅渠道受理状态，不代表已读。`,{reminder:r.id,snapshot,expires:r.fire_at+300000});
      }
    });
  }
  async flush(){
    for(const row of this.all('outbox').filter(x=>x.state==='pending'&&x.next<=this.clock()).slice(0,30)){
      if(row.expires&&row.expires<=this.clock()){row.state='expired';this.put('outbox',row.id,row);continue;}
      const previous=this.all('outbox').filter(x=>x.batch===row.batch&&x.part<row.part);
      if(previous.some(x=>x.state!=='accepted'))continue;
      if(row.reminder){
        const fresh=await this.backend.reminders(this.clock()-300000,this.clock()+60000),r=fresh.find(x=>x.id===row.reminder),rule=this.get('meta','rules')?.[r?.checkpoint_id===null?'event':'checkpoint'];
        if(!r||hash(r)!==row.snapshot||!rule?.enabled||r.fire_at<rule.since){row.state='cancelled';this.put('outbox',row.id,row);continue;}
      }
      if((this.get('meta','send_after')?.at??0)>this.clock())break;
      row.state='sending';row.attempts++;this.tx(()=>{this.put('outbox',row.id,row);this.put('meta','send_after',{at:this.clock()+this.sendIntervalMs});});
      let receipt;try{receipt=await this.transport.send(row.text);}catch{receipt={state:'uncertain',code:'SEND_THROW_UNKNOWN'};}
      if(receipt.state==='accepted'){row.state='accepted';row.message_id=receipt.message_id;row.accepted_at=this.clock();}
      else if(receipt.state==='rejected'){row.state=row.attempts<3?'pending':'failed';row.next=this.clock()+1000*2**row.attempts;row.error=receipt.code;}
      else{row.state='uncertain';row.error=receipt.code??'SEND_UNKNOWN';}
      this.put('outbox',row.id,row);
    }
  }
  reconcile(key,{messageId,retry=false}={}){
    const row=this.get('outbox',key);if(!row||row.state!=='uncertain')fail('NOT_UNCERTAIN');
    if(Number.isSafeInteger(messageId)){row.state='accepted';row.message_id=messageId;row.reconciled_at=this.clock();}
    else if(retry){row.state='pending';row.next=this.clock();row.manual_duplicate_risk_accepted_at=this.clock();}
    else fail('EXPLICIT_RECONCILIATION_REQUIRED');this.put('outbox',row.id,row);
  }
}
