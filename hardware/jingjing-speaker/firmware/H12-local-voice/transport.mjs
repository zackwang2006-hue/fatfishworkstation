/** Test-only HTTP helpers: literal loopback, ephemeral ports, bounded bodies. */
import http from 'node:http';
export const fail = (code,status=409) => { throw Object.assign(new Error(code),{code,status}); };
export const exact=(x,keys)=>x&&typeof x==='object'&&!Array.isArray(x)&&Object.keys(x).length===keys.length&&keys.every(k=>Object.hasOwn(x,k));
export async function body(req,limit=4096){
  const chunks=[];let total=0;
  try{for await(const chunk of req){total+=chunk.length;if(total>limit)fail('BODY_LIMIT',413);chunks.push(Buffer.from(chunk));}return Buffer.concat(chunks,total);}
  finally{for(const b of chunks)b.fill(0);}
}
export async function jsonBody(req,limit=4096){const b=await body(req,limit);try{return JSON.parse(b.toString('utf8'));}catch(e){if(e.code)throw e;fail('INVALID_JSON',400);}finally{b.fill(0);}}
export function reply(res,status,data){if(res.destroyed)return;res.writeHead(status,{'Content-Type':'application/json','Connection':'close'});res.end(JSON.stringify(data));}
export async function listen(handler){
  let active=0;const sockets=new Set();
  const server=http.createServer(async(req,res)=>{
    if(req.socket.remoteAddress!=='127.0.0.1'||req.headers.host!==`127.0.0.1:${server.address().port}`){reply(res,403,{error:'LOOPBACK_ONLY'});req.resume();return;}
    if(active>=8){reply(res,429,{error:'REQUEST_CAPACITY'});req.resume();return;}
    active++;
    try{await handler(req,res);}catch(e){reply(res,e.status??409,{error:e.code??'TEST_INTERNAL_ERROR'});}finally{active--;}
  });
  server.requestTimeout=5000;server.headersTimeout=5000;server.keepAliveTimeout=1;
  server.on('connection',s=>{sockets.add(s);s.on('close',()=>sockets.delete(s));});
  await new Promise((resolve,reject)=>{server.once('error',reject);server.listen(0,'127.0.0.1',resolve);});
  return {server,origin:`http://127.0.0.1:${server.address().port}`,async close(){server.closeAllConnections();for(const s of sockets)s.destroy();await new Promise(resolve=>server.close(resolve));},get activeRequests(){return active;}};
}
export function localOrigin(origin){const u=new URL(origin);if(u.protocol!=='http:'||u.hostname!=='127.0.0.1'||!u.port||u.pathname!=='/'||u.search||u.hash||u.username||u.password)fail('NON_LOOPBACK_DESTINATION');return u.origin;}
export function request(origin,method,path,{data,bytes,headers={},signal,maxResponseBytes=128*1024}={}){
  origin=localOrigin(origin);if(typeof path!=='string'||!path.startsWith('/')||path.startsWith('//')||path.includes('://'))fail('INVALID_PATH');
  const payload=bytes??(data===undefined?null:Buffer.from(JSON.stringify(data)));
  return new Promise((resolve,reject)=>{
    const req=http.request(origin+path,{method,agent:false,signal,headers:{...headers,...(payload?{'Content-Length':payload.length}:{}),'Content-Type':bytes?'audio/wav':'application/json'}},res=>{
      const parts=[];let size=0;
      res.on('data',c=>{size+=c.length;if(size>maxResponseBytes){res.destroy(Object.assign(new Error('RESPONSE_LIMIT'),{code:'RESPONSE_LIMIT'}));return;}parts.push(c);});
      res.on('error',reject);res.on('end',()=>{let result;try{result=JSON.parse(Buffer.concat(parts).toString('utf8'));}catch{return reject(Object.assign(new Error('INVALID_RESPONSE'),{code:'INVALID_RESPONSE'}));}
        if(res.statusCode<200||res.statusCode>=300)return reject(Object.assign(new Error(result.error??'HTTP_ERROR'),{code:result.error??'HTTP_ERROR',status:res.statusCode}));resolve(result);});
    });
    req.setTimeout(5000,()=>req.destroy(Object.assign(new Error('HTTP_TIMEOUT'),{code:'HTTP_TIMEOUT'})));
    req.on('error',reject);req.end(payload);
  });
}
