import {randomBytes,randomUUID} from 'node:crypto';
import {validateBaseUrl} from './vault.mjs';

// Only the main process handles credentials. Retry the same invitation with the
// same durably encrypted token after a lost response; never follow redirects.
export class Connection {
  constructor(vault,fetcher=fetch){this.vault=vault;this.fetcher=fetcher;}
  async request(base,path,body,token){
    const response=await this.fetcher(validateBaseUrl(base)+path,{method:body?'POST':'GET',redirect:'error',signal:AbortSignal.timeout(15000),headers:{'Content-Type':'application/json','X-Jingjing-Protocol':'4',...(token?{Authorization:'Bearer '+token}:{})},...(body?{body:JSON.stringify(body)}:{})});
    const text=await response.text();if(text.length>16384)throw Error('INVALID_CONNECTION_RESPONSE');
    let value;try{value=JSON.parse(text);}catch{throw Error('INVALID_CONNECTION_RESPONSE');}
    if(!response.ok)throw Error(/^[A-Z][A-Z0-9_]{1,80}$/.test(value.error)?value.error:'CONNECTION_FAILED');
    if(!value.epoch||!value.device||typeof value.device.id!=='string'||typeof value.device.name!=='string'||value.device.role!=='owner'||!Number.isFinite(value.device.expires_at))throw Error('INVALID_CONNECTION_RESPONSE');
    return value;
  }
  async pair(base,code,beforeActivate=async()=>{}){
    base=validateBaseUrl(base);if(typeof code!=='string'||! /^[A-Za-z0-9_-]{32}$/.test(code))throw Error('INVALID_INVITATION');
    let pending=this.vault.value?.pending;
    if(!pending||pending.base!==base||pending.code!==code){pending={base,code,request_id:randomUUID(),token:randomBytes(32).toString('base64url')};await this.vault.pending(pending);}
    const result=await this.request(base,'/ops/v1/pair',{code,request_id:pending.request_id,token:pending.token});
    if(result.request_id!==pending.request_id)throw Error('INVALID_CONNECTION_RESPONSE');
    await beforeActivate(result,pending.token);
    await this.vault.save({...result.device,token:pending.token},base);
    return result;
  }
  async device(base,renew=false){
    const token=this.vault.token(base),current=await this.request(base,'/ops/v1/device',null,token);
    const result=renew?await this.request(base,'/ops/v1/device/renew',{epoch:current.epoch,request_id:randomUUID()},token):current;
    if(result.device.id!==current.device.id||result.epoch!==current.epoch)throw Error('INVALID_CONNECTION_RESPONSE');
    await this.vault.save({...result.device,token},base);return result;
  }
}
