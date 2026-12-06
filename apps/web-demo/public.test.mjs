import http from 'node:http';import test from 'node:test';import assert from 'node:assert/strict';import {mkdtemp,mkdir,writeFile} from 'node:fs/promises';import {resolve,join} from 'node:path';import {createDemo} from './server.mjs';
const fetch=(url,options={})=>new Promise((resolve,reject)=>{const req=http.request(url,options,res=>{const chunks=[];res.on('data',c=>chunks.push(c));res.on('end',()=>{const body=Buffer.concat(chunks).toString();resolve({status:res.statusCode,headers:new Headers(res.headers),text:async()=>body,json:async()=>JSON.parse(body)});});});req.on('error',reject);req.end();});
test('public entry needs no invite; external navigation and pending video work without granting cross-site writes',async()=>{
 const root=resolve('ops/evidence/private');await mkdir(root,{recursive:true});const directory=await mkdtemp(join(root,'public-web-'));
 const demo=await createDemo({directory,publicOrigin:'https://demo.example.test',publicAccess:true,providers:{catalog:()=>[]}});await new Promise(r=>demo.server.listen(0,'127.0.0.1',r));
 const url=`http://127.0.0.1:${demo.server.address().port}`,headers={Host:'demo.example.test'};
 try{
  assert.equal((await fetch(url+'/session',{method:'POST',headers})).status,200);
  for(const path of ['/','/video'])assert.equal((await fetch(url+path,{headers:{...headers,'Sec-Fetch-Site':'cross-site','Sec-Fetch-Mode':'navigate'}})).status,200);
  assert.equal((await fetch(url+'/session',{method:'POST',headers:{...headers,'Sec-Fetch-Site':'cross-site'}})).status,403);
  assert.deepEqual(await fetch(url+'/experience-config',{headers}).then(r=>r.json()),{publicAccess:true});
  assert.deepEqual(await fetch(url+'/video-status',{headers}).then(r=>r.json()),{available:false});assert.equal((await fetch(url+'/demo-video.mp4',{headers})).status,404);
  const bytes=Buffer.concat([Buffer.from([0,0,0,24]),Buffer.from('ftypisom0000000000000000')]);await mkdir(join(directory,'media'));await writeFile(join(directory,'media/demo.mp4'),bytes);
  assert.equal((await fetch(url+'/video-status',{headers}).then(r=>r.json())).available,true);
  const range=await fetch(url+'/demo-video.mp4',{headers:{...headers,Range:'bytes=4-7'}});assert.equal(range.status,206);assert.equal(await range.text(),'ftyp');
  assert.equal((await fetch(url+'/demo-video.mp4',{headers:{...headers,Range:'bytes=900-1000'}})).status,416);
  const head=await fetch(url+'/demo-video.mp4',{method:'HEAD',headers});assert.equal(Number(head.headers.get('content-length')),bytes.length);assert.equal(await head.text(),'');
 }finally{await demo.close();}
});
