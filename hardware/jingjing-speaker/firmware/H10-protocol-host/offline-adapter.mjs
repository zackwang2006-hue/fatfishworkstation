/** Offline executable proposal. No fetch, sockets, accounts, device IO or backend writes. */
import {createHash} from 'node:crypto';
import {validateVoiceWav} from '../../../../foundation/voice-runtime.mjs';
import {VOICE_LIMITS, VOICE_TERMINAL, voiceId, validateVoiceMutation,
  validateVoiceReceipt, validateVoiceTask} from '../../../../foundation/contracts/voice.mjs';

const fail = code => {throw Object.assign(new Error(code), {code});};
const clone = x => structuredClone(x);
const exact = (x, keys) => x && typeof x === 'object' && !Array.isArray(x)
  && Object.keys(x).length === keys.length && keys.every(k => Object.hasOwn(x,k));
const canonical = x => x === null || typeof x !== 'object' ? JSON.stringify(x)
  : Array.isArray(x) ? `[${x.map(canonical).join(',')}]`
  : `{${Object.keys(x).sort().map(k=>JSON.stringify(k)+':'+canonical(x[k])).join(',')}}`;
const ownerKeys = ['server_id','device_id','epoch','credential_revision'];
const ownerValid = x => exact(x,ownerKeys) && ownerKeys.every(k=>voiceId(x[k]));

export const PROPOSAL = Object.freeze({version:1, sample_rate:16000, channels:1,
  bits_per_sample:16, network_frame_ms:20, frame_bytes:640, max_frames:3000,
  note:'20ms is this host transport proposal, not a required ADC DMA or AFE chunk.'});

export class OfflineVoiceAdapter {
  #owner; #session; #generation=0; #connected=true; #clock; #lastTime=-1;
  #record=null; #task=null; #micRun=false;
  constructor({owner,session_id,mic_run=false,clock=()=>Date.now()}) {
    if (!ownerValid(owner) || !voiceId(session_id) || typeof clock!=='function'||typeof mic_run!=='boolean') fail('INVALID_CONTEXT');
    this.#owner=clone(owner);this.#session=session_id;this.#clock=clock;this.#micRun=mic_run;
  }
  #now(){const n=this.#clock();if(!Number.isSafeInteger(n)||n<0||n<this.#lastTime)fail('INVALID_MONOTONIC_TIME');this.#lastTime=n;return n;}
  scope(){return Object.freeze({...this.#owner,session_id:this.#session,generation:this.#generation});}
  #guard(scope){if(canonical(scope)!==canonical(this.scope()))fail('STALE_CONTEXT');}
  #online(){if(!this.#connected)fail('OFFLINE');}
  #wipeCapture(){if(this.#record)for(const b of this.#record.chunks)b.fill(0);this.#record=null;}
  #wipeAudio(){if(this.#task?.audio){this.#task.audio.fill(0);this.#task.audio=null;}}
  #stop(reason){this.#wipeCapture();this.#wipeAudio();if(this.#task){this.#task.local_stop=reason;this.#task.read_only=true;}}
  localState(){return {connected:this.#connected,recording:!!this.#record,
    buffered_pcm_bytes:this.#record?.chunks.reduce((s,b)=>s+b.length,0)??0,
    buffered_wav_bytes:this.#task?.audio?.length??0,task_id:this.#task?.id??null,
    local_stop:this.#task?.local_stop??null,backend_status:this.#task?.snapshot?.status??null,
    microphone_run:this.#micRun,playback_enabled:false,tts_implemented:false};}
  beginCapture({recording_id}) {
    this.#online();if(!this.#micRun)fail('HARD_MUTED_OR_UNOBSERVED');if(!voiceId(recording_id))fail('INVALID_RECORDING_ID');
    if(this.#record || this.#task && !VOICE_TERMINAL.includes(this.#task.snapshot?.status))fail('LOCAL_BUSY');
    this.#wipeAudio();this.#task=null;
    this.#record={id:recording_id,scope:this.scope(),chunks:[],next:0,started:this.#now()};
    return clone(this.#record.scope);
  }
  pushPCM({scope,recording_id,sequence,pcm}) {
    // A late packet cannot cancel a newer recording. Only malformed input bound
    // to the current capture is allowed to invalidate that capture.
    this.#online();this.#guard(scope);
    const r=this.#record;if(!r||recording_id!==r.id)fail('NO_MATCHING_CAPTURE');
    try {
      if(!Number.isSafeInteger(sequence)||sequence!==r.next)fail('FRAME_SEQUENCE_REJECTED');
      if(!Buffer.isBuffer(pcm)||pcm.length!==PROPOSAL.frame_bytes)fail('FRAME_FORMAT_REJECTED');
      if(r.next>=PROPOSAL.max_frames||this.#now()-r.started>VOICE_LIMITS.max_duration_ms)fail('CAPTURE_LIMIT');
      r.chunks.push(Buffer.from(pcm));r.next++;
    } catch(e) {this.#wipeCapture();throw e;}
  }
  prepareTranscription({confirmed,provider_id,language=null,task_id,request_ids}) {
    this.#online();if(confirmed!==true)fail('EXPLICIT_TRANSCRIBE_REQUIRED');
    const r=this.#record;if(!r)fail('NO_CAPTURE');
    if(this.#now()-r.started>VOICE_LIMITS.max_duration_ms){this.#wipeCapture();fail('CAPTURE_LIMIT');}
    if(!exact(request_ids,['create','upload','start','cancel'])||!Object.values(request_ids).every(voiceId)
      ||new Set(Object.values(request_ids)).size!==4)fail('INVALID_REQUEST_IDS');
    const bytes=Buffer.alloc(44+r.next*PROPOSAL.frame_bytes);
    bytes.write('RIFF',0);bytes.writeUInt32LE(bytes.length-8,4);bytes.write('WAVEfmt ',8);
    bytes.writeUInt32LE(16,16);bytes.writeUInt16LE(1,20);bytes.writeUInt16LE(1,22);
    bytes.writeUInt32LE(16000,24);bytes.writeUInt32LE(32000,28);bytes.writeUInt16LE(2,32);
    bytes.writeUInt16LE(16,34);bytes.write('data',36);bytes.writeUInt32LE(bytes.length-44,40);
    r.chunks.forEach((b,i)=>b.copy(bytes,44+i*PROPOSAL.frame_bytes));this.#wipeCapture();
    try {
      const wav=validateVoiceWav(bytes);
      const create={epoch:this.#owner.epoch,request_id:request_ids.create,task_id,provider_id,
        audio_sha256:wav.sha256,audio_bytes:wav.bytes,language};
      validateVoiceMutation('create',create);
      this.#task={id:task_id,create,ids:clone(request_ids),audio:bytes,wav,
        dispatched:new Set(),receipts:new Set(),snapshot:null,read_only:false,local_stop:null,start_time:null,prepared_time:this.#now()};
      return {task_id,audio_sha256:wav.sha256,audio_bytes:wav.bytes,sample_count:wav.sample_count};
    } catch(e) {bytes.fill(0);throw e;}
  }
  #request(operation,method,path,body,contentType='application/json') {
    return {scope:this.scope(),operation,method,path,headers:{'X-Jingjing-Protocol':'4','Content-Type':contentType},body,
      authentication:'External transport must inject verified owner Bearer over authenticated TLS; none is stored here.'};
  }
  #mutation(operation) {
    this.#online();const t=this.#task;if(!t)fail('NO_TASK');
    if(operation!=='cancel' && (t.read_only||t.local_stop))fail('NO_IMPLICIT_RETRY');
    if(t.dispatched.has(operation))fail('NO_IMPLICIT_RETRY');
    const b={epoch:this.#owner.epoch,request_id:t.ids[operation]};validateVoiceMutation(operation==='create'?'create':operation,operation==='create'?t.create:b);
    if(operation==='upload' && (!t.receipts.has('create')||t.snapshot?.status!=='awaiting_upload'||!t.audio))fail('UPLOAD_NOT_READY');
    if(operation==='start' && (!t.receipts.has('upload')||t.snapshot?.status!=='ready'))fail('START_NOT_READY');
    if(operation==='cancel' && !t.local_stop)fail('LOCAL_CANCEL_REQUIRED');
    t.dispatched.add(operation);
    if(operation==='start')t.start_time=this.#now();
    if(operation==='create')return this.#request(operation,'POST','/v1/voice/tasks',clone(t.create));
    if(operation==='upload')return this.#request(operation,'PUT',`/v1/voice/tasks/${t.id}/audio?epoch=${b.epoch}&request_id=${b.request_id}`,Buffer.from(t.audio),'audio/wav');
    return this.#request(operation,'POST',`/v1/voice/tasks/${t.id}/${operation}`,b);
  }
  createRequest(){return this.#mutation('create');}
  uploadRequest(){return this.#mutation('upload');}
  startRequest(){return this.#mutation('start');}
  cancelRequest(){return this.#mutation('cancel');}
  readRequest(){this.#online();if(!this.#task)fail('NO_TASK');return this.#request('get','GET',`/v1/voice/tasks/${this.#task.id}?epoch=${this.#owner.epoch}`,null);}
  acceptReceipt(scope,receipt) {
    this.#guard(scope);validateVoiceReceipt(receipt);const t=this.#task;
    if(!t||receipt.epoch!==this.#owner.epoch||receipt.device_id!==this.#owner.device_id||receipt.task_id!==t.id
      ||receipt.request_id!==t.ids[receipt.operation]||!t.dispatched.has(receipt.operation))fail('RECEIPT_BINDING_REJECTED');
    t.receipts.add(receipt.operation);if(receipt.operation==='upload')this.#wipeAudio();
    // An immutable receipt is NOT a task snapshot and never sets a terminal status.
    return {acknowledged:receipt.operation,task_state_changed:false};
  }
  acceptSnapshot(scope,envelope) {
    this.#guard(scope);
    if(!exact(envelope,['epoch','device_id','task'])||envelope.epoch!==this.#owner.epoch||envelope.device_id!==this.#owner.device_id)fail('SNAPSHOT_OWNER_REJECTED');
    const q=validateVoiceTask(envelope.task),t=this.#task;
    if(!t||q.id!==t.id||q.epoch!==this.#owner.epoch||q.device_id!==this.#owner.device_id||q.provider_id!==t.create.provider_id
      ||q.language!==t.create.language||q.audio.sha256!==t.wav.sha256||q.audio.bytes!==t.wav.bytes)fail('SNAPSHOT_BINDING_REJECTED');
    const old=t.snapshot;
    if(old&&q.version<old.version)return {ignored:true,reason:'older_version'};
    if(old&&q.version===old.version){if(canonical(q)!==canonical(old))fail('EQUAL_VERSION_CONFLICT');return {replayed:true};}
    if(old&&VOICE_TERMINAL.includes(old.status))fail('TERMINAL_STATE_REGRESSION');
    const rank={awaiting_upload:0,ready:1,queued:2,running:3};
    if(old&&!VOICE_TERMINAL.includes(q.status)&&rank[q.status]<rank[old.status])fail('STATE_REGRESSION');
    t.snapshot=clone(q);if(VOICE_TERMINAL.includes(q.status))this.#wipeAudio();
    return {applied:true,status:q.status,automatic_chat_or_business_write:false};
  }
  latestTask(){return this.#task?.snapshot?clone(this.#task.snapshot):null;}
  cancel(){this.#stop('user_cancelled');}
  hardMute(){this.#micRun=false;this.#stop('hard_muted');}
  updateMicRun(enabled){
    if(typeof enabled!=='boolean')fail('INVALID_MIC_STATE');
    if(!enabled)this.hardMute();
    else if(!this.#micRun){this.#wipeCapture();this.#micRun=true;}
  }
  tick(){
    const now=this.#now();
    if(this.#record&&now-this.#record.started>VOICE_LIMITS.max_duration_ms)this.#wipeCapture();
    if(this.#task?.start_time!==null&&this.#task?.start_time!==undefined&&!this.#task.local_stop
      &&!VOICE_TERMINAL.includes(this.#task.snapshot?.status)&&now-this.#task.start_time>=VOICE_LIMITS.max_task_ms)this.#stop('local_timeout');
    else if(this.#task?.audio&&now-this.#task.prepared_time>=VOICE_LIMITS.audio_retention_ms)this.#stop('local_audio_expired');
  }
  disconnect(){this.#stop('disconnected');this.#connected=false;this.#generation++;}
  reconnect({owner,session_id}) {
    if(!ownerValid(owner)||!voiceId(session_id))fail('INVALID_CONTEXT');
    this.#stop('reconnected_read_only');
    if(canonical(owner)!==canonical(this.#owner))this.#task=null;
    this.#owner=clone(owner);this.#session=session_id;this.#generation++;this.#connected=true;this.#micRun=false;
  }
  reset(){this.#stop('reset');this.#task=null;this.#generation++;this.#micRun=false;}
  playbackRequest(){fail('TTS_NOT_IMPLEMENTED');}
}

// Copies handed to a transport have their own lifecycle; no forensic wipe claim.
export function disposeRequest(plan){if(Buffer.isBuffer(plan?.body))plan.body.fill(0);}
export const sourceHash=bytes=>createHash('sha256').update(bytes).digest('hex');
