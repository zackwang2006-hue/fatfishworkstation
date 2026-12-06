import test from 'node:test';
import assert from 'node:assert/strict';
import {mkdtempSync,rmSync,readFileSync,writeFileSync} from 'node:fs';
import {join} from 'node:path';
import {tmpdir} from 'node:os';
import {createHash} from 'node:crypto';
import {once} from 'node:events';
import {Readable} from 'node:stream';
import {Store} from '../store.mjs';
import {Attachments} from '../attachments.mjs';
import {createServer} from '../server.mjs';
import {backupBundle,restoreBundle} from '../bundle.mjs';
const digest=b=>createHash('sha256').update(b).digest('hex');

test('real binary HTTP transfer checks auth, digest, disposition and duplicate retry',async t=>{
  const root=mkdtempSync(join(tmpdir(),'jingjing-transfer-')),store=new Store(join(root,'db.sqlite')),files=new Attachments(store,{directory:join(root,'files'),maxBytes:1024});
  const device=store.issueDevice('client'),agent=store.issueDevice('agent','agent'),server=createServer(store,{attachments:files,logger:()=>{}});
  server.listen(0,'127.0.0.1');await once(server,'listening');const origin=`http://127.0.0.1:${server.address().port}`;
  t.after(async()=>{await new Promise(r=>server.close(r));store.close();rmSync(root,{recursive:true,force:true});});
  const bytes=Buffer.from('%PDF-synthetic transfer fixture'),id=digest(bytes),path=`/v1/attachments/${id}?filename=${encodeURIComponent('测试流水.pdf')}&epoch=${store.epoch}`;
  const upload=(body=bytes,token=device.token,endpoint=path)=>fetch(origin+endpoint,{method:'PUT',headers:{'X-Jingjing-Protocol':'4',Authorization:`Bearer ${token}`,'Content-Type':'application/pdf'},body});
  assert.equal((await upload(bytes,agent.token)).status,403);
  assert.equal((await upload(Buffer.alloc(2048))).status,413);
  assert.equal((await upload(Buffer.from('wrong'))).status,422);
  const done=await upload();assert.equal(done.status,200);assert.equal((await done.json()).status,'complete');assert.equal((await upload()).status,200);
  const list=await fetch(origin+'/v1/attachments',{headers:{'X-Jingjing-Protocol':'4',Authorization:`Bearer ${device.token}`}});assert.equal((await list.json()).attachments.length,1);
  assert.equal((await fetch(origin+`/v1/attachments/${id}/content`)).status,401);
  const downloaded=await fetch(origin+`/v1/attachments/${id}/content`,{headers:{'X-Jingjing-Protocol':'4',Authorization:`Bearer ${agent.token}`}});
  assert.equal(downloaded.status,200);assert(downloaded.headers.get('content-disposition').startsWith('attachment;'));assert.equal(downloaded.headers.get('x-content-type-options'),'nosniff');assert.equal(downloaded.headers.get('x-content-sha256'),id);assert.deepEqual(Buffer.from(await downloaded.arrayBuffer()),bytes);
  const missing=await fetch(origin+`/v1/attachments/${'0'.repeat(64)}/content`,{headers:{'X-Jingjing-Protocol':'4',Authorization:`Bearer ${device.token}`}});assert.equal(missing.status,404);
});

test('database+attachment bundle restores exact snapshot, rejects tampering and keeps source unchanged',async t=>{
  const root=mkdtempSync(join(tmpdir(),'jingjing-bundle-')),store=new Store(join(root,'live.sqlite')),actor=store.authenticate(store.issueDevice('owner').token),files=new Attachments(store,{directory:join(root,'live-files')});
  t.after(()=>{store.close();rmSync(root,{recursive:true,force:true});});
  const bytes=Buffer.from('synthetic image bytes'),id=digest(bytes);
  await files.upload(actor,Readable.from([bytes]),{expectedSha256:id,filename:'示例.png',mime:'image/png',epoch:store.epoch});
  store.manual(actor,{epoch:store.epoch,command_id:'created',entity_id:'r',base_version:0,action:'create',payload:{title:'backup snapshot'}});
  const bundle=join(root,'bundle'),manifest=backupBundle(store,actor,files,bundle);assert.equal(manifest.attachments.files.length,1);
  const sourceChecksum=digest(readFileSync(join(bundle,'database.sqlite')));
  const newer=Buffer.from('newer object');await files.upload(actor,Readable.from([newer]),{expectedSha256:digest(newer),filename:'later.pdf',mime:'application/pdf',epoch:store.epoch});
  const restored=restoreBundle(bundle,join(root,'restored')),db=new Store(restored.database);
  try{const owner=db.authenticate(db.issueDevice('repair').token),restoredFiles=new Attachments(db,{directory:join(restored.path,'attachments')});assert.deepEqual(readFileSync(restoredFiles.get(owner,id).path),bytes);assert.equal(restoredFiles.list(owner).length,1);assert.equal(db.record('r').title,'backup snapshot');assert.notEqual(db.epoch,store.epoch);}finally{db.close();}
  assert.equal(digest(readFileSync(join(bundle,'database.sqlite'))),sourceChecksum);
  assert.throws(()=>restoreBundle(bundle,restored.path),{code:'DESTINATION_EXISTS'});
  writeFileSync(join(bundle,'attachments','objects',id),'broken');assert.throws(()=>restoreBundle(bundle,join(root,'broken-restore')),{code:'ATTACHMENT_INTEGRITY_FAILED'});
});
