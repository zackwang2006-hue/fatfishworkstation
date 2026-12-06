import {Store} from '../../../foundation/store.mjs';
import {createServer} from '../../../foundation/server.mjs';
import {Attachments} from '../../../foundation/attachments.mjs';
import http from 'node:http';
import {mkdirSync,writeFileSync} from 'node:fs';
import {fileURLToPath} from 'node:url';
import {resolve,dirname} from 'node:path';
const root=resolve(dirname(fileURLToPath(import.meta.url)),'..');
mkdirSync(resolve(root,'evidence/private'),{recursive:true});
const id=crypto.randomUUID(),store=new Store(resolve(root,`evidence/private/bill-fault-${id}.sqlite`)),device=store.issueDevice('Android isolated bill replay fault');
const attachments=new Attachments(store,{directory:resolve(root,`evidence/private/bill-fault-files-${id}`)}),upstream=createServer(store,{logger:()=>{},attachments});
let failPulls=0,skipPulls=0,resultPageHits=0;
const front=http.createServer(async(req,res)=>{try{
 if(req.headers.authorization!==`Bearer ${device.token}`){res.writeHead(401,{'content-type':'application/json'});return res.end(JSON.stringify({error:'UNAUTHORIZED'}));}
 if(req.url==='/__test/fail-pulls'){const parts=[];for await(const part of req)parts.push(part);const input=JSON.parse(Buffer.concat(parts).toString());failPulls=input.count;skipPulls=input.after??0;res.writeHead(200,{'content-type':'application/json'});return res.end(JSON.stringify({ok:true}));}
 if(req.url==='/__test/state'){res.writeHead(200,{'content-type':'application/json'});return res.end(JSON.stringify({failPulls,resultPageHits}));}
 if(req.url.startsWith('/v1/bills/commands/')&&req.url.includes('/records'))resultPageHits++;
 if(req.url.startsWith('/v1/sync/pull')&&skipPulls>0){skipPulls--;}else if(failPulls>0&&req.url.startsWith('/v1/sync/pull')){failPulls--;res.writeHead(503,{'content-type':'application/json'});return res.end(JSON.stringify({error:'SYNTHETIC_PULL_FAILURE'}));}
 const target=http.request({hostname:'127.0.0.1',port:upstream.address().port,path:req.url,method:req.method,headers:{...req.headers,host:`127.0.0.1:${upstream.address().port}`}},answer=>{res.writeHead(answer.statusCode,answer.headers);answer.pipe(res);});target.on('error',()=>{if(!res.headersSent)res.writeHead(502,{'content-type':'application/json'});res.end(JSON.stringify({error:'FIXTURE_UPSTREAM_FAILURE'}));});req.pipe(target);
 }catch{res.writeHead(500,{'content-type':'application/json'});res.end(JSON.stringify({error:'FIXTURE_ERROR'}));}});
upstream.listen(0,'127.0.0.1',()=>front.listen(0,'127.0.0.1',()=>{const url=`http://127.0.0.1:${front.address().port}`;writeFileSync(resolve(root,'evidence/private/billing-fault.credentials.local.json'),JSON.stringify({url,token:device.token}),{mode:0o600});console.log('Isolated billing failure fixture '+url);}));
const stop=()=>front.close(()=>upstream.close(()=>{store.close();process.exit(0);}));process.once('SIGTERM',stop);process.once('SIGINT',stop);
