import test from 'node:test';import assert from 'node:assert/strict';
import {mkdtempSync,mkdirSync} from 'node:fs';import {resolve,join} from 'node:path';
import {setTimeout as delay} from 'node:timers/promises';
import {Store} from '../store.mjs';import {ChatRuntime} from '../chat-runtime.mjs';
import {validateToolCall} from '../agent-tools.mjs';
test('schema diagnostics expose only known field paths, never unknown user keys',()=>{
 assert.throws(()=>validateToolCall({id:'q',name:'query_records',arguments:{type:'event',query:'test',cursor:null,limit:5}}),e=>e.details.validation.path==='$.cursor'&&e.details.validation.reason==='type');
 assert.doesNotThrow(()=>validateToolCall({id:'q',name:'query_records',arguments:{type:'event',query:'test',cursor:'',limit:5}}));
 assert.throws(()=>validateToolCall({id:'x',name:'read_record',arguments:{secret_user_key:'private'}}),e=>e.details.validation.path==='$.id');
 assert.throws(()=>validateToolCall({id:'x',name:'read_record',arguments:{id:'valid',secret_user_key:'private'}}),e=>JSON.stringify(e.details)==='{"validation":{"path":"$","reason":"unknown_property"}}');
});
test('invalid known tool is audited, not executed, then corrected within bounded agent loop',async()=>{
 const base=resolve('foundation/evidence/private');mkdirSync(base,{recursive:true});const store=new Store(join(mkdtempSync(join(base,'schema-repair-')),'db.sqlite')),device=store.issueDevice('owner'),actor=store.authenticate(device.token);
 const provider={id:'fixture',name:'Fixture',configured:true,capabilities:{text:true,tools:true,attachments:false}};let round=0;
 const runtime=new ChatRuntime(store,{providers:{catalog:()=>[provider],async *stream(input){round++;if(round===1)yield {type:'tool_call',id:'bad',name:'propose_records',arguments:{summary:'draft',mutations:[{entity_id:'created',base_version:0,action:'create',payload:{title:'test'}}],issues:[]}};
 else if(round===2){const feedback=JSON.parse(input.messages.at(-1).text);assert.equal(feedback.validation.path,'$.source_ids');assert.equal(store.record('created'),null);yield {type:'tool_call',id:'good',name:'propose_records',arguments:{summary:'draft',mutations:[{entity_id:'created',base_version:0,action:'create',payload:{title:'test'}}],issues:[],source_ids:[]}};}
 else yield {type:'delta',text:'等待确认'};yield {type:'done'};}},memoryOptions:{automatic:false}});
 try{store.chat.create(actor,{epoch:store.epoch,request_id:'c',conversation_id:'c',title:'test'});await runtime.send(actor,'c',{epoch:store.epoch,request_id:'send',message_id:'m',run_id:'r',provider_id:'fixture',text:'Create test draft',attachments:[]});for(let i=0;i<500&&['queued','running'].includes(store.chat.raw('run','r').status);i++)await delay(10);assert.equal(store.chat.raw('run','r').status,'completed');assert.equal(round,3);assert.equal(store.record('created'),null);const calls=store.db.prepare("SELECT json FROM agent_entities WHERE kind='tool_call'").all().map(r=>JSON.parse(r.json));assert.equal(calls[0].status,'failed');assert.equal(calls[0].error.code,'INVALID_AGENT_INPUT');assert.equal(calls[1].status,'completed');}
 finally{runtime.close();await Promise.allSettled([...runtime.running.values()].map(t=>t.promise));store.close();}
});
