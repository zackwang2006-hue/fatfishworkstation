import https from 'node:https';import http from 'node:http';import {readFileSync} from 'node:fs';import {randomUUID} from 'node:crypto';
import {safePath} from './common.mjs';import {Fault} from '../foundation/store.mjs';
const deny=(code,status=400)=>{throw new Fault(code,status);};
async function body(req){if(!/^application\/json(?:;|$)/i.test(req.headers['content-type']??''))deny('JSON_REQUIRED',415);const chunks=[];let size=0;for await(const chunk of req.iterator({destroyOnReturn:false})){size+=chunk.length;if(size>8192){req.resume();deny('BODY_TOO_LARGE',413);}chunks.push(chunk);}try{return JSON.parse(Buffer.concat(chunks).toString('utf8'));}catch{deny('INVALID_JSON');}}
export function createEdge({root,config,lifecycle,logger,health=()=>({backend:'running',qq:'disabled'})}){
 const origin=new URL(config.publicOrigin),rates=new Map();
 const server=https.createServer({key:readFileSync(safePath(root,config.privateKey)),cert:readFileSync(safePath(root,config.certificate)),minVersion:'TLSv1.2',maxHeaderSize:16384},async(req,res)=>{
   const requestId=randomUUID(),start=performance.now();let route='edge.reject';
   const respond=(status,value)=>{res.writeHead(status,{'Content-Type':'application/json','Cache-Control':'no-store','X-Content-Type-Options':'nosniff','Strict-Transport-Security':'max-age=31536000','X-Request-Id':requestId});res.end(JSON.stringify(value));};
   res.on('finish',()=>{try{logger.write({event:'http',route,status:res.statusCode,request_id:requestId,duration_ms:Math.round(performance.now()-start)});}catch{server.emit('fatal',new Error('LOG_WRITE_FAILED'));}});
   try{
     if(req.headers.host!==origin.host)deny('HOST_REJECTED',403);
     if(req.headers.origin&&req.headers.origin!==origin.origin)deny('ORIGIN_REJECTED',403);
     if(req.url.length>8192||!req.url.startsWith('/')||req.url.startsWith('//')||req.url.includes('\\'))deny('INVALID_URL');
     const url=new URL(req.url,origin);
     if(url.pathname==='/ops/health'&&req.method==='GET'){route='edge.health';respond(200,{service:'jingjing-ops',version:'0.8.0-alpha.1',status:'ok'});return;}
     if(url.pathname.startsWith('/ops/')){
       if(req.headers['x-jingjing-protocol']!=='4')deny('CLIENT_UPGRADE_REQUIRED',426);
       if(url.pathname==='/ops/v1/pair'&&req.method==='POST'){
         route='device.pair';const key=req.socket.remoteAddress,now=Date.now();for(const [k,v]of rates)if(v.until<=now)rates.delete(k);const rate=rates.get(key)??{count:0,until:now+60000};if(rates.size>10000||++rate.count>10)deny('PAIR_RATE_LIMIT',429);rates.set(key,rate);respond(200,lifecycle.pair(await body(req)));return;
       }
       const actor=lifecycle.store.authenticate(/^Bearer ([A-Za-z0-9_-]+)$/.exec(req.headers.authorization??'')?.[1]);
       if(url.pathname==='/ops/v1/device'&&req.method==='GET'){route='device.self';respond(200,lifecycle.self(actor));return;}
       if(url.pathname==='/ops/v1/device/renew'&&req.method==='POST'){route='device.renew';respond(200,lifecycle.renew(actor,await body(req)));return;}
       if(url.pathname==='/ops/v1/status'&&req.method==='GET'){lifecycle.store.owner(actor);route='edge.status';respond(200,health());return;}
       deny('NOT_FOUND',404);
     }
     if((!url.pathname.startsWith('/v1/')&&url.pathname!=='/health')||!['GET','POST','PUT'].includes(req.method))deny('NOT_FOUND',404);
     route='business.proxy';
     const headers={host:`127.0.0.1:${config.backendPort}`};for(const key of ['authorization','content-type','content-length','x-jingjing-protocol'])if(req.headers[key]!==undefined)headers[key]=req.headers[key];
     if(Number(headers['content-length']??0)>24*1024*1024)deny('BODY_TOO_LARGE',413);
     const upstream=http.request({host:'127.0.0.1',port:config.backendPort,path:url.pathname+url.search,method:req.method,headers},response=>{
       const output={...response.headers,'strict-transport-security':'max-age=31536000','x-content-type-options':'nosniff'};for(const key of ['connection','keep-alive','transfer-encoding'])delete output[key];res.writeHead(response.statusCode,output);response.pipe(res);response.on('error',()=>res.destroy());
     });
     upstream.on('error',()=>{if(!res.headersSent)respond(502,{error:'BACKEND_UNAVAILABLE'});else res.destroy();});
     upstream.setTimeout(300000,()=>upstream.destroy());let received=0;
     req.on('data',chunk=>{received+=chunk.length;if(received>24*1024*1024){upstream.destroy();if(!res.headersSent)respond(413,{error:'BODY_TOO_LARGE'});else res.destroy();}});
     req.on('aborted',()=>upstream.destroy());res.on('close',()=>{if(!res.writableFinished)upstream.destroy();});req.pipe(upstream);
   }catch(error){req.resume();if(!res.headersSent)respond(error instanceof Fault?error.status:500,{error:error instanceof Fault?error.code:'INTERNAL_ERROR'});else res.destroy();}
 });
 server.headersTimeout=10000;server.requestTimeout=30000;server.keepAliveTimeout=2000;server.on('upgrade',(req,socket)=>socket.destroy());return server;
}
