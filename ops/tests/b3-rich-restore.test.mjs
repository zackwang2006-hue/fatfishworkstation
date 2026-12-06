import test from 'node:test';
import assert from 'node:assert/strict';
import {join} from 'node:path';
import {readFileSync} from 'node:fs';
import {ChatRuntime} from '../../foundation/chat-runtime.mjs';
import {Store} from '../../foundation/store.mjs';
import {snapshot,restoreSnapshot} from '../snapshot.mjs';
import {init,temp} from './helpers.mjs';
test('B3 unified restore retains chat, pending memory and original command receipts with TLS bytes',async()=>{
 const f=await init(),s=new Store(join(f.root,'foundation/jingjing.sqlite'));
 const device=s.issueDevice('synthetic B3'),actor=s.authenticate(device.token),epoch=s.epoch;
 const command={epoch,command_id:'b3-command',entity_id:'b3-record',base_version:0,action:'create',payload:{title:'恢复完整内容 🐳'}};
 s.manual(actor,command);
 s.chat.create(actor,{epoch,request_id:'conversation',conversation_id:'conversation',title:'保留聊天'});
 s.chat.send(actor,'conversation',{epoch,request_id:'send',message_id:'message',run_id:'run',provider_id:'fixture',text:'我喜欢晚上学习',attachments:[]},{provider:{id:'fixture',configured:true,capabilities:{text:true}}});
 s.chat.started('run');s.chat.delta('run','已保存的部分回复');
 const task=s.tx(()=>s.memory.enqueue('message','fixture'));
 const tables=['records','commands','chat_messages','chat_conversations','chat_runs','memory_entities'];
 const capture=db=>Object.fromEntries(tables.map(t=>[t,db.prepare('SELECT * FROM '+t+' ORDER BY id').all()]));
 const before=capture(s.db);s.close();
 const backup=join(temp(),'snapshot'),target=join(temp(),'restored');snapshot(f.root,backup);restoreSnapshot(backup,target);
 const restored=new Store(join(target,'foundation/jingjing.sqlite'));
 try{const after=capture(restored.db);for(const table of ['records','commands','chat_conversations'])assert.deepEqual(after[table],before[table]);
 const messages=rows=>rows.map(row=>{const j=JSON.parse(row.json);return {id:j.id,text:j.text,role:j.role,attachments:j.attachments};});
 assert.deepEqual(messages(after.chat_messages),messages(before.chat_messages));
 assert.deepEqual(after.chat_runs,before.chat_runs);const runtime=new ChatRuntime(restored);try{assert.equal(restored.chat.raw('run','run').status,'interrupted');}finally{runtime.close();}assert.equal(restored.memory.raw(task).status,'interrupted');assert.equal(restored.memory.settings().paused,true);assert.throws(()=>restored.authenticate(device.token));assert(restored.memory.raw(task));assert.notEqual(restored.epoch,epoch);}finally{restored.close();}
 for(const name of ['server.crt','server.key'])assert.deepEqual(readFileSync(join(target,'secrets/tls',name)),readFileSync(join(f.root,'secrets/tls',name)));
});
