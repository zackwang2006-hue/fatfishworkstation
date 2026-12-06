import test from 'node:test';import assert from 'node:assert/strict';import http from 'node:http';import {mkdtemp,mkdir} from 'node:fs/promises';import {resolve,join} from 'node:path';import {setTimeout as delay} from 'node:timers/promises';import {createDemo} from './server.mjs';
test('fragmented UTF8, stable send replay, continuous context and private session boundary',async()=>{
 const root=resolve('ops/evidence/private');await mkdir(root,{recursive:true});const directory=await mkdtemp(join(root,'web-unit-'));const contexts=[];
 const providers={catalog:()=>[{id:'deepseek-main',name:'synthetic',configured:true,capabilities:{text:true,tools:true,attachments:false}}],async *stream(input){contexts.push(input.messages);yield {type:'delta',text:'已收到'};yield {type:'done'};}};
 const demo=await createDemo({directory,providers});await new Promise(r=>demo.server.listen(0,'127.0.0.1',r));const origin=`http://127.0.0.1:${demo.server.address().port}`;
 try{const session=await fetch(origin+'/session',{method:'POST'});const cookie=session.headers.get('set-cookie').split(';')[0];const get=()=>fetch(origin+'/state',{headers:{Cookie:cookie}}).then(r=>r.json());
 const input={text:'中文分块内容🐳',request_id:'stable'},bytes=Buffer.from(JSON.stringify(input));
 const sent=await new Promise((ok,no)=>{const req=http.request(origin+'/send',{method:'POST',headers:{Cookie:cookie,'Content-Type':'application/json'}},res=>{let s='';res.on('data',c=>s+=c);res.on('end',()=>ok({status:res.statusCode,value:JSON.parse(s)}));});req.on('error',no);(async()=>{for(const b of bytes){req.write(Buffer.from([b]));await delay(1);}req.end();})();});assert.equal(sent.status,200);
 for(let i=0;i<100&&(await get()).runs.some(r=>r.status==='running'||r.status==='queued');i++)await delay(10);
 const replay=await fetch(origin+'/send',{method:'POST',headers:{Cookie:cookie,'Content-Type':'application/json'},body:JSON.stringify(input)});assert.deepEqual(await replay.json(),sent.value);assert.equal((await get()).messages.filter(m=>m.role==='user').length,1);assert.equal((await get()).messages[0].text,input.text);
 assert.equal((await fetch(origin+'/send',{method:'POST',headers:{Cookie:cookie,'Content-Type':'application/json'},body:JSON.stringify({...input,text:'changed'})})).status,409);
 await fetch(origin+'/send',{method:'POST',headers:{Cookie:cookie,'Content-Type':'application/json'},body:JSON.stringify({text:'第二轮',request_id:'next'})});for(let i=0;i<100&&contexts.length<2;i++)await delay(10);assert.equal(contexts[1].filter(m=>m.role==='user').length,2);
 const other=await fetch(origin+'/session',{method:'POST'}),otherCookie=other.headers.get('set-cookie').split(';')[0];assert.equal((await fetch(origin+'/state',{headers:{Cookie:otherCookie}}).then(r=>r.json())).messages.length,0);
 }finally{await demo.close();}
});
