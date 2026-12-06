import test from 'node:test';
import assert from 'node:assert/strict';
import { mkdir,mkdtemp,readFile } from 'node:fs/promises';
import { join } from 'node:path';
import { once } from 'node:events';
import { setTimeout as delay } from 'node:timers/promises';
import { Store } from '../../../foundation/store.mjs';
import { createServer } from '../../../foundation/server.mjs';
import { DesktopController } from '../controller.mjs';
import { encodePcmWav } from '../ui/voice-audio.mjs';
import { validateVoiceTask,validateVoiceProvider,validateVoiceMutation,validateVoiceReceipt } from '../shared.mjs';
import { validateLocalVoiceAudio } from '../voice-client.mjs';

const provider={id:'asr-fixture',name:'Explicit synthetic ASR fixture',kind:'openai_transcription',model:'synthetic',configured:true};
const audio=()=>encodePcmWav([Int16Array.from({length:16000},(_,i)=>Math.round(Math.sin(i/13)*10000))],16000);
async function setup(t,{text='明天下午三点安排学习 📚',transcribe,configured=true}={}){
  const parent=new URL('../.test-data/voice-http/',import.meta.url);await mkdir(parent,{recursive:true});const root=await mkdtemp(new URL('case-',parent)),store=new Store(join(root,'server.sqlite')),device=store.issueDevice('voice-native-owner'),second=store.issueDevice('voice-other-owner');let calls=0,current=device;
  const server=createServer(store,{voiceProviders:{catalog:()=>({providers:configured?[provider]:[],configuration_error:null}),transcribe:async input=>{calls++;return transcribe?transcribe(input):{text,usage:null};}},chatProviders:{catalog:()=>[{id:'chat-fixture',name:'Synthetic chat fixture',configured:true,capabilities:{text:true,tools:false,attachments:false}}],async *stream(){yield{type:'delta',text:'Fixture reply'};yield{type:'done'};}},chatOptions:{memoryOptions:{automatic:false}},logger(){}});
  server.listen(0,'127.0.0.1');await once(server,'listening');const baseUrl='http://127.0.0.1:'+server.address().port,clients=[],vault={info:()=>({configured:true}),token:()=>current.token};
  async function open(){const c=await DesktopController.open({dataDir:join(root,'client'),vault});clients.push(c);await c.settings({baseUrl});await c.sync();await c.syncChat();return c;}
  let c=await open();await c.voiceState();
  t.after(async()=>{for(const client of clients)if(!client.local.closed)await client.close();await server.voiceRuntime.close();server.chatRuntime.close();server.closeAllConnections();await new Promise(r=>server.close(r));store.close();});
  return {root,store,server,c,open,device,second,setDevice:d=>{current=d;},calls:()=>calls};
}
const draft=(c,text='原文字')=>c.saveChatDraft({title:'语音确认目标',text,provider_id:'chat-fixture',attachments:[]});
const begin=(c,d)=>c.voiceBegin({conversation_id:d.conversation_id,provider_id:'asr-fixture'});
async function terminal(c,id){for(let n=0;n<80;n++){const item=await c.voiceRefresh({id});if(['completed','failed','cancelled','interrupted'].includes(item.task.status))return item;await delay(15);}throw Error('VOICE_FIXTURE_TIMEOUT');}

test('shared voice1 accepts all 14 complete golden entities and rejects all 20 invalid entities',async()=>{const fixtures=JSON.parse(await readFile(new URL('../../../foundation/contracts/voice-fixtures.json',import.meta.url),'utf8'));const validate=x=>x.kind==='task'?validateVoiceTask(x.entity):x.kind==='provider'?validateVoiceProvider(x.entity):x.kind==='receipt'?validateVoiceReceipt(x.entity):validateVoiceMutation(x.operation??x.kind,x.entity);for(const x of fixtures.valid)validate(x);for(const x of fixtures.invalid)assert.throws(()=>validate(x),x.name);assert.equal(fixtures.valid.length,14);assert.equal(fixtures.invalid.length,20);});

test('real HTTP voice creates no chat or business until owner edits and atomically fills exact original draft',async t=>{
  const f=await setup(t),c=f.c,d=draft(c),item=begin(c,d);assert.equal(c.snapshot().chat.messages.length,0);await c.voiceSubmit({id:item.id,audio:audio()});const done=await terminal(c,item.id);assert.equal(done.task.audio.sample_count,16000);assert.equal(done.task.audio.duration_ms,1000);assert.equal(done.task.audio_state,'deleted');assert.equal(done.task.usage,null);assert.equal(c.voice.audio.size,0);assert.equal(f.calls(),1);assert.equal(c.snapshot().chat.messages.length,0);assert.equal(c.cache.list().length,0);
  const edited=c.voiceEdit({id:item.id,text:'改为周五 18:30，金额 12.34 元。'}),preview=c.voiceReview({id:item.id});assert.equal(preview.original.text,'原文字');assert.equal(preview.result_text,'原文字\n改为周五 18:30，金额 12.34 元。');c.voiceConsume({id:item.id,editor_revision:edited.editor_revision,review_hash:c.voiceReview({id:item.id}).review_hash});const applied=c.snapshot().chat.drafts.find(x=>x.conversation_id===d.conversation_id);assert.equal(applied.text,preview.result_text);assert.equal(applied.provider_id,d.provider_id);assert.deepEqual(applied.attachments,d.attachments);assert.equal(applied.revision,d.revision+1);assert.equal(c.snapshot().chat.requests.length,0);c.voiceConsume({id:item.id,editor_revision:edited.editor_revision,review_hash:c.voiceReview({id:item.id}).review_hash});assert.deepEqual(c.snapshot().chat.drafts.find(x=>x.conversation_id===d.conversation_id),applied);
  const sent=c.sendChat({conversation_id:d.conversation_id,revision:applied.revision});await c.syncChat();assert.equal(c.snapshot().chat.messages.find(m=>m.id===sent.message_id).text,preview.result_text);assert.equal(f.calls(),1);
});

test('lost start receipt and process reopen recover original task by GET without reupload or second ASR',async t=>{
  const f=await setup(t),c=f.c,item=begin(c,draft(c));let starts=0;c.fetcher=async(url,options)=>{const response=await fetch(url,options);if(String(url).endsWith('/start')){starts++;await response.text();throw Error('SIMULATED_ACK_LOST');}return response;};await assert.rejects(c.voiceSubmit({id:item.id,audio:audio()}),/SIMULATED_ACK_LOST/);assert.equal(c.voice.audio.size,0);const original=c.snapshot().voice.tasks[0];await c.close();const reopened=await f.open();await reopened.voiceState();const done=await terminal(reopened,item.id);assert.equal(done.task.status,'completed');assert.equal(done.editor_text,'明天下午三点安排学习 📚');assert.deepEqual(done.request_ids,original.request_ids);assert.equal(f.calls(),1);assert.equal(starts,1);assert.equal(reopened.snapshot().chat.drafts[0].text,'原文字');
});

test('lost create receipt keeps original metadata; read recovery never uploads or starts a paid task',async t=>{
  const f=await setup(t),c=f.c,item=begin(c,draft(c));c.fetcher=async(url,options)=>{const response=await fetch(url,options);if(options?.method==='POST'&&String(url).endsWith('/voice/tasks')){await response.text();throw Error('LOST_CREATE_RECEIPT');}return response;};await assert.rejects(c.voiceSubmit({id:item.id,audio:audio()}),/LOST_CREATE_RECEIPT/);c.fetcher=fetch;const recovered=await c.voiceRefresh({id:item.id});assert.equal(recovered.task.status,'awaiting_upload');assert.equal(recovered.local_audio_state,'cleared');assert.equal(f.calls(),0);assert.equal((await c.voiceContinue({id:item.id})).task.status,'awaiting_upload');assert.equal(f.calls(),0);const cancelled=await c.voiceCancel({id:item.id});assert.equal(cancelled.task.status,'cancelled');assert.equal(cancelled.task.audio_state,'deleted');
});

test('edited transcript survives reopen and changed original draft requires explicit complete re-review',async t=>{
  const f=await setup(t),c=f.c,d=draft(c),item=begin(c,d);await c.voiceSubmit({id:item.id,audio:audio()});await terminal(c,item.id);const edited=c.voiceEdit({id:item.id,text:'完整更正 🐳\n结尾'});c.saveChatDraft({...d,text:'另外修改的完整草稿'});assert.throws(()=>c.voiceConsume({id:item.id,editor_revision:edited.editor_revision,review_hash:c.voiceReview({id:item.id}).review_hash}),/VOICE_DRAFT_CHANGED/);await c.close();const r=await f.open();await r.voiceState();assert.equal(r.snapshot().voice.tasks[0].editor_text,edited.editor_text);assert(r.voiceReview({id:item.id}).draft_changed);const reviewed=r.voiceReview({id:item.id,rebase:true});assert.equal(reviewed.result_text,'另外修改的完整草稿\n完整更正 🐳\n结尾');r.voiceConsume({id:item.id,editor_revision:edited.editor_revision,review_hash:r.voiceReview({id:item.id}).review_hash});assert.equal(r.snapshot().chat.drafts[0].text,reviewed.result_text);
});

test('credential switch rejects late task response and isolates old voice intentions without retargeting',async t=>{
  const f=await setup(t),c=f.c,item=begin(c,draft(c));await c.voiceSubmit({id:item.id,audio:audio()});await terminal(c,item.id);const saved=c.snapshot().voice.tasks[0];let release,entered;const gate=new Promise(r=>release=r),seen=new Promise(r=>entered=r);c.fetcher=async(...args)=>{const response=await fetch(...args);if(String(args[0]).includes('/voice/tasks/'+item.id+'?')){entered();await gate;}return response;};const pending=c.voiceRefresh({id:item.id});await seen;f.setDevice(f.second);release();await assert.rejects(pending,/VOICE_IDENTITY_CHANGED/);assert.equal(c.snapshot().voice.tasks.length,0);c.fetcher=fetch;await c.voiceState();assert.equal(c.snapshot().voice.tasks.length,0);assert.equal(c.voiceRetained()[0].id,item.id);assert.throws(()=>c.voiceConsume({id:item.id,editor_revision:saved.editor_revision,review_hash:c.voiceReview({id:item.id}).review_hash}),/VOICE_LOCAL_TASK_NOT_FOUND/);f.setDevice(f.device);assert.equal(c.snapshot().voice.tasks[0].task.id,item.id);assert.equal(f.calls(),1);
});

test('cancel during running recognition cleans audio and late provider text cannot fill chat',async t=>{
  let invoked;const seen=new Promise(r=>invoked=r);const f=await setup(t,{transcribe:async({signal})=>{invoked();await new Promise(r=>signal.addEventListener('abort',r,{once:true}));return {text:'迟到的旧转写',usage:null};}}),c=f.c,d=draft(c),item=begin(c,d);await c.voiceSubmit({id:item.id,audio:audio()});await seen;const cancelled=await c.voiceCancel({id:item.id});assert.equal(cancelled.task.status,'cancelled');assert.equal(cancelled.editor_text,'');assert.equal(cancelled.local_audio_state,'cleared');assert.throws(()=>c.voiceConsume({id:item.id,editor_revision:0,review_hash:c.voiceReview({id:item.id}).review_hash}),/VOICE_REVIEW_CHANGED/);assert.equal(c.snapshot().chat.drafts[0].text,d.text);assert.equal(f.calls(),1);
});

test('same-version altered task and unknown extra fields never overwrite complete cached result',async t=>{
  const f=await setup(t),c=f.c,item=begin(c,draft(c));await c.voiceSubmit({id:item.id,audio:audio()});const done=await terminal(c,item.id);for(const mode of ['changed','extra']){c.fetcher=async(...args)=>{const response=await fetch(...args);if(String(args[0]).includes('/voice/tasks/'+item.id+'?')){const body=await response.json();if(mode==='changed')body.task.text='changed';else body.task.unknown='extra';return Response.json(body);}return response;};await assert.rejects(c.voiceRefresh({id:item.id}),/INVALID_VOICE_TASK/);assert.deepEqual(c.snapshot().voice.tasks[0].task,done.task);}c.fetcher=fetch;
});

test('unconfigured voice and invalid local WAV produce no paid calls or persisted audio',async t=>{
  const f=await setup(t,{configured:false}),c=f.c,d=draft(c);assert.throws(()=>begin(c,d),/VOICE_NOT_CONFIGURED/);assert.equal(c.snapshot().voice.tasks.length,0);assert.equal(f.calls(),0);for(const bytes of [new Uint8Array(1),new Uint8Array(3244),new Uint8Array(1920046)])assert.throws(()=>validateLocalVoiceAudio(bytes),/VOICE_AUDIO_INVALID/);const good=audio();validateLocalVoiceAudio(good);const corrupt=good.slice();corrupt[22]=2;assert.throws(()=>validateLocalVoiceAudio(corrupt),/VOICE_AUDIO_INVALID/);
});

test('empty and over-limit merged transcripts never truncate or enter a draft',async t=>{
  const f=await setup(t,{text:''}),c=f.c,d=draft(c,'a'.repeat(16380)),item=begin(c,d);await c.voiceSubmit({id:item.id,audio:audio()});await terminal(c,item.id);assert.throws(()=>c.voiceConsume({id:item.id,editor_revision:1,review_hash:c.voiceReview({id:item.id}).review_hash}),/VOICE_REVIEW_CHANGED/);const edited=c.voiceEdit({id:item.id,text:'<script>纯文本 🐳</script>'}),review=c.voiceReview({id:item.id});assert.equal(review.original.text,d.text);assert.equal(review.edited,edited.editor_text);assert.equal(review.fits,false);assert.throws(()=>c.voiceConsume({id:item.id,editor_revision:edited.editor_revision,review_hash:c.voiceReview({id:item.id}).review_hash}),/INVALID_VOICE_INPUT/);assert.equal(c.snapshot().chat.drafts[0].text,d.text);assert.equal(c.snapshot().voice.tasks[0].editor_text,edited.editor_text);assert.equal(c.snapshot().chat.requests.length,0);
});

test('atomic voice consume survives process reopen and repeated old task fetch without a second append',async t=>{
  const f=await setup(t),c=f.c,d=draft(c),item=begin(c,d);await c.voiceSubmit({id:item.id,audio:audio()});const done=await terminal(c,item.id);c.voiceConsume({id:item.id,editor_revision:done.editor_revision,review_hash:c.voiceReview({id:item.id}).review_hash});const expected=c.snapshot().chat.drafts[0];await c.close();const r=await f.open();await r.voiceState();const refreshed=await r.voiceRefresh({id:item.id});assert.equal(refreshed.local_status,'consumed');assert.equal(refreshed.consumed,true);assert.equal(r.voiceConsume({id:item.id,editor_revision:done.editor_revision,review_hash:r.voiceReview({id:item.id}).review_hash}).already_consumed,true);assert.deepEqual(r.snapshot().chat.drafts[0],expected);assert.equal(r.snapshot().chat.requests.length,0);assert.equal(f.calls(),1);
});

test('identity-change local capture cleanup preserves original namespace and leaves no permanently busy recorder',async t=>{
  const f=await setup(t),c=f.c,d=draft(c),old=begin(c,d);f.setDevice(f.second);c.voiceAbandon({id:old.id,binding:old.binding});assert.equal(c.snapshot().voice.tasks.length,0);assert.equal(c.voiceRetained()[0].local_status,'interrupted');assert.equal(c.voiceRetained()[0].locally_cancelled,true);f.setDevice(f.device);const fresh=begin(c,d);assert.notEqual(fresh.id,old.id);assert.equal(c.snapshot().chat.drafts[0].text,d.text);assert.equal(f.calls(),0);
});

test('completed transcription remains editable and atomically fillable offline without a new network request',async t=>{
  const f=await setup(t),c=f.c,d=draft(c),item=begin(c,d);await c.voiceSubmit({id:item.id,audio:audio()});await terminal(c,item.id);let calls=0;c.fetcher=async()=>{calls++;throw Error('OFFLINE');};const edited=c.voiceEdit({id:item.id,text:'离线完整文字 🐳'});c.voiceConsume({id:item.id,editor_revision:edited.editor_revision,review_hash:c.voiceReview({id:item.id}).review_hash});assert.equal(c.snapshot().chat.drafts[0].text,'原文字\n离线完整文字 🐳');assert.equal(calls,0);assert.equal(f.calls(),1);
});

test('confirmation binds the displayed complete merged preview even when another rebase preserves editor revision',async t=>{
  const f=await setup(t),c=f.c,d=draft(c),item=begin(c,d);await c.voiceSubmit({id:item.id,audio:audio()});const done=await terminal(c,item.id),shown=c.voiceReview({id:item.id});c.saveChatDraft({...d,text:'确认期间更改的原稿'});const later=c.voiceReview({id:item.id,rebase:true});assert.equal(later.item.editor_revision,shown.item.editor_revision);assert.notEqual(later.review_hash,shown.review_hash);assert.throws(()=>c.voiceConsume({id:item.id,editor_revision:done.editor_revision,review_hash:shown.review_hash}),/VOICE_REVIEW_CHANGED/);assert.equal(c.snapshot().chat.drafts[0].text,'确认期间更改的原稿');c.voiceConsume({id:item.id,editor_revision:done.editor_revision,review_hash:later.review_hash});assert.equal(c.snapshot().chat.drafts[0].text,later.result_text);
});
