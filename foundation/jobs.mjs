import {randomUUID} from 'node:crypto';
import {Fault,canonical} from './store.mjs';

/** Durable at-least-once queue. Handlers must make external side effects idempotent by job.id. */
export class JobQueue {
  constructor(store){
    this.store=store;
    store.db.exec(`CREATE TABLE IF NOT EXISTS jobs(
      id TEXT PRIMARY KEY,dedupe_key TEXT UNIQUE NOT NULL,fingerprint TEXT NOT NULL,
      kind TEXT NOT NULL,payload TEXT NOT NULL,status TEXT NOT NULL,
      attempts INTEGER NOT NULL,max_attempts INTEGER NOT NULL,run_at INTEGER NOT NULL,
      lease_token TEXT,lease_until INTEGER,result TEXT,last_error TEXT
    )`);
  }
  enqueue(actor,{dedupe_key,kind,payload={},run_at,max_attempts=3,epoch}){
    this.store.owner(actor);this.store.requireEpoch(epoch);
    const scheduled=run_at??this.store.clock();
    if(typeof dedupe_key!=='string'||!/^[\w-]{1,100}$/.test(dedupe_key)||typeof kind!=='string'||!/^[a-z][a-z0-9_.-]{0,63}$/.test(kind)||!Number.isSafeInteger(scheduled)||scheduled<0||!Number.isInteger(max_attempts)||max_attempts<1||max_attempts>10)throw new Fault('INVALID_JOB',400);
    const encoded=JSON.stringify(payload);if(encoded===undefined||encoded.length>65536)throw new Fault('INVALID_JOB_PAYLOAD',400);
    const fp=canonical({epoch,kind,payload,run_at:run_at??null,max_attempts});
    return this.store.tx(()=>{
      const old=this.store.db.prepare('SELECT * FROM jobs WHERE dedupe_key=?').get(dedupe_key);
      if(old){if(old.fingerprint!==fp)throw new Fault('IDEMPOTENCY_CONFLICT');return this.public(old);}
      const id=randomUUID();
      this.store.db.prepare("INSERT INTO jobs(id,dedupe_key,fingerprint,kind,payload,status,attempts,max_attempts,run_at) VALUES(?,?,?,?,?,'pending',0,?,?)").run(id,dedupe_key,fp,kind,encoded,max_attempts,scheduled);
      return this.get(actor,id);
    });
  }
  public(row){return {id:row.id,kind:row.kind,payload:JSON.parse(row.payload),status:row.status,attempts:row.attempts,max_attempts:row.max_attempts,run_at:row.run_at,result:row.result===null?null:JSON.parse(row.result),last_error:row.last_error};}
  get(actor,id){this.store.owner(actor);const r=this.store.db.prepare('SELECT * FROM jobs WHERE id=?').get(id);if(!r)throw new Fault('NOT_FOUND',404);return this.public(r);}
  /** Worker methods are process-internal; deliberately not exposed to model tools or HTTP. */
  claim({lease_ms=30000}={}){
    if(!Number.isSafeInteger(lease_ms)||lease_ms<1||lease_ms>300000)throw new Fault('INVALID_LEASE',400);
    return this.store.tx(()=>{
      const now=this.store.clock();
      this.store.db.prepare("UPDATE jobs SET status='failed',last_error='LEASE_EXHAUSTED',lease_token=NULL,lease_until=NULL WHERE status='running' AND lease_until<=? AND attempts>=max_attempts").run(now);
      const row=this.store.db.prepare("SELECT * FROM jobs WHERE (status='pending' AND run_at<=?) OR (status='running' AND lease_until<=? AND attempts<max_attempts) ORDER BY run_at,id LIMIT 1").get(now,now);
      if(!row)return null;
      const token=randomUUID();
      this.store.db.prepare("UPDATE jobs SET status='running',attempts=attempts+1,lease_token=?,lease_until=? WHERE id=?").run(token,now+lease_ms,row.id);
      return {...this.public({...row,status:'running',attempts:row.attempts+1}),lease_token:token};
    });
  }
  finish(id,token,{result=null,error_code=null,retry_after_ms=1000}={}){
    if(error_code!==null&&(typeof error_code!=='string'||!/^[A-Z0-9_]{1,100}$/.test(error_code)))throw new Fault('INVALID_ERROR_CODE',400);
    if(!Number.isSafeInteger(retry_after_ms)||retry_after_ms<0)throw new Fault('INVALID_RETRY',400);
    const encoded=JSON.stringify(result);if(encoded===undefined||encoded.length>65536)throw new Fault('INVALID_JOB_RESULT',400);
    return this.store.tx(()=>{
      const row=this.store.db.prepare('SELECT * FROM jobs WHERE id=?').get(id),now=this.store.clock();
      if(!row||row.status!=='running'||row.lease_token!==token||row.lease_until<=now)throw new Fault('STALE_LEASE');
      const status=error_code?(row.attempts<row.max_attempts?'pending':'failed'):'completed';
      this.store.db.prepare('UPDATE jobs SET status=?,result=?,last_error=?,run_at=?,lease_token=NULL,lease_until=NULL WHERE id=?').run(status,error_code?null:encoded,error_code,error_code?now+retry_after_ms:row.run_at,id);
      return this.public({...row,status,result:error_code?null:encoded,last_error:error_code,run_at:error_code?now+retry_after_ms:row.run_at});
    });
  }
}
