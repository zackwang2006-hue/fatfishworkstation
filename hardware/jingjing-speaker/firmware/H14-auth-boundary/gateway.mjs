/** Local simulation only. Connection identities are injected by the test harness, not authenticated TLS. */
import {randomUUID,createHash} from 'node:crypto';
import {validateVoiceWav} from '../../../../foundation/voice-runtime.mjs';
import {voiceId,validateVoiceMutation,validateVoiceReceipt,validateVoiceTask,VOICE_TERMINAL} from '../../../../foundation/contracts/voice.mjs';
import {canonical} from '../../../../foundation/store.mjs';
import {listen,jsonBody,request,reply,exact,fail,localOrigin} from '../H12-local-voice/transport.mjs';

export const LIMITS=Object.freeze({frameSamples:320,frameBytes:640,maxSamples:16000,minSamples:1600,maxConnections:2,maxAFEBlockSamples:4096,maxRecordingMs:60000});
const ownerKeys=['server_id','device_id','epoch','credential_revision'];
const same=(a,b)=>canonical(a)===canonical(b);
const hash=b=>createHash('sha256').update(b).digest('hex');
export function makeWav(pcm){
  const b=Buffer.alloc(44+pcm.length);b.write('RIFF',0);b.writeUInt32LE(b.length-8,4);b.write('WAVEfmt ',8);b.writeUInt32LE(16,16);b.writeUInt16LE(1,20);b.writeUInt16LE(1,22);b.writeUInt32LE(16000,24);b.writeUInt32LE(32000,28);b.writeUInt16LE(2,32);b.writeUInt16LE(16,34);b.write('data',36);b.writeUInt32LE(pcm.length,40);pcm.copy(b,44);return b;
}
export async function createGateway({backendOrigin,clock=()=>Date.now(),beforeAdopt=async()=>{}}={}){
  backendOrigin=localOrigin(backendOrigin);const connections=new Map(),events=[];let created=0,reclaimed=0,peak=0;
  const record=e=>{if(events.length===128)events.shift();events.push(e);};
  function live(c){if(c.retired||connections.get(c.id)!==c)fail('CONNECTION_RETIRED',403);}
  function collect(c){if(c.retired&&c.refs===0&&connections.get(c.id)===c){connections.delete(c.id);reclaimed++;}}
  function acquire(id){const c=connections.get(id);if(!c)fail('SYNTHETIC_CONNECTION_REQUIRED',401);live(c);c.refs++;return c;}
  function release(c){if(c.refs<=0)throw Error('LEASE_UNDERFLOW');c.refs--;collect(c);}
  function retire(id){const c=connections.get(id);if(!c)return false;c.retired=true;c.connected=false;if(c.session){c.session.revision++;wipe(c.session);c.session.mode='REVOKED';}collect(c);return true;}
  const wipe=s=>{s.pcm?.fill(0);s.pcm=null;s.buffered=0;};
  function sweep(){for(const c of connections.values()){const s=c.session;if(s?.mode==='RECORDING'&&clock()-s.started>LIMITS.maxRecordingMs){wipe(s);s.revision++;s.mode='EXPIRED';record({kind:'silent_capture_expired',session_id:s.scope.session_id});}}}
  function current(c,s){return !c.retired&&c.session===s&&same(c.owner,s.owner)&&c.connected;}
  function canAdvance(c,s,revision){return current(c,s)&&s.revision===revision&&s.mode==='SUBMITTING'&&!s.cancelled;}
  function guard(c,s,revision){if(!canAdvance(c,s,revision))fail('STALE_OR_STOPPED_SUBMISSION');}
  const headers=s=>({'X-H12-Actor':s.actor_key,'X-Jingjing-Protocol':'4'});
  function taskPath(s,suffix=''){return `/v1/voice/tasks/${s.task_id}${suffix}`;}
  async function backend(s,operation,bytes){
    let method,path,data;
    if(operation==='get'){method='GET';path=taskPath(s)+`?epoch=${s.owner.epoch}`;}
    else if(operation==='create'){method='POST';path='/v1/voice/tasks';data=s.create;}
    else if(operation==='upload'){method='PUT';path=taskPath(s,'/audio')+`?epoch=${s.owner.epoch}&request_id=${s.ids.upload}`;}
    else{method='POST';path=taskPath(s,'/'+operation);data={epoch:s.owner.epoch,request_id:s.ids[operation]};}
    if(data)validateVoiceMutation(operation,data);
    record({kind:'backend_request',operation,task_id:s.task_id,session_id:s.scope.session_id,generation:s.scope.generation});
    const result=await request(backendOrigin,method,path,{data,bytes,headers:headers(s)});
    if(operation==='get'){
      if(!exact(result,['epoch','device_id','task'])||result.epoch!==s.owner.epoch||result.device_id!==s.owner.device_id)fail('SNAPSHOT_OWNER_MISMATCH');
      const t=validateVoiceTask(result.task);
      if(t.id!==s.task_id||t.device_id!==s.owner.device_id||t.epoch!==s.owner.epoch||t.provider_id!=='synthetic'||t.language!==null||t.audio.sha256!==s.wavmeta.sha256||t.audio.bytes!==s.wavmeta.bytes)fail('SNAPSHOT_BINDING_MISMATCH');
      if(s.snapshot){
        if(t.version<s.snapshot.version)fail('STALE_TASK_VERSION');
        if(t.version===s.snapshot.version&&!same(t,s.snapshot))fail('EQUAL_VERSION_CONFLICT');
        if(t.version>s.snapshot.version&&VOICE_TERMINAL.includes(s.snapshot.status))fail('TERMINAL_REGRESSION');
      }
    }else{
      validateVoiceReceipt(result);
      if(result.epoch!==s.owner.epoch||result.device_id!==s.owner.device_id||result.task_id!==s.task_id||result.operation!==operation||result.request_id!==s.ids[operation])fail('RECEIPT_BINDING_MISMATCH');
    }
    return result;
  }
  async function cancelTask(c,s){
    if(!s.task_id||!same(c.owner,s.owner))return;
    try{await backend(s,'cancel');}catch(e){record({kind:'best_effort_cancel_failed',code:e.code??'TRANSPORT_ERROR'});}
  }
  async function submit(c,s){
    const revision=s.revision;const wav=makeWav(s.pcm.subarray(0,s.samples*2));wipe(s);
    try{
      s.wavmeta=validateVoiceWav(wav);s.task_id='task_'+randomUUID();s.ids=Object.fromEntries(['create','upload','start','cancel'].map(k=>[k,`${k}_${randomUUID()}`]));
      s.create={epoch:s.owner.epoch,request_id:s.ids.create,task_id:s.task_id,provider_id:'synthetic',audio_sha256:s.wavmeta.sha256,audio_bytes:s.wavmeta.bytes,language:null};
      guard(c,s,revision);await backend(s,'create');guard(c,s,revision);
      let r=await backend(s,'get');guard(c,s,revision);s.snapshot=r.task;if(r.task.status!=='awaiting_upload')fail('UPLOAD_NOT_READY');
      await backend(s,'upload',wav);guard(c,s,revision);
      r=await backend(s,'get');guard(c,s,revision);s.snapshot=r.task;if(r.task.status!=='ready')fail('START_NOT_READY');
      // Exactly one start attempt. A transport failure never generates a new ID or repeats it.
      s.start_dispatched=true;await backend(s,'start');guard(c,s,revision);s.mode='READ_ONLY';
      return {task_id:s.task_id,sample_count:s.wavmeta.sample_count,audio_sha256:s.wavmeta.sha256,read_only:true};
    }catch(e){
      if(s.cancelled)await cancelTask(c,s);
      if(c.session===s&&same(c.owner,s.owner)&&s.mode!=='REVOKED')s.mode=s.cancelled?'CANCELLED':'READ_ONLY';
      s.unknown_outcome=!s.cancelled;throw e;
    }finally{wav.fill(0);}
  }
  function bind(req){return acquire(req.headers['x-h12-connection']);}
  function scoped(c,input){
    live(c);const s=c.session;if(!s||!same(input.scope,s.scope)||input.recording_id!==s.recording_id||!same(c.owner,s.owner))fail('STALE_CONTEXT');
    if(!c.connected)fail('DISCONNECTED');return s;
  }
  function open(c,input,resume){
    live(c);if(!exact(input,['session_id','generation','recording_id','source','mic_run'])||!voiceId(input.session_id)||!voiceId(input.recording_id)||!Number.isSafeInteger(input.generation)||input.generation<=c.generation||input.source!=='synthetic_afe_mono'||input.mic_run!==true)fail('INVALID_SESSION');
    const old=c.session;
    if(!resume&&old&&['RECORDING','SUBMITTING'].includes(old.mode))fail('SESSION_BUSY');
    if(!resume&&old?.task_id&&!VOICE_TERMINAL.includes(old.snapshot?.status))fail('PREVIOUS_TASK_READ_ONLY');
    if(old){old.revision++;wipe(old);}
    c.generation=input.generation;c.connected=true;
    const scope={...c.owner,session_id:input.session_id,generation:input.generation};
    const s={owner:structuredClone(c.owner),actor_key:c.actor_key,scope,recording_id:input.recording_id,revision:0,seq:0,samples:0,buffered:0,maxBuffered:0,tail:false,mode:resume?'READ_ONLY':'RECORDING',started:clock(),pcm:resume?null:Buffer.alloc(LIMITS.maxSamples*2),cancelled:false,snapshot:null};
    if(resume&&old&&same(old.owner,c.owner)){for(const k of ['task_id','ids','create','wavmeta','snapshot','start_dispatched'])s[k]=old[k];}
    c.session=s;return {scope,recording_id:s.recording_id,mode:s.mode,task_id:s.task_id??null};
  }
  const endpoint=await listen(async(req,res)=>{
    const c=bind(req);try{const u=new URL(req.url,'http://127.0.0.1');if(req.method!=='POST')fail('ROUTE_NOT_ALLOWED',404);
    const input=await jsonBody(req);await beforeAdopt({path:u.pathname,connection:c.id});live(c);
    if(u.pathname==='/session'||u.pathname==='/reconnect'){reply(res,200,open(c,input,u.pathname==='/reconnect'));return;}
    const s=scoped(c,input);
    if(u.pathname==='/frame'){
      if(!exact(input,['scope','recording_id','sequence','sample_count','tail','pcm_base64']))fail('INVALID_FRAME_FIELDS',400);
      if(s.mode!=='RECORDING')fail('NOT_RECORDING');
      let pcm;
      try{
        if(!Number.isSafeInteger(input.sequence)||input.sequence!==s.seq)fail('FRAME_SEQUENCE');
        if(typeof input.tail!=='boolean'||s.tail||!Number.isSafeInteger(input.sample_count)||input.sample_count<1||input.sample_count>320||input.tail!==(input.sample_count<320))fail('FRAME_LENGTH_OR_TAIL');
        if(typeof input.pcm_base64!=='string'||input.pcm_base64.length>856)fail('FRAME_FORMAT');
        pcm=Buffer.from(input.pcm_base64,'base64');if(pcm.toString('base64')!==input.pcm_base64||pcm.length!==input.sample_count*2)fail('FRAME_FORMAT');
        if(clock()-s.started>LIMITS.maxRecordingMs||s.samples+input.sample_count>LIMITS.maxSamples)fail('CAPTURE_LIMIT');
        pcm.copy(s.pcm,s.samples*2);s.samples+=input.sample_count;s.seq++;s.tail=input.tail;s.buffered=s.samples*2;s.maxBuffered=Math.max(s.maxBuffered,s.buffered);
        reply(res,200,{sequence:input.sequence,accepted_samples:input.sample_count,total_samples:s.samples});
      }catch(e){wipe(s);s.mode='ABORTED';s.revision++;throw e;}finally{pcm?.fill(0);}
    }else if(u.pathname==='/seal'){
      if(!exact(input,['scope','recording_id','sample_count','frame_count'])||s.mode!=='RECORDING'||input.sample_count!==s.samples||input.frame_count!==s.seq||s.samples<1600||clock()-s.started>60000)fail('CAPTURE_FINAL_MISMATCH_OR_LIMIT');
      s.pcm_sha256=hash(s.pcm.subarray(0,s.samples*2));wipe(s);s.mode='SEALED';s.revision++;
      reply(res,200,{sample_count:s.samples,frame_count:s.seq,pcm_sha256:s.pcm_sha256,provider_started:false});
    }else if(u.pathname==='/transcribe'){
      if(!exact(input,['scope','recording_id','confirmed','sample_count','frame_count'])||input.confirmed!==true)fail('EXPLICIT_TRANSCRIBE_REQUIRED');
      if(s.mode!=='RECORDING')fail('NO_IMPLICIT_RETRY');
      if(input.sample_count!==s.samples||input.frame_count!==s.seq||s.samples<1600||clock()-s.started>60000){wipe(s);s.mode='ABORTED';fail('CAPTURE_FINAL_MISMATCH_OR_LIMIT');}
      s.mode='SUBMITTING';reply(res,200,await submit(c,s));
    }else if(u.pathname==='/cancel'||u.pathname==='/disconnect'){
      if(!exact(input,['scope','recording_id']))fail('INVALID_CONTROL');
      wipe(s);s.revision++;s.mode=u.pathname==='/cancel'?'CANCELLED':'READ_ONLY';s.cancelled=u.pathname==='/cancel';
      if(s.cancelled)await cancelTask(c,s);else c.connected=false;
      reply(res,200,{local_revoked:true,task_id:s.task_id??null,backend_terminal_not_implied:true});
    }else if(u.pathname==='/query'){
      if(!exact(input,['scope','recording_id']))fail('INVALID_CONTROL');if(!s.task_id)fail('NO_TASK');
      const revision=s.revision,r=await backend(s,'get');if(!current(c,s)||revision!==s.revision)fail('STALE_CONTEXT');s.snapshot=structuredClone(r.task);reply(res,200,r);
    }else fail('ROUTE_NOT_ALLOWED',404);
    }finally{release(c);}
  });
  const expiryTimer=setInterval(sweep,1000);expiryTimer.unref();
  return {...endpoint,events,sweep,
    addSyntheticConnection(owner,actor_key){if(!exact(owner,ownerKeys)||!ownerKeys.every(k=>voiceId(owner[k]))||connections.size>=LIMITS.maxConnections)fail('CONNECTION_CAPACITY_OR_OWNER');const id='test_connection_'+randomUUID();connections.set(id,{id,owner:Object.freeze(structuredClone(owner)),actor_key,generation:-1,connected:true,session:null,retired:false,refs:0});created++;peak=Math.max(peak,connections.size);return id;},
    retireConnection:retire,
    leaseConnection(id){const c=acquire(id);let held=true;return ()=>{if(held){held=false;release(c);}};},
    poolStats(){return {size:connections.size,created,reclaimed,peak,active:[...connections.values()].filter(c=>!c.retired).length,retiring:[...connections.values()].filter(c=>c.retired).length,refs:[...connections.values()].reduce((n,c)=>n+c.refs,0),capture_bytes:[...connections.values()].reduce((n,c)=>n+(c.session?.pcm?.length??0),0),connections:[...connections.values()].map(c=>({id:c.id,retired:c.retired,refs:c.refs,owner:{...c.owner}}))};},
    inspect(id){const s=connections.get(id)?.session;return s?{scope:structuredClone(s.scope),pcm_sha256:s.pcm_sha256??null,mode:s.mode,samples:s.samples,sequence:s.seq,buffered:s.buffered,allocated_capture_bytes:s.pcm?.length??0,maxBuffered:s.maxBuffered,task_id:s.task_id??null,start_dispatched:s.start_dispatched??false,unknown_outcome:s.unknown_outcome??false}:null;},
    async close(){clearInterval(expiryTimer);for(const c of connections.values()){retire(c.id);}await endpoint.close();},
    scope:'Synthetic injected identities; no TLS, real device authentication, production server or real provider.'};
}
