const call=async(action,payload={})=>{const r=await window.whale.invoke(action,payload);if(!r.ok)throw Error(r.error);return r.data;};
let generation=0,active=false,starting=false,stream,context,node,source,sessionId,pending=false,lastRelease=null;
const box=document.createElement('section');box.className='wake-control';box.setAttribute('aria-label','本地语音唤醒');
const label=document.createElement('span');label.setAttribute('role','status');label.textContent='语音唤醒已关闭';
const toggle=document.createElement('button');toggle.textContent='开启语音唤醒';toggle.dataset.wakeAction='toggle';
box.append(label,toggle);document.querySelector('.sidebar-foot').prepend(box);
function draw(text){label.textContent=text;toggle.textContent=active||starting?'停止语音唤醒':'开启语音唤醒';}
async function release(){active=false;starting=false;++generation;const tracks=stream?.getTracks()??[];for(const t of tracks)t.stop();source?.disconnect();node?.disconnect();node?.port.close();const ctx=context;stream=context=node=source=null;sessionId=null;pending=false;if(ctx&&ctx.state!=='closed')await ctx.close();if(tracks.length||ctx)lastRelease={tracks:tracks.map(t=>t.readyState),context:ctx?.state??'closed'};}
async function stop(text='语音唤醒已关闭'){await release();await call('wakeStop').catch(()=>{});draw(text);}
async function start(){
  if(active||starting)return;starting=true;const token=++generation;draw('正在加载本地模型…');
  try{
    if(window.VoiceUI?.visible().mounted)throw Error('WAKE_VOICE_OPEN');
    const state=await call('wakeStart');if(token!==generation)return;sessionId=state.session_id;
    const capture=await navigator.mediaDevices.getUserMedia({audio:{channelCount:1,sampleRate:16000,echoCancellation:true,noiseSuppression:true},video:false});
    if(token!==generation){capture.getTracks().forEach(t=>t.stop());return;}stream=capture;context=new AudioContext({sampleRate:16000});if(context.sampleRate!==16000)throw Error('WAKE_RATE');
    await context.audioWorklet.addModule(new URL('./wake-worklet.js',import.meta.url));if(token!==generation)return;
    source=context.createMediaStreamSource(stream);node=new AudioWorkletNode(context,'jingjing-wake-capture',{numberOfInputs:1,numberOfOutputs:1,outputChannelCount:[1],channelCount:1,channelCountMode:'explicit'});
    node.port.onmessage=({data})=>{if(token!==generation||!active)return;if(pending){void stop('检测处理过慢，已停止监听');return;}pending=true;call('wakeAudio',{session_id:sessionId,samples:new Float32Array(data)}).catch(()=>stop('检测中断，已停止监听')).finally(()=>{if(token===generation)pending=false;});};
    node.onprocessorerror=()=>void stop('麦克风处理失败，已停止监听');for(const t of stream.getTracks())t.onended=()=>void stop('麦克风已断开，监听已停止');
    source.connect(node);node.connect(context.destination);await context.resume();if(token!==generation)return;starting=false;active=true;draw('监听中 · 说“你好鲸鲸” · 仅本机');
  }catch(e){if(token===generation)await stop(({WAKE_BUSY_OR_UNPAIRED:'请先配对，结束当前聊天或语音任务再开启',WAKE_COOLDOWN:'刚刚唤醒，请稍后再开启',WAKE_VOICE_OPEN:'请先关闭语音输入页',NotAllowedError:'麦克风权限未允许',NotFoundError:'未找到麦克风'})[e.name]??({WAKE_BUSY_OR_UNPAIRED:'请先配对，结束当前聊天或语音任务再开启',WAKE_COOLDOWN:'刚刚唤醒，请稍后再开启',WAKE_VOICE_OPEN:'请先关闭语音输入页'})[e.message]??'本地模型或麦克风不可用，未开启监听');}
}
toggle.onclick=()=>active||starting?stop():start();
window.whale.onWakeState(state=>{if(state.state==='off'&&(active||starting)){void release().then(()=>draw(state.reason||'语音唤醒已关闭'));}});
window.whale.onWakeHit(async()=>{try{await release();draw('已唤醒 · 本次监听结束');if(window.VoiceUI?.visible().mounted)return;const button=[...document.querySelectorAll('#navigation button')].find(b=>b.textContent.includes('新对话'));button?.click();const deadline=performance.now()+5000;while(!window.ChatUI?.visible().mounted){if(performance.now()>deadline)throw Error('CHAT_NOT_READY');await new Promise(r=>setTimeout(r,30));}await window.VoiceUI.open();}catch{draw('已唤醒，但页面未打开，请手动进入语音输入');}});
navigator.mediaDevices?.addEventListener('devicechange',()=>{if(active||starting)void stop('音频设备发生变化，请重新开启');});
window.addEventListener('pagehide',()=>void stop());
window.WakeUI={start,stop,visible:()=>({active,starting,text:label.textContent,session_id:sessionId,live_tracks:stream?.getAudioTracks().filter(t=>t.readyState==='live').length??0,context_state:context?.state??'closed',lastRelease})};
