import test from 'node:test';import assert from 'node:assert/strict';import {mkdtemp,mkdir,readFile} from 'node:fs/promises';import {resolve,join} from 'node:path';
import {createDemo} from './server.mjs';
test('shared desktop persists domains, confines capabilities and attachments, isolates visitors and enforces model quota',async()=>{
 const root=resolve('ops/evidence/private');await mkdir(root,{recursive:true});let calls=0;
 const providers={catalog:()=>[{id:'deepseek-main',name:'test',configured:true,capabilities:{text:true,tools:true,attachments:false}}],async *stream(){calls++;yield {type:'delta',text:'test reply'};yield {type:'done'};}};
 const demo=await createDemo({directory:await mkdtemp(join(root,'desktop-test-')),providers,maxTotalSends:1});await new Promise(r=>demo.server.listen(0,'127.0.0.1',r));const url=`http://127.0.0.1:${demo.server.address().port}`;
 const session=async()=>{const r=await fetch(url+'/session',{method:'POST'});return r.headers.get('set-cookie').split(';')[0];};
 const cookie=await session();const rpc=async(action,payload={},identity=cookie)=>{const r=await fetch(url+'/desktop-api',{method:'POST',headers:{Cookie:identity,'Content-Type':'application/json'},body:JSON.stringify({action,payload})});return r.json();};
 try{
  assert.equal((await fetch(url+'/desktop-api',{method:'POST'})).status,401);
  const snapshot=await rpc('snapshot');assert(snapshot.ok);assert(snapshot.data.credentials.configured);assert(!JSON.stringify(snapshot).includes('Bearer '));
  for(const action of ['constructor','close','importCredentialsFile','resetCache','connectionAction','probeChatProvider'])assert.equal((await rpc(action,{action:'pair',path:'/etc/passwd'})).ok,false,action);
  assert.equal((await rpc('settings',{baseUrl:'https://example.com'})).ok,false);
  assert((await rpc('saveNote',{title:'persisted note',text:'content'})).ok);await rpc('snapshot');assert((await rpc('snapshot',{page:'随手记'})).data.notes.some(r=>r.title==='persisted note'));
  assert.equal((await rpc('snapshot',{page:'随手记'},await session())).data.notes.length,0);
  const png=await readFile('apps/windows/assets/icon.png');const file=await rpc('upload',{kind:'image',name:'test.png',bytes:png.toString('base64')});assert(file.ok,JSON.stringify(file));const image=await rpc('attachmentImage',{id:file.data.id});assert(image.ok);assert(image.data.startsWith('data:image/png;'));
  assert.equal((await rpc('upload',{kind:'image',name:'evil.html',bytes:Buffer.from('<script>alert(1)</script>').toString('base64')})).ok,false);
  for(let i=0;i<2;i++){const draft=await rpc('saveChatDraft',{text:'hello',provider_id:'deepseek-main'});assert(draft.ok);assert((await rpc('sendChat',{conversation_id:draft.data.conversation_id,revision:draft.data.revision})).ok);await rpc('snapshot');for(let n=0;n<30;n++){await new Promise(r=>setTimeout(r,20));await rpc('snapshot');} }
  assert.equal(calls,1);const final=(await rpc('snapshot')).data;assert(final.chat.requests.some(r=>r.error?.includes?.('MODEL_BUDGET_LIMIT')||r.error==='MODEL_BUDGET_LIMIT'),JSON.stringify(final.chat.requests));
  const html=await fetch(url+'/desktop/ui/index.html').then(r=>r.text());assert(html.includes('/desktop-bridge.js'));assert(html.includes('id="navigation"'));assert.equal((await fetch(url+'/desktop/assets/avatar/../../../../data/providers.local.json',{headers:{Cookie:cookie}})).status,404);
 }finally{await demo.close();}
});
