import {createHash,randomBytes,randomUUID} from 'node:crypto';
import {Fault} from '../foundation/store.mjs';
const digest=x=>createHash('sha256').update(x).digest('hex');
const fail=(code,status=400)=>{throw new Fault(code,status);};
const keys=(x,list)=>{if(!x||typeof x!=='object'||Array.isArray(x)||Object.keys(x).sort().join(',')!==list.sort().join(','))fail('INVALID_DEVICE_REQUEST');};
const requestId=x=>typeof x==='string'&&/^[A-Za-z0-9_-]{1,100}$/.test(x);
export class Lifecycle {
  constructor(store){this.store=store;}
  get(key){const row=this.store.db.prepare('SELECT value FROM metadata WHERE key=?').get('ops:v1:'+key);return row?JSON.parse(row.value):null;}
  put(key,value){this.store.db.prepare('INSERT INTO metadata VALUES(?,?) ON CONFLICT(key) DO UPDATE SET value=excluded.value').run('ops:v1:'+key,JSON.stringify(value));return value;}
  invite(name){
    if(typeof name!=='string'||!name.trim()||name.length>100)fail('INVALID_DEVICE_NAME');
    const code=randomBytes(24).toString('base64url'),expires_at=this.store.clock()+10*60000;
    this.put('pair:'+digest(code),{epoch:this.store.epoch,name,expires_at,result:null});
    return {code,name,expires_at,epoch:this.store.epoch};
  }
  pair(input){
    keys(input,['code','request_id','token']);
    if(typeof input.code!=='string'||!/^[A-Za-z0-9_-]{32}$/.test(input.code)||!requestId(input.request_id)||typeof input.token!=='string'||!/^[A-Za-z0-9_-]{43}$/.test(input.token))fail('INVALID_PAIR_REQUEST');
    return this.store.tx(()=>{
      const key='pair:'+digest(input.code),invitation=this.get(key),now=this.store.clock();
      if(!invitation||invitation.epoch!==this.store.epoch||invitation.expires_at<=now)fail('PAIR_EXPIRED_OR_INVALID',403);
      const fingerprint=digest(JSON.stringify(input));
      if(invitation.result){if(invitation.fingerprint!==fingerprint)fail('PAIR_ALREADY_USED',409);this.store.authenticate(input.token);return invitation.result;}
      const device={id:randomUUID(),name:invitation.name,role:'owner',expires_at:now+30*86400000};
      if(this.store.db.prepare('SELECT id FROM devices WHERE token_hash=?').get(digest(input.token)))fail('TOKEN_ALREADY_REGISTERED',409);
      this.store.db.prepare('INSERT INTO devices(id,name,role,token_hash,expires_at) VALUES(?,?,?,?,?)').run(device.id,device.name,device.role,digest(input.token),device.expires_at);
      invitation.fingerprint=fingerprint;invitation.result={epoch:this.store.epoch,device,request_id:input.request_id};this.put(key,invitation);return invitation.result;
    });
  }
  self(actor){this.store.active(actor);const device=this.store.db.prepare('SELECT id,name,role,expires_at,revoked FROM devices WHERE id=?').get(actor.id);return {epoch:this.store.epoch,device,renewal_due:device.expires_at-this.store.clock()<=7*86400000,server_time:this.store.clock()};}
  renew(actor,input){
    keys(input,['epoch','request_id']);if(!requestId(input.request_id))fail('INVALID_DEVICE_REQUEST');
    this.store.owner(actor);this.store.requireEpoch(input.epoch);
    return this.store.tx(()=>{
      const key='renew:'+digest(actor.id+':'+input.request_id),old=this.get(key);
      if(old){if(old.epoch!==input.epoch)fail('SYNC_RESET_REQUIRED',409);return old;}
      const current=this.self(actor).device,expires_at=Math.max(current.expires_at,this.store.clock()+30*86400000);
      this.store.db.prepare('UPDATE devices SET expires_at=? WHERE id=?').run(expires_at,actor.id);
      return this.put(key,{epoch:this.store.epoch,request_id:input.request_id,device:{...current,expires_at},token_changed:false});
    });
  }
}
