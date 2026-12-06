import {DatabaseSync} from 'node:sqlite';
import {openSync,writeFileSync,readFileSync,unlinkSync,closeSync} from 'node:fs';
import {join} from 'node:path';
import {randomUUID} from 'node:crypto';

/** Single-process demo ownership; lifetime counters never reset on restart. */
export class DemoControl {
 constructor(directory,{maxTotalSends=40,maxModelCalls=320,clock=Date.now}={}){
  this.clock=clock;this.maxTotalSends=maxTotalSends;this.maxModelCalls=maxModelCalls;
  this.lock=join(directory,'demo.lock');this.owner=randomUUID();
  try{this.fd=openSync(this.lock,'wx');}catch(e){
   if(e.code!=='EEXIST')throw e;
   const old=JSON.parse(readFileSync(this.lock,'utf8'));if(!Number.isSafeInteger(old.pid)||old.pid<1)throw Error('DEMO_LOCK_REVIEW_REQUIRED');
   let alive=true;try{process.kill(old.pid,0);}catch(err){if(err.code==='ESRCH')alive=false;}
   if(alive)throw Error('DEMO_DIRECTORY_IN_USE');
   unlinkSync(this.lock);this.fd=openSync(this.lock,'wx');
  }
  writeFileSync(this.fd,JSON.stringify({pid:process.pid,owner:this.owner}));
  try{
   this.db=new DatabaseSync(join(directory,'demo-control.sqlite'));this.db.exec('PRAGMA journal_mode=WAL; PRAGMA synchronous=FULL; PRAGMA busy_timeout=5000; CREATE TABLE IF NOT EXISTS counters(name TEXT PRIMARY KEY, value INTEGER NOT NULL CHECK(value>=0)); CREATE TABLE IF NOT EXISTS sessions(id TEXT PRIMARY KEY, directory TEXT NOT NULL, expires INTEGER NOT NULL, sends INTEGER NOT NULL DEFAULT 0, status TEXT NOT NULL);');
   this.db.prepare("INSERT OR IGNORE INTO counters VALUES('sends',0)").run();this.db.prepare("INSERT OR IGNORE INTO counters VALUES('model_calls',0)").run();
   this.db.prepare("UPDATE sessions SET status='restart_revoked' WHERE status='active'").run();
  }catch(e){this.close();throw e;}
 }
 used(name){const n=this.db.prepare('SELECT value FROM counters WHERE name=?').get(name)?.value;if(!Number.isSafeInteger(n)||n<0)throw Error('DEMO_COUNTER_CORRUPT');return n;}
 create(id,directory,expires){this.db.prepare("INSERT INTO sessions(id,directory,expires,status) VALUES(?,?,?,'active')").run(id,directory,expires);}
 reserveSend(id,limit){this.db.exec('BEGIN IMMEDIATE');try{const row=this.db.prepare('SELECT * FROM sessions WHERE id=?').get(id);if(!row||row.status!=='active'||row.expires<=this.clock())throw Error('SESSION_EXPIRED');if(row.sends>=limit||this.used('sends')>=this.maxTotalSends||this.used('model_calls')>=this.maxModelCalls)throw Error('MODEL_BUDGET_LIMIT');this.db.prepare("UPDATE counters SET value=value+1 WHERE name='sends'").run();this.db.prepare('UPDATE sessions SET sends=sends+1 WHERE id=?').run(id);this.db.exec('COMMIT');}catch(e){this.db.exec('ROLLBACK');throw e;}}
 reserveModel(){this.db.exec('BEGIN IMMEDIATE');try{if(this.used('model_calls')>=this.maxModelCalls)throw Object.assign(Error('MODEL_BUDGET_LIMIT'),{code:'MODEL_BUDGET_LIMIT'});this.db.prepare("UPDATE counters SET value=value+1 WHERE name='model_calls'").run();this.db.exec('COMMIT');}catch(e){this.db.exec('ROLLBACK');throw e;}}
 end(id,status='expired'){this.db.prepare('UPDATE sessions SET status=? WHERE id=?').run(status,id);}
 ready(){this.db.prepare('SELECT 1').get();return this.used('sends')<this.maxTotalSends&&this.used('model_calls')<this.maxModelCalls;}
 close(){this.db?.close();this.db=null;if(this.fd!==undefined){closeSync(this.fd);this.fd=undefined;if(JSON.parse(readFileSync(this.lock,'utf8')).owner===this.owner)unlinkSync(this.lock);}}
}
