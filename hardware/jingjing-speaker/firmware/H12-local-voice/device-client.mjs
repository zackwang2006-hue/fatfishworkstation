/** Host stand-in for an AFE mono producer. Does not execute ESP-SR or access a device. */
import {randomUUID} from 'node:crypto';
import {validateVoiceTask} from '../../../../foundation/contracts/voice.mjs';
import {LIMITS} from './gateway.mjs';
import {request,fail,localOrigin} from './transport.mjs';

export class MonoFramer {
  constructor(send){this.send=send;this.pending=Buffer.alloc(640);this.used=0;this.samples=0;this.sequence=0;this.maxPending=0;this.busy=false;this.closed=false;this.revision=0;}
  abort(){this.revision++;this.closed=true;this.pending.fill(0);this.used=0;}
  async emit(tail,revision){
    const pcm=Buffer.from(this.pending.subarray(0,this.used));const frame={sequence:this.sequence,sample_count:pcm.length/2,tail,pcm_base64:pcm.toString('base64')};
    try{await this.send(frame);if(this.closed||this.revision!==revision)fail('STALE_PRODUCER');this.sequence++;this.pending.fill(0);this.used=0;}
    finally{pcm.fill(0);}
  }
  async push(block){
    if(this.closed)fail('PRODUCER_CLOSED');if(this.busy)fail('AFE_BACKPRESSURE');
    if(!Buffer.isBuffer(block)||block.length===0||block.length%2||block.length>LIMITS.maxAFEBlockSamples*2){this.abort();fail('AFE_BLOCK_FORMAT_OR_LIMIT');}
    if(this.samples+block.length/2>LIMITS.maxSamples){this.abort();fail('CAPTURE_LIMIT');}
    this.busy=true;const copy=Buffer.from(block),revision=this.revision;
    try{for(let at=0;at<copy.length;){if(this.closed||this.revision!==revision)fail('STALE_PRODUCER');const n=Math.min(640-this.used,copy.length-at);copy.copy(this.pending,this.used,at,at+n);at+=n;this.used+=n;this.samples+=n/2;this.maxPending=Math.max(this.maxPending,this.used);if(this.used===640)await this.emit(false,revision);}}
    catch(e){this.abort();throw e;}finally{copy.fill(0);this.busy=false;}
  }
  async finish(){
    if(this.closed)fail('PRODUCER_CLOSED');if(this.busy)fail('AFE_BACKPRESSURE');this.busy=true;const revision=this.revision;
    try{if(this.used)await this.emit(true,revision);this.closed=true;return {sample_count:this.samples,frame_count:this.sequence};}
    catch(e){this.abort();throw e;}finally{this.busy=false;}
  }
}
export class DeviceClient {
  constructor(origin,connection){this.origin=localOrigin(origin);this.connection=connection;this.generation=-1;this.revision=0;this.scope=null;this.recording_id=null;this.mode='IDLE';this.framer=null;this.snapshot=null;}
  async rpc(path,body){return request(this.origin,'POST',path,{data:body,headers:{'X-H12-Connection':this.connection}});}
  context(){if(!this.scope)fail('NO_SESSION');return {scope:structuredClone(this.scope),recording_id:this.recording_id};}
  check(revision){if(this.revision!==revision)fail('STALE_CLIENT_RESPONSE');}
  async begin(){
    this.framer?.abort();this.revision++;const revision=this.revision;this.mode='STARTING';this.snapshot=null;
    const response=await this.rpc('/session',{session_id:'session_'+randomUUID(),generation:++this.generation,recording_id:'recording_'+randomUUID(),source:'synthetic_afe_mono',mic_run:true});
    if(this.revision!==revision){await this.rpc('/cancel',{scope:response.scope,recording_id:response.recording_id}).catch(()=>{});fail('STALE_CLIENT_RESPONSE');}
    this.scope=response.scope;this.recording_id=response.recording_id;this.mode='RECORDING';
    const scope=this.context();this.framer=new MonoFramer(async frame=>{this.check(revision);const ack=await this.rpc('/frame',{...scope,...frame});this.check(revision);if(ack.sequence!==frame.sequence||ack.accepted_samples!==frame.sample_count)fail('FRAME_ACK_MISMATCH');});
    return this.context();
  }
  async push(block){
    if(this.mode!=='RECORDING')fail('NOT_RECORDING');const revision=this.revision,framer=this.framer,context=this.context();
    try{await framer.push(block);}catch(e){
      // A late failure belongs to its capture, never a newer session opened while awaiting its ACK.
      if(this.revision===revision){this.mode='ABORTED';this.revision++;framer.abort();await this.rpc('/cancel',context).catch(()=>{});}
      throw e;
    }
  }
  async transcribe({confirmed=false}={}){
    if(confirmed!==true)fail('EXPLICIT_TRANSCRIBE_REQUIRED');if(this.mode!=='RECORDING')fail('NO_IMPLICIT_RETRY');
    const revision=this.revision,context=this.context();const ending=await this.framer.finish();this.check(revision);this.mode='SUBMITTING';
    try{const result=await this.rpc('/transcribe',{...context,...ending,confirmed:true});this.check(revision);this.mode='READ_ONLY';return result;}
    catch(e){if(this.revision===revision)this.mode='READ_ONLY';throw e;}
  }
  async cancel(){const context=this.scope?this.context():null;this.revision++;this.framer?.abort();this.mode='CANCELLED';if(context)return this.rpc('/cancel',context);return {local_revoked:true};}
  async disconnect(){const context=this.scope?this.context():null;this.revision++;this.framer?.abort();this.mode='DISCONNECTED';if(context)return this.rpc('/disconnect',context);}
  async reconnect(){
    this.revision++;this.framer?.abort();this.mode='READ_ONLY';const revision=this.revision;
    const r=await this.rpc('/reconnect',{session_id:'session_'+randomUUID(),generation:++this.generation,recording_id:'recording_'+randomUUID(),source:'synthetic_afe_mono',mic_run:true});this.check(revision);this.scope=r.scope;this.recording_id=r.recording_id;this.snapshot=null;return r;
  }
  async query(){const revision=this.revision;const r=await this.rpc('/query',this.context());this.check(revision);validateVoiceTask(r.task);this.snapshot=structuredClone(r.task);return r;}
  forgetIdentity(){this.revision++;this.framer?.abort();this.scope=null;this.recording_id=null;this.snapshot=null;this.mode='REVOKED';}
}
