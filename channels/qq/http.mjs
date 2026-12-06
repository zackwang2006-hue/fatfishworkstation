import {createServer} from 'node:http';
import {createHmac,timingSafeEqual} from 'node:crypto';

export class GatewayError extends Error {
  constructor(code,status=400){super(code);this.code=code;this.status=status;}
}
export const fail=(code,status)=>{throw new GatewayError(code,status);};
export function localUrl(value){
  const u=new URL(value);
  if(u.protocol!=='http:'||u.hostname!=='127.0.0.1'||!u.port||u.username||u.password||u.search||u.hash||u.pathname!=='/')fail('LOOPBACK_URL_REQUIRED');
  return u.origin;
}
export async function jsonRequest(base,path,{token,body,protocol,timeout=10000}={}){
  const response=await fetch(localUrl(base)+path,{method:body===undefined?'GET':'POST',redirect:'error',signal:AbortSignal.timeout(timeout),headers:{Authorization:'Bearer '+token,...(protocol?{'X-Jingjing-Protocol':'4'}:{}),'Content-Type':'application/json'},...(body===undefined?{}:{body:JSON.stringify(body)})});
  let length=0;const chunks=[];
  for await(const chunk of response.body){length+=chunk.length;if(length>2*1024*1024)fail('RESPONSE_TOO_LARGE',502);chunks.push(chunk);}
  let value;try{value=JSON.parse(Buffer.concat(chunks).toString('utf8'));}catch{fail('INVALID_RESPONSE',502);}
  if(!response.ok)throw new GatewayError(typeof value.error==='string'&&/^[A-Z0-9_]{1,80}$/.test(value.error)?value.error:'UPSTREAM_HTTP_ERROR',response.status);
  return value;
}
export class Backend {
  constructor(config){this.config=config;}
  async request(path,body){return jsonRequest(this.config.backendUrl,path,{token:this.config.backendToken,body,protocol:true});}
  query(path,extra={}){return this.request(path+'?'+new URLSearchParams({epoch:this.config.epoch,...extra}));}
  async verify(){const s=await this.query('/v1/agent/state');if(s.epoch!==this.config.epoch||typeof s.device_id!=='string')fail('BACKEND_BINDING_INVALID',503);return s.device_id;}
  async changes(){let cursor=0,items=[];for(let n=0;n<10000;n++){const r=await this.query('/v1/agent/changes',{cursor,limit:100});if(!Array.isArray(r.changes)||r.epoch!==this.config.epoch)fail('INVALID_CHANGES',502);items.push(...r.changes);if(!r.has_more)return items;if(!Number.isSafeInteger(r.cursor)||r.cursor<=cursor)fail('INVALID_CURSOR',502);cursor=r.cursor;}fail('CHANGE_LIMIT',502);}
  async messages(id){let cursor=0,items=[];for(let n=0;n<10000;n++){const r=await this.query('/v1/chat/conversations/'+id+'/messages',{cursor,limit:100});if(!Array.isArray(r.messages)||r.epoch!==this.config.epoch)fail('INVALID_MESSAGES',502);items.push(...r.messages);if(!r.has_more)return items;if(!Number.isSafeInteger(r.cursor)||r.cursor<=cursor)fail('INVALID_CURSOR',502);cursor=r.cursor;}fail('MESSAGE_LIMIT',502);}
  proposal(id){return this.query('/v1/agent/proposals/'+encodeURIComponent(id));}
  async reminders(from,to){const r=await this.query('/v1/reminders/plan',{from,to,limit:5000});if(r.epoch!==this.config.epoch||!Array.isArray(r.reminders))fail('INVALID_REMINDERS',502);return r.reminders;}
}
export class OneBot {
  constructor(config){this.config=config;}
  async verify(){const r=await jsonRequest(this.config.onebotUrl,'/get_login_info',{token:this.config.onebotToken,body:{}});if(r.status!=='ok'||r.retcode!==0||String(r.data?.user_id)!==this.config.selfQQ)fail('QQ_LOGIN_MISMATCH',503);}
  async send(text){
    try{
      const r=await jsonRequest(this.config.onebotUrl,'/send_private_msg',{token:this.config.onebotToken,body:{user_id:Number(this.config.ownerQQ),message:[{type:'text',data:{text}}],auto_escape:true}});
      if(r.status==='ok'&&r.retcode===0&&Number.isSafeInteger(r.data?.message_id))return {state:'accepted',message_id:r.data.message_id};
      // A definite API rejection is retryable; async/malformed/transport outcomes are not.
      if(r.status==='failed'&&Number.isSafeInteger(r.retcode)&&r.retcode!==0)return {state:'rejected',code:'ONEBOT_REJECTED'};
      return {state:'uncertain',code:'ONEBOT_UNKNOWN_RESPONSE'};
    }catch{return {state:'uncertain',code:'ONEBOT_TRANSPORT_UNKNOWN'};}
  }
}
export function webhook(gateway){
  const server=createServer(async(req,res)=>{
    try{
      if(req.method!=='POST'||req.url!=='/onebot/events')fail('NOT_FOUND',404);
      if(req.headers.origin)fail('ORIGIN_FORBIDDEN',403);
      if(req.headers.host!==`127.0.0.1:${server.address().port}`)fail('HOST_FORBIDDEN',403);
      let size=0;const chunks=[];
      for await(const chunk of req){size+=chunk.length;if(size>32768)fail('EVENT_TOO_LARGE',413);chunks.push(chunk);}
      const raw=Buffer.concat(chunks),expected='sha1='+createHmac('sha1',gateway.config.webhookSecret).update(raw).digest('hex'),actual=String(req.headers['x-signature']??'');
      if(actual.length!==expected.length||!timingSafeEqual(Buffer.from(actual),Buffer.from(expected)))fail('INVALID_SIGNATURE',403);
      let event;try{event=JSON.parse(raw.toString('utf8'));}catch{fail('INVALID_JSON');}
      if(String(req.headers['x-self-id'])!==gateway.config.selfQQ)fail('SELF_ID_MISMATCH',403);
      gateway.accept(event);res.writeHead(204);res.end();
    }catch(e){res.writeHead(e instanceof GatewayError?e.status:500,{'Content-Type':'application/json'});res.end(JSON.stringify({error:e instanceof GatewayError?e.code:'INTERNAL_ERROR'}));}
  });
  server.requestTimeout=10000;server.headersTimeout=10000;
  return server;
}
