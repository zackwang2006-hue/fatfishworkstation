import assert from 'node:assert/strict';import http from 'node:http';import https from 'node:https';
import {readFile,mkdir,mkdtemp,writeFile} from 'node:fs/promises';import {resolve,join} from 'node:path';import {createDemo} from '../apps/web-demo/server.mjs';
const out=resolve('ops/evidence/web-https');await mkdir(out,{recursive:true});const dir=await mkdtemp(join(out,'private-'));
const release=JSON.parse(await readFile('ops/evidence/server-alpha3/delivery.json','utf8')),certRoot=join(release.fixture,'program/ops/evidence/private');
const cert=await readFile(join(certRoot,'test.crt')),key=await readFile(join(certRoot,'test.key'));let demo;
const proxy=https.createServer({cert,key},(req,res)=>{const upstream=http.request({hostname:'127.0.0.1',port:demo.server.address().port,path:req.url,method:req.method,headers:req.headers},r=>{res.writeHead(r.statusCode,r.headers);r.pipe(res);});upstream.on('error',()=>{res.writeHead(502);res.end();});req.pipe(upstream);});
await new Promise(r=>proxy.listen(0,'127.0.0.1',r));const origin=`https://127.0.0.1:${proxy.address().port}`,invite='synthetic-invite-abcdefghijklmnopqrstuvwxyz';
demo=await createDemo({directory:dir,publicOrigin:origin,invite});await new Promise(r=>demo.server.listen(0,'127.0.0.1',r));
function request(path,{body,headers={},trust=true}={}){return new Promise((ok,no)=>{const req=https.request(origin+path,{method:body?'POST':'GET',servername:'localhost',ca:trust?cert:undefined,headers:{...(body?{'Content-Type':'application/json'}:{}),...headers}},res=>{let raw='';res.on('data',c=>raw+=c);res.on('end',()=>ok({status:res.statusCode,headers:res.headers,raw}));});req.on('error',no);req.end(body?JSON.stringify(body):undefined);});}
let error;const checks={};
try{await assert.rejects(request('/',{trust:false}));checks.untrusted_ca_rejected=true;
 assert.equal((await request('/session',{body:{}})).status,403);assert.equal((await request('/session',{body:{},headers:{'X-Demo-Invite':invite,Origin:'https://evil.example'}})).status,403);checks.invite_and_origin_enforced=true;
 const session=await request('/session',{body:{},headers:{'X-Demo-Invite':invite,Origin:origin}});assert.equal(session.status,200);const cookie=session.headers['set-cookie'][0];assert(cookie.includes('Secure')&&cookie.includes('HttpOnly')&&cookie.includes('SameSite=Strict'));checks.secure_cookie=true;
 const state=await request('/state',{headers:{Cookie:cookie.split(';')[0],Origin:origin}});assert.equal(state.status,200);assert(!state.raw.includes('token'));checks.proxy_state_without_credentials=true;
 assert.equal((await request('/state',{headers:{Host:'evil.example','X-Forwarded-Host':new URL(origin).host,'X-Forwarded-Proto':'https'}})).status,403);checks.forwarded_headers_cannot_override_host=true;
}catch(e){error=e.message;}finally{proxy.closeAllConnections();await new Promise(r=>proxy.close(r));await demo.close();const report={passed:!error,error,checks,scope:'Local Node TLS proxy with test CA, not real Nginx or public deployment',native_ui:false};await writeFile(join(out,'result.json'),JSON.stringify(report,null,2));console.log(JSON.stringify(report));if(error)process.exitCode=1;}
