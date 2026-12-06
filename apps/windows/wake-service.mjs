import {Worker} from 'node:worker_threads';
import {randomUUID} from 'node:crypto';
import {join} from 'node:path';
export class WakeService{
  constructor({root,context,eligible,onChange=()=>{},onHit=()=>{},workerFactory=(...a)=>new Worker(...a),clock=Date.now}){Object.assign(this,{root,context,eligible,onChange,onHit,workerFactory,clock});this.state='off';this.reason='';this.generation=0;this.cooldown=0;}
  snapshot(){return {state:this.state,reason:this.reason,phrase:'你好鲸鲸',session_id:this.id??null,load_ms:this.loadMs??null,network_audio:false};}
  valid(){return this.binding===JSON.stringify(this.context())&&this.eligible();}
  async start(){
    if(this.worker||this.state==='loading'||this.state==='listening')throw Error('WAKE_BUSY');
    if(this.clock()<this.cooldown)throw Error('WAKE_COOLDOWN');
    if(!this.eligible())throw Error('WAKE_BUSY_OR_UNPAIRED');
    const generation=++this.generation;this.id=randomUUID();this.binding=JSON.stringify(this.context());this.state='loading';this.reason='';this.onChange();
    try{
      const worker=this.workerFactory(new URL('./wake-worker.mjs',import.meta.url),{workerData:{directory:join(this.root,'assets/wake')}});this.worker=worker;
      await new Promise((resolve,reject)=>{
        const timeout=setTimeout(()=>reject(Error('WAKE_LOAD_TIMEOUT')),15000);this.loadTimer=timeout;this.rejectStart=reject;
        worker.on('error',()=>{reject(Error('WAKE_ENGINE_FAILED'));void this.stop('模型运行失败');});
        worker.on('exit',()=>{if(this.worker===worker)void this.stop('检测线程已退出');});
        worker.on('message',message=>{
          if(generation!==this.generation)return;
          if(message.type==='ready'){clearTimeout(timeout);this.rejectStart=null;this.loadMs=message.load_ms;resolve();}
          else if(message.type==='result'&&this.pending?.id===message.id){clearTimeout(this.pending.timer);const done=this.pending.resolve;this.pending=null;
            if(!this.valid()){done({hit:false});void this.stop('身份或任务状态已变化');return;}
            done({hit:Boolean(message.hit)});if(message.hit){this.cooldown=this.clock()+3000;void this.stop('已唤醒；关闭语音页后可重新开启').then(()=>{if(generation+1===this.generation)this.onHit();});}
          }else if(message.type==='error')void this.stop('音频检测失败');
        });
      });
      if(generation!==this.generation||!this.valid())throw Error('WAKE_CANCELLED');
      this.state='listening';this.lastAudio=this.clock();this.onChange();this.watchdog=setInterval(()=>{if(!this.valid())void this.stop('身份或任务状态已变化');else if(this.clock()-this.lastAudio>5000)void this.stop('麦克风输入中断，已停止监听');},500);
      return this.snapshot();
    }catch(error){if(generation===this.generation)await this.stop(error.message);throw error;}
  }
  async accept({session_id,samples}){
    if(this.state!=='listening'||session_id!==this.id||!this.valid())throw Error('WAKE_SESSION_INVALID');
    if(this.pending){await this.stop('检测处理过慢，已停止监听');throw Error('WAKE_BACKPRESSURE');}
    if(!(samples instanceof Float32Array)||samples.length<1||samples.length>3200||samples.some(x=>!Number.isFinite(x)||Math.abs(x)>1))throw Error('WAKE_AUDIO_INVALID');
    this.lastAudio=this.clock();return new Promise((resolve,reject)=>{const id=randomUUID();const timer=setTimeout(()=>{void this.stop('音频检测超时');},2000);this.pending={id,resolve,reject,timer};const copy=samples.slice();this.worker.postMessage({id,buffer:copy.buffer},[copy.buffer]);});
  }
  async stop(reason='已关闭'){
    ++this.generation;clearInterval(this.watchdog);clearTimeout(this.loadTimer);this.rejectStart?.(Error('WAKE_CANCELLED'));this.rejectStart=null;
    if(this.pending){clearTimeout(this.pending.timer);this.pending.resolve({hit:false,stopped:true});this.pending=null;}
    const worker=this.worker;this.worker=null;this.id=null;this.state='off';this.reason=reason;this.onChange();if(worker)await worker.terminate();return this.snapshot();
  }
}
