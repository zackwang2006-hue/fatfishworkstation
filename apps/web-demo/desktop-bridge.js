(() => {
 const listeners=new Set();let active=false,lastError='',serial=Promise.resolve();
 const changed=()=>{for(const fn of listeners)fn();};
 const notice=text=>{const n=document.getElementById('notice');if(n){n.hidden=false;n.textContent=text;}};
 async function rpc(action,payload){try{const r=await fetch('/desktop-api',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({action,payload})});const value=await r.json();if(r.status===401){notice('会话已到期，请重新进入。');return {ok:false,error:'SESSION_EXPIRED'};}return value;}catch{return {ok:false,error:'NETWORK_OR_STORAGE_ERROR'};}}
 function upload(kind){return new Promise(resolve=>{const input=document.createElement('input');input.type='file';input.accept=kind==='bill'?'.csv,.tsv,.xls,.xlsx,.pdf':kind==='image'?'image/png,image/jpeg,image/gif,image/webp':'.png,.jpg,.jpeg,.gif,.webp,.pdf';input.oncancel=()=>resolve({ok:true,data:null});input.onchange=async()=>{const file=input.files[0];if(!file)return resolve({ok:true,data:null});if(file.size>20*1024*1024)return resolve({ok:false,error:'ATTACHMENT_TOO_LARGE'});const reader=new FileReader();reader.onerror=()=>resolve({ok:false,error:'INVALID_UPLOAD'});reader.onload=async()=>resolve(await rpc('upload',{kind,name:file.name,bytes:reader.result.split(',')[1]}));reader.readAsDataURL(file);};input.click();});}
 function panel(kind){let dialog=document.getElementById('web-'+kind);if(dialog){dialog.showModal();return;}
  dialog=document.createElement('dialog');dialog.id='web-'+kind;dialog.className='web-panel';const close=document.createElement('button');close.textContent='关闭';close.onclick=()=>{dialog.close();if(kind==='companion')dialog.remove();};dialog.append(close);
  if(kind==='companion'){const frame=document.createElement('iframe');frame.src='/desktop/ui/companion.html';frame.title='鲸鲸数字人';dialog.append(frame);}
  else{const title=document.createElement('h2');title.textContent='虚拟音箱 · 协同入口';const desc=document.createElement('p');desc.textContent='输入指令，交给鲸鲸处理。';const lamp=document.createElement('p');lamp.id='hardware-state';lamp.textContent='待机';const input=document.createElement('textarea');input.placeholder='输入音箱指令';input.setAttribute('aria-label','音箱文字指令');const send=document.createElement('button');send.textContent='送入鲸鲸对话';send.onclick=async()=>{dialog.close();const nav=[...document.querySelectorAll('#navigation button')].find(b=>b.textContent.includes('新对话'));nav?.click();for(let n=0;n<50&&!document.querySelector('[aria-label="聊天消息"]');n++)await new Promise(r=>setTimeout(r,100));const composer=document.querySelector('[aria-label="聊天消息"]');if(composer){composer.value=input.value;composer.dispatchEvent(new Event('input',{bubbles:true}));lamp.textContent='已交给工作台，核对后点击发送';dialog.close();}else{lamp.textContent='请打开对话后重试';dialog.showModal();}};dialog.append(title,desc,lamp,input,send);}
  document.body.append(dialog);dialog.showModal();
 }
 async function invoke(action,payload){
  if(action==='getBackground')return {ok:true,data:null};
  if(action==='companionVoice'||action==='wakeStop'||action==='releaseMicrophone')return {ok:true};
  if(action==='wakeStatus')return {ok:true,data:{state:'off'}};
  if(action==='companionShow'){panel('companion');return {ok:true};}
  if(action==='externalLink'){notice('链接：'+String(payload?.url??''));return {ok:true};}
  const uploadKinds={stageImage:'image',stageChatFile:'chat',stageBillFile:'bill',attachmentsUpload:'attachment'};
  if(uploadKinds[action])return upload(uploadKinds[action]);
  const result=await rpc(action,payload);if(!result.ok&&result.error==='WEB_FEATURE_UNAVAILABLE')notice('请在客户端使用此功能。');return result;
 }
 window.whale=Object.freeze({invoke:(action,payload)=>{const result=serial.then(()=>invoke(action,payload));serial=result.catch(()=>{});return result;},onChanged:fn=>{listeners.add(fn);return()=>listeners.delete(fn);},onFlush:()=>{},onCompanionOpen:()=>{},onWakeState:()=>{},onWakeHit:()=>{},onVoiceStop:()=>{}});
 window.addEventListener('message',e=>{if(e.origin!==location.origin)return;if(e.data==='close-companion'){document.getElementById('web-companion')?.close();document.getElementById('web-companion')?.remove();}if(e.data==='open-chat'){document.getElementById('web-companion')?.close();[...document.querySelectorAll('#navigation button')].find(b=>b.textContent.includes('新对话'))?.click();}});
 window.addEventListener('DOMContentLoaded',()=>{const b=document.createElement('button');b.id='hardware-open';b.textContent='虚拟音箱';b.onclick=()=>panel('hardware');document.querySelector('.header-actions').prepend(b);const box=document.createElement('a');box.href='/';box.textContent='体验入口';document.querySelector('.sidebar-foot').append(box);const video=document.createElement('a');video.href='/video';video.textContent='演示视频';video.style.marginLeft='12px';document.querySelector('.sidebar-foot').append(video);});
 setInterval(()=>{if(!document.hidden&&!document.querySelector('dialog[open]'))changed();},2500);
})();
window.renderWebSettings=(container,snapshot,act)=>{container.replaceChildren();for(const [title,description]of [['外观','选择你喜欢的主题。']]){const card=document.createElement('section');card.className='card';const h=document.createElement('h2');h.textContent=title;const p=document.createElement('p');p.textContent=description;card.append(h,p);if(title==='外观')for(const [theme,label]of [['ocean','深海蓝'],['mist','晨雾白']]){const b=document.createElement('button');b.textContent=label;b.className=snapshot.settings.theme===theme?'active':'';b.onclick=()=>act('settings',{theme});card.append(b);}container.append(card);}};
