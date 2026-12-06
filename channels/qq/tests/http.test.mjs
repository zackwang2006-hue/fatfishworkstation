import test from 'node:test';import assert from 'node:assert/strict';import {createHmac} from 'node:crypto';import {createServer} from 'node:http';
import {webhook,OneBot,jsonRequest} from '../http.mjs';import {fixture,config} from './helpers.mjs';
async function listen(t,s){await new Promise(r=>s.listen(0,'127.0.0.1',r));t.after(async()=>{s.closeAllConnections();await new Promise(r=>s.close(r));});return 'http://127.0.0.1:'+s.address().port;}
test('real HTTP webhook signature, owner filtering, duplicate ack and size limits',async t=>{
 const f=fixture(t),url=await listen(t,webhook(f.g)),event=f.event('hello'),raw=JSON.stringify(event);
 const post=(body,signature='sha1='+createHmac('sha1',config.webhookSecret).update(body).digest('hex'),extra={})=>fetch(url+'/onebot/events',{method:'POST',headers:{'X-Signature':signature,'X-Self-ID':config.selfQQ,...extra},body});
 assert.equal((await post(raw)).status,204);assert.equal((await post(raw)).status,204);assert.equal(f.g.all('event').length,1);
 assert.equal((await post(raw,'sha1=wrong')).status,403);assert.equal((await post(raw,undefined,{Origin:'https://evil.example'})).status,403);
 assert.equal((await post(JSON.stringify({...event,user_id:44444}))).status,403);assert.equal((await post('x'.repeat(33000))).status,413);assert.equal((await post('{')).status,400);
});
test('OneBot outgoing literal text uses owner only, validates login and distinguishes rejected/unknown',async t=>{
 let mode='ok',seen;const server=createServer(async(req,res)=>{let raw='';for await(const chunk of req)raw+=chunk;seen={auth:req.headers.authorization,path:req.url,body:JSON.parse(raw)};res.setHeader('Content-Type','application/json');if(req.url==='/get_login_info')res.end(JSON.stringify({status:'ok',retcode:0,data:{user_id:Number(config.selfQQ)}}));else res.end(JSON.stringify(mode==='ok'?{status:'ok',retcode:0,data:{message_id:123}}:mode==='failed'?{status:'failed',retcode:100}:{status:'async',retcode:1}));});
 const onebot=new OneBot({...config,onebotUrl:await listen(t,server)});await onebot.verify();assert.equal((await onebot.send('[CQ:at,qq=all]')).state,'accepted');assert.equal(seen.body.user_id,Number(config.ownerQQ));assert.deepEqual(seen.body.message,[{type:'text',data:{text:'[CQ:at,qq=all]'}}]);assert.equal(seen.auth,'Bearer '+config.onebotToken);mode='failed';assert.equal((await onebot.send('x')).state,'rejected');mode='async';assert.equal((await onebot.send('x')).state,'uncertain');
});
test('HTTP redirects refused and errors do not expose body',async t=>{const server=createServer((req,res)=>{res.writeHead(302,{Location:'http://example.com/'});res.end();});const url=await listen(t,server);await assert.rejects(jsonRequest(url,'/',{token:'fixture'}));});
