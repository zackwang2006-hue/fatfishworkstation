import test from 'node:test';import assert from 'node:assert/strict';
import {join} from 'node:path';import {randomBytes} from 'node:crypto';
import {Store} from '../../foundation/store.mjs';import {Attachments} from '../../foundation/attachments.mjs';
import {Lifecycle} from '../lifecycle.mjs';import {snapshot,restoreSnapshot} from '../snapshot.mjs';import {start} from '../runtime.mjs';import {sha} from '../common.mjs';import {init,temp,cli,request} from './helpers.mjs';
test('B4 extracted deployment restores HTTPS pairing, records, chat, memory, attachment and rejects old identity',async()=>{
 const f=await init(),s=new Store(join(f.root,'foundation/jingjing.sqlite')),d=s.issueDevice('old B4'),actor=s.authenticate(d.token),epoch=s.epoch;
 s.manual(actor,{epoch,command_id:'write',entity_id:'record',base_version:0,action:'create',payload:{title:'B4完整数据'}});
 const oldInvite=new Lifecycle(s).invite('old pending');
 s.chat.create(actor,{epoch,request_id:'create',conversation_id:'chat',title:'B4聊天'});
 s.chat.send(actor,'chat',{epoch,request_id:'send',message_id:'message',run_id:'run',provider_id:'fixture',text:'我喜欢学习',attachments:[]},{provider:{id:'fixture',configured:true,capabilities:{text:true}}});
 const task=s.tx(()=>s.memory.enqueue('message','fixture'));s.memory.startTask(actor,task);s.memory.commitFacts(actor,task,{facts:[{fact_key:'preference.learning',kind:'preference',value:'喜欢学习',start:0,end:5}]},null);
 const bytes=Buffer.from(JSON.stringify({fixture:'B4附件完整内容'})),id=sha(bytes);await new Attachments(s,{directory:join(f.root,'foundation/attachments')}).upload(actor,(async function*(){yield bytes;})(),{epoch,expectedSha256:id,filename:'fixture.json',mime:'application/json'});s.close();
 const backup=join(temp(),'backup'),target=join(temp(),'restored');snapshot(f.root,backup);restoreSnapshot(backup,target);
 await assert.rejects(start(target),/RESTORE_REVIEW_REQUIRED/);assert.equal(cli(target,['activate-restored','REVIEWED_NEW_EPOCH']).status,0);
 const r=await start(target);try{
 const config=f.config;await assert.rejects(request(config,'/ops/health',{trust:false}));
 const fresh=randomBytes(32).toString('base64url');
 const stale=await request(config,'/ops/v1/pair',{body:{code:oldInvite.code,token:fresh,request_id:'stale'}});assert.notEqual(stale.status,200);
 const invite=r.lifecycle.invite('new B4'),body={code:invite.code,token:fresh,request_id:'new'};
 const paired=await request(config,'/ops/v1/pair',{body});assert.equal(paired.status,200);assert.deepEqual((await request(config,'/ops/v1/pair',{body})).body,paired.body);
 const newEpoch=r.store.epoch;assert.notEqual(newEpoch,epoch);
 const paths=['/v1/records','/v1/chat/conversations/chat/messages?epoch='+newEpoch,'/v1/memory/search?epoch='+newEpoch,'/v1/attachments/'+id+'/content'];
 for(const path of paths)assert.equal((await request(config,path,{token:d.token})).status,401);
 assert.equal((await request(config,paths[0],{token:fresh})).body.records[0].title,'B4完整数据');
 const chat=await request(config,paths[1],{token:fresh});assert.equal(chat.status,200);assert(JSON.stringify(chat.body).includes('我喜欢学习'));
 const memory=await request(config,paths[2],{token:fresh});assert.equal(memory.status,200);assert(JSON.stringify(memory.body).includes('喜欢学习'));
 assert.deepEqual((await request(config,paths[3],{token:fresh})).body,JSON.parse(bytes));
 assert.notEqual((await request(config,'/v1/records',{token:fresh,body:{epoch,command_id:'stale-write',entity_id:'bad',base_version:0,action:'create',payload:{title:'must not write'}}})).status,200);assert.equal(r.store.record('bad'),null);
 }finally{await r.stop();}
});
