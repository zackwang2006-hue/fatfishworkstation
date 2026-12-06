import http from 'node:http';
import {randomUUID,createHash,timingSafeEqual} from 'node:crypto';
import {mkdir,mkdtemp,readFile} from 'node:fs/promises';
import {resolve,join,basename} from 'node:path';
import {fileURLToPath} from 'node:url';
import {Store} from '../../foundation/store.mjs';
import {Attachments} from '../../foundation/attachments.mjs';
import {createServer} from '../../foundation/server.mjs';
import {createProviderRegistry} from '../../foundation/providers/index.mjs';

import {videoRoute} from './video.mjs';
import {openDesktop} from './desktop-adapter.mjs';
import {desktopStatic} from './desktop-static.mjs';
import {DemoControl} from './control.mjs';
const here=fileURLToPath(new URL('.',import.meta.url));
export async function createDemo({directory=resolve('apps/web-demo/data'),providers=createProviderRegistry(),providerId='deepseek-main',maxSessions=8,maxSends=10,publicOrigin=null,invite=null,publicAccess=false,maxTotalSends=40,maxTotalSessions=100,maxModelCalls=320,maxConcurrent=2,sessionMs=3600000,sweepMs=30000,clock=Date.now}={}) {
 for(const n of [maxSessions,maxSends,maxTotalSends,maxTotalSessions,maxModelCalls,maxConcurrent,sessionMs,sweepMs])if(!Number.isSafeInteger(n)||n<1)throw Error('INVALID_DEMO_LIMIT');
 if(publicOrigin){const u=new URL(publicOrigin);if(u.protocol!=='https:'||u.username||u.password||u.pathname!=='/'||u.search||u.hash||(!publicAccess&&(!invite||invite.length<24)))throw Error('HTTPS origin and invite of at least 24 characters required');publicOrigin=u.origin;}
 await mkdir(directory,{recursive:true});const control=new DemoControl(directory,{maxTotalSends,maxModelCalls,clock});const sessions=new Map();let creating=0,closing=false,sweepPromise=null,maintenanceFailed=false,admitting=0;
 const limitedProviders={...providers,catalog:()=>providers.catalog().filter(p=>p.id===providerId),async *stream(input){if(input.provider_id!==providerId)throw Object.assign(Error('PROVIDER_NOT_FOUND'),{code:'PROVIDER_NOT_FOUND'});control.reserveModel();yield* providers.stream(input);}};
 const closeSession=async s=>{s.server.chatRuntime.close();s.server.voiceRuntime.close();await s.desktop?.close();s.server.closeAllConnections();await new Promise(r=>s.server.close(r));await Promise.allSettled([...s.server.chatRuntime.running.values()].map(t=>t.promise));s.store.close();};
 async function sweep(){if(sweepPromise)return sweepPromise;sweepPromise=(async()=>{for(const [sid,s]of sessions){if(s.expires<=clock()&&!s.busy){sessions.delete(sid);control.end(sid);await closeSession(s);}}})().finally(()=>{sweepPromise=null;});return sweepPromise;}
 const timer=setInterval(()=>{if(!closing)sweep().catch(()=>{maintenanceFailed=true;});},sweepMs);timer.unref();
 const app=http.createServer(async(req,res)=>{
  const json=(status,value)=>{res.writeHead(status,{'Content-Type':'application/json; charset=utf-8','Cache-Control':'no-store','X-Content-Type-Options':'nosniff'});res.end(JSON.stringify(value));};
  try {
   const origin=publicOrigin??`http://127.0.0.1:${app.address().port}`;
   if(req.headers.host!==new URL(origin).host)return json(403,{error:'HOST_REJECTED'});
   if(req.headers.origin&&req.headers.origin!==origin)return json(403,{error:'ORIGIN_REJECTED'});
   if(req.headers['sec-fetch-site']==='cross-site'&&!(req.method==='GET'&&req.headers['sec-fetch-mode']==='navigate'&&['/','/video','/desktop/ui/index.html'].includes(new URL(req.url,origin).pathname)))return json(403,{error:'ORIGIN_REJECTED'});
   const path=new URL(req.url,origin).pathname;
   if(req.method==='GET'&&path==='/health/live')return json(200,{status:'alive',service:'jingjing-web-demo'});
   if(req.method==='GET'&&path==='/health/ready'){let ready=false,reason='STORAGE_UNAVAILABLE';try{if(maintenanceFailed)reason='MAINTENANCE_FAILED';else if(!control.ready())reason='MODEL_BUDGET_LIMIT';else if(control.db.prepare('SELECT count(*) n FROM sessions').get().n>=maxTotalSessions&&![...sessions.values()].some(s=>s.expires>clock()))reason='TOTAL_SESSION_LIMIT';else if(!providers.catalog().some(p=>p.id===providerId&&p.configured&&p.capabilities?.tools))reason='MODEL_NOT_CONFIGURED';else{ready=true;reason=null;}}catch{}return json(ready?200:503,{status:ready?'ready':'not_ready',reason,scope:'local_storage_and_configuration_only_no_upstream_probe'});}
   if(req.method==='GET'&&path==='/experience-config')return json(200,{publicAccess});
   if(['GET','HEAD'].includes(req.method)&&await videoRoute(req,res,path,directory))return;
   if(req.method==='GET'&&await desktopStatic(path,res))return;
   if(req.method==='GET'&&['/','/video','/video.js','/app.js','/style.css','/desktop-bridge.js','/desktop-web.css','/companion-bridge.js'].includes(path)){
    res.writeHead(200,{'Content-Type':['/','/video'].includes(path)?'text/html; charset=utf-8':path.endsWith('.js')?'text/javascript; charset=utf-8':'text/css; charset=utf-8','Content-Security-Policy':"default-src 'self'; script-src 'self'; style-src 'self'; connect-src 'self'; media-src 'self'; img-src 'self' data:; frame-ancestors 'none'",'Cache-Control':'no-store'});
    return res.end(await readFile(join(here,path==='/'?'index.html':path==='/video'?'video.html':path.slice(1))));
   }
   if(req.method==='POST'&&path==='/session'){
    if(publicOrigin&&!publicAccess&&!timingSafeEqual(createHash('sha256').update(req.headers['x-demo-invite']??'').digest(),createHash('sha256').update(invite).digest()))return json(403,{error:'INVITE_REQUIRED'});
    await sweep();
    if(control.db.prepare('SELECT count(*) n FROM sessions').get().n+creating>=maxTotalSessions)return json(429,{error:'TOTAL_SESSION_LIMIT'});
    if(sessions.size+creating>=maxSessions)return json(429,{error:'SESSION_LIMIT'});
    creating++;let s;
    try{const dir=await mkdtemp(join(directory,'session-'));const store=new Store(join(dir,'demo.sqlite')),device=store.issueDevice('demo');const server=createServer(store,{attachments:new Attachments(store,{directory:join(dir,'attachments')}),chatProviders:limitedProviders,chatOptions:{memoryOptions:{automatic:false}},logger:()=>{}});await new Promise(r=>server.listen(0,'127.0.0.1',r));s={dir,store,device,server,expires:clock()+sessionMs,sends:0,busy:false,conversation:null,receipts:new Map()};const sid=randomUUID();control.create(sid,basename(dir),s.expires);sessions.set(sid,s);res.setHeader('Set-Cookie',`demo=${sid}; HttpOnly; SameSite=Strict; Path=/; Max-Age=${Math.max(1,Math.floor(sessionMs/1000))}${publicOrigin?'; Secure':''}`);return json(200,{expires:s.expires});}finally{creating--;}
   }
   const sid=/(?:^|;\s*)demo=([a-f0-9-]+)/.exec(req.headers.cookie??'')?.[1],s=sessions.get(sid);
   if(!s||clock()>=s.expires)return json(401,{error:'SESSION_REQUIRED_OR_EXPIRED'});
   if(req.method==='POST'&&path==='/desktop-api'){
    if(!/^application\/json/.test(req.headers['content-type']??''))return json(415,{ok:false,error:'JSON_REQUIRED'});
    const chunks=[];let size=0;for await(const chunk of req){size+=chunk.length;if(size>29*1024*1024)return json(413,{ok:false,error:'BODY_TOO_LARGE'});chunks.push(chunk);}
    let b;try{b=JSON.parse(Buffer.concat(chunks).toString());}catch{return json(400,{ok:false,error:'INVALID_JSON'});}
    if(!b||typeof b.action!=='string')return json(400,{ok:false,error:'INVALID_ACTION'});
    if(sessions.get(sid)!==s||clock()>=s.expires)return json(401,{ok:false,error:'SESSION_REQUIRED_OR_EXPIRED'});
    if(s.busy)return json(409,{ok:false,error:'BUSY'});s.busy=true;
    try{
     if(!s.desktop)s.desktop=await openDesktop({directory:s.dir,origin:`http://127.0.0.1:${s.server.address().port}`,device:s.device,expires:s.expires,beforeRequest:async(path,options)=>{
      if(options.method!=='POST'||!(/\/messages$/.test(path)||/\/runs\/[^/]+\/retry$/.test(path)))return;
      const body=JSON.parse(options.body);const key='desktop:'+body.request_id;
      if(s.receipts.has(key))return;
      if([...sessions.values()].reduce((n,x)=>n+x.server.chatRuntime.running.size,0)+admitting>=maxConcurrent)throw Error('MODEL_CONCURRENCY_LIMIT');
      control.reserveSend(sid,maxSends);s.receipts.set(key,true);admitting++;return()=>{admitting--;};
     }});
     return json(200,{ok:true,data:await s.desktop.invoke(b.action,b.payload)});
    }catch(error){const code=/^[A-Z][A-Z0-9_]{1,80}$/.test(error.message)?error.message:'DESKTOP_ADAPTER_ERROR';return json(400,{ok:false,error:code});}finally{s.busy=false;}
   }
   if(req.method==='GET'&&path==='/state'){
    const rows=table=>s.store.db.prepare(`SELECT json FROM ${table}`).all().map(r=>JSON.parse(r.json));
    return json(200,{epoch:s.store.epoch,conversation_id:s.conversation,sources:rows('agent_entities').filter(p=>['message','url','attachment'].includes(p.kind)),messages:rows('chat_messages'),runs:rows('chat_runs'),proposals:rows('agent_entities').filter(p=>p.kind==='records'||p.plan),records:s.store.list(s.store.authenticate(s.device.token)),simulation:'按键、灯效、文字代替语音转写；不代表实物或ASR'});
   }
   if(req.method!=='POST'||!['/send','/decision','/complete'].includes(path))return json(404,{error:'NOT_FOUND'});
   if(!/^application\/json/.test(req.headers['content-type']??''))return json(415,{error:'JSON_REQUIRED'});
   const chunks=[];let size=0;for await(const chunk of req){size+=chunk.length;if(size>20000)return json(413,{error:'BODY_TOO_LARGE'});chunks.push(chunk);}let b;try{b=JSON.parse(Buffer.concat(chunks).toString('utf8'));}catch{return json(400,{error:'INVALID_JSON'});}
   if(sessions.get(sid)!==s||clock()>=s.expires)return json(401,{error:'SESSION_REQUIRED_OR_EXPIRED'});
   if(s.busy)return json(409,{error:'BUSY'});s.busy=true;
   try{
    const api=async(path,body)=>{const response=await fetch(`http://127.0.0.1:${s.server.address().port}`+path,{method:'POST',headers:{Authorization:'Bearer '+s.device.token,'X-Jingjing-Protocol':'4','Content-Type':'application/json'},body:JSON.stringify(body)});return {status:response.status,value:await response.json()};};
    let result;
    if(path==='/send'){
     if(b.request_id!==undefined&&!/^[A-Za-z0-9_-]{1,100}$/.test(b.request_id))return json(400,{error:'INVALID_REQUEST_ID'});
     if(b.request_id&&s.receipts.has(b.request_id)){const old=s.receipts.get(b.request_id);return b.text===old.text?json(old.status,old.value):json(409,{error:'IDEMPOTENCY_CONFLICT'});}
     if(typeof b.text!=='string'||!b.text.trim()||b.text.length>4000)return json(400,{error:'INVALID_TEXT'});
     if([...sessions.values()].reduce((n,x)=>n+x.server.chatRuntime.running.size,0)+admitting>=maxConcurrent)return json(429,{error:'MODEL_CONCURRENCY_LIMIT'});
     if(s.server.chatRuntime.running.size)return json(409,{error:'RUN_ACTIVE'});
     try{control.reserveSend(sid,maxSends);}catch(e){if(e.message==='MODEL_BUDGET_LIMIT')return json(429,{error:e.message});throw e;}
     admitting++;try{const id=s.conversation??randomUUID();
     if(!s.conversation){const created=await api('/v1/chat/conversations',{epoch:s.store.epoch,request_id:id,conversation_id:id,title:'评委独立演示'});if(created.status!==200)return json(created.status,created.value);s.conversation=id;}
     result=await api(`/v1/chat/conversations/${id}/messages`,{epoch:s.store.epoch,request_id:randomUUID(),message_id:randomUUID(),run_id:randomUUID(),provider_id:providerId,text:b.text,attachments:[]});
     if(b.request_id)s.receipts.set(b.request_id,{text:b.text,...result});}finally{admitting--;}
    }else if(path==='/decision'){
     if(!/^[\w-]+$/.test(b.id??'')||!['confirm','cancel'].includes(b.decision))return json(400,{error:'INVALID_DECISION'});
     result=await api(`/v1/agent/proposals/${b.id}/decision`,{epoch:s.store.epoch,request_id:b.request_id,proposal_version:b.version,review_hash:b.hash,decision:b.decision});
    }else{
     const record=s.store.record(b.id);if(!record?.event)return json(404,{error:'EVENT_NOT_FOUND'});
     result=await api('/v1/records',{epoch:s.store.epoch,command_id:b.request_id,entity_id:record.id,base_version:b.version,action:'update',payload:{title:record.title,event:{...record.event,completed:true}}});
    }
    return json(result.status,result.value);
   }finally{s.busy=false;}
  }catch{return json(500,{error:'DEMO_ERROR'});}
 });
 app.requestTimeout=15000;app.headersTimeout=10000;
 return {server:app,sweep,async close(){closing=true;clearInterval(timer);await sweepPromise;app.closeAllConnections();if(app.listening)await new Promise(r=>app.close(r));for(const s of sessions.values())await closeSession(s);sessions.clear();control.close();}};
}
if(process.argv[1]&&resolve(process.argv[1])===fileURLToPath(import.meta.url)){const demo=await createDemo({publicAccess:process.env.JINGJING_DEMO_PUBLIC==='1',directory:process.env.JINGJING_DEMO_DATA??resolve('apps/web-demo/data'),maxTotalSends:Number(process.env.JINGJING_DEMO_MAX_SENDS??40),maxTotalSessions:Number(process.env.JINGJING_DEMO_MAX_SESSIONS??100),maxModelCalls:Number(process.env.JINGJING_DEMO_MAX_MODEL_CALLS??320),maxConcurrent:Number(process.env.JINGJING_DEMO_CONCURRENCY??2),publicOrigin:process.env.JINGJING_DEMO_ORIGIN??null,invite:process.env.JINGJING_DEMO_INVITE??null});demo.server.listen(Number(process.env.JINGJING_DEMO_PORT??4280),'127.0.0.1',()=>console.log('Local demo ready; no browser opened.'));for(const sig of ['SIGINT','SIGTERM'])process.once(sig,async()=>{await demo.close();process.exit(0);});}
