/* Fixed, local model only. No credentials, microphone or business-write bridge. */
(() => {
  const $=id=>document.getElementById(id);let app,model,state,lastKind,disposed=false,frames=0;const errors=[];window.addEventListener("error",e=>errors.push(e.message+" "+e.error?.stack));window.addEventListener("unhandledrejection",e=>errors.push(String(e.reason)));
  const captions={idle:'狗修金，今天有什么安排？',generating:'正在处理，点这里查看进展。',confirmation:'有草案等你核对，狗修金。',listening:'正在等你说「你好鲸鲸」。',recording:'正在录音，点这里回到输入。'};
  async function invoke(action,payload){const result=await window.companion.invoke(action,payload);if(!result.ok){$('error').hidden=false;$('error').textContent=result.error==='STALE_TARGET'?'状态已变化，请稍后再点。':'操作暂未完成，请从托盘找回鲸鲸。';}return result;}
  function apply(s){state=s;const warning='位置偏好暂未保存，本次仍可使用。';if(s.preference_error){$('error').textContent=warning;$('error').hidden=false;}else if($('error').textContent===warning){$('error').hidden=true;}$('size').value=s.size??'medium';$('state').textContent=captions[s.kind]??captions.idle;$('top').setAttribute('aria-pressed',String(s.top));if(model&&lastKind!==s.kind){lastKind=s.kind;model.internalModel.motionManager.expressionManager?.resetExpression();if(s.kind==='confirmation')void model.expression('blush');if(s.kind==='generating')void model.expression('star_eyes');}}
  $('hide').onclick=()=>invoke('hide');$('top').onclick=()=>invoke('top',!state?.top);$('through').onclick=()=>invoke('through',true);$('size').onchange=()=>invoke('size',$('size').value);$('state').onclick=()=>state&&invoke('open',state);
  window.companion.onState(apply);void invoke('state').then(r=>{if(r.ok)apply(r.data);});
  function fit(){if(!app||!model)return;const box=$('stage').getBoundingClientRect();app.renderer.resize(Math.max(1,box.width),Math.max(1,box.height));model.scale.set(1);const scale=Math.min(box.width/model.width,box.height/model.height)*.96;model.scale.set(scale);model.position.set(box.width/2,box.height/2);}
  const observer=new ResizeObserver(fit);observer.observe($('stage'));
  const ready=(async()=>{try{
    app=new PIXI.Application({view:$('avatar'),backgroundAlpha:0,antialias:true,resolution:Math.min(devicePixelRatio,2),autoDensity:true});app.ticker.maxFPS=30;
    model=await PIXI.live2d.Live2DModel.from('../assets/avatar/c_0120.model3.json',{autoInteract:false,idleMotionGroup:'Idling',motionPreload:PIXI.live2d.MotionPreloadStrategy.ALL});
    if(disposed){model.destroy({children:true,texture:true,baseTexture:true});return;}
    model.anchor.set(.5);app.stage.addChild(model);fit();app.ticker.add(()=>frames++);$('error').hidden=true;if(state)apply(state);
  }catch(e){errors.push(String(e));$('error').textContent='Live2D 未能载入。可从托盘关闭或重新打开；聊天功能仍可使用。';$('error').hidden=false;}})();
  window.companionDiagnostics=()=>({ready:Boolean(model&&!disposed),frames,parameters:model?Array.from(model.internalModel.coreModel._parameterValues):[],errors:[...errors],webgl:app?.renderer?.type===PIXI.RENDERER_TYPE.WEBGL,state,canvas:{width:$('avatar').width,height:$('avatar').height}});
  window.addEventListener('pagehide',()=>{disposed=true;observer.disconnect();app?.destroy(true,{children:true,texture:true,baseTexture:true});});
})();

