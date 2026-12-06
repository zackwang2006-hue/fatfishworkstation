import assert from 'node:assert/strict';
import {writeFile} from 'node:fs/promises';
import {join} from 'node:path';
import {setTimeout as delay} from 'node:timers/promises';
export async function runWakeNative({window,controller,vault,config,microphoneGate}){
  const js=s=>window.webContents.executeJavaScript(s),checks={},timings=[];
  const wait=async(expression,ms=20000)=>{const end=performance.now()+ms;while(!await js(expression)){if(performance.now()>end)throw Error('WAKE_UI_TIMEOUT '+expression+' '+JSON.stringify(await js('window.WakeUI?.visible()')));await delay(30);}};
  await wait('Boolean(window.WakeUI)');assert.equal((await js('window.WakeUI.visible()')).active,false);checks.defaultOff=true;const bounds=window.getBounds();window.setSize(980,680);await delay(200);assert(await js("(()=>{const r=document.querySelector('[data-wake-action]').getBoundingClientRect();return r.top>=0&&r.bottom<=innerHeight;})()"));window.setBounds(bounds);checks.stopControlVisibleAtMinimumSize=true;
  if(config.phase==='wake-reopen'){assert.equal((await js('window.WakeUI.visible()')).live_tracks,0);checks.reopenDoesNotListen=true;await writeFile(join(config.outputPath,'wake-reopen.json'),JSON.stringify({passed:true,checks}));return;}
  await controller.settings({baseUrl:config.baseUrl});await vault.importFile(config.credentialsPath,config.baseUrl);await controller.sync();await controller.syncChat();await js('refresh()');
  const original=controller.fetcher;controller.fetcher=async()=>{throw Error('EXPLICIT_OFFLINE_TEST');};
  const normal=microphoneGate.allows.bind(microphoneGate);microphoneGate.allows=()=>false;await js('window.WakeUI.start()');assert.equal((await js('window.WakeUI.visible()')).active,false);assert.equal((await js('window.whale.invoke("wakeStatus")')).data.state,'off');checks.deniedPermissionStopsWorker=true;microphoneGate.allows=normal;
  await js('window.WakeUI.start()');await wait('window.WakeUI.visible().active');await js('window.WakeUI.stop()');assert.equal((await js('window.WakeUI.visible()')).live_tracks,0);checks.explicitStopReleasesMicrophone=true;
  for(let i=0;i<5;i++){
    if(i)await delay(3100);const start=performance.now();await js('window.WakeUI.start()');await wait('window.WakeUI.visible().active');
    if(i===0)await writeFile(join(config.outputPath,'wake-listening.png'),(await window.webContents.capturePage()).toPNG());
    if(i===1){window.hide();await delay(50);}
    await wait('window.VoiceUI.visible().mounted');await wait('!window.WakeUI.visible().active');const v=await js('window.WakeUI.visible()');assert.equal(v.live_tracks,0);assert.equal(v.context_state,'closed');assert(v.lastRelease.tracks.every(x=>x==='ended'));assert.equal(window.isVisible(),true);assert.equal((await js('window.VoiceUI.visible()')).recording,false);assert.equal(controller.snapshot().voice.tasks.length,0);assert.equal(controller.snapshot().chat.messages.length,0);timings.push(performance.now()-start);if(i===0)await writeFile(join(config.outputPath,'wake-opened.png'),(await window.webContents.capturePage()).toPNG());await js('window.VoiceUI.leave()');
  }
  checks.fiveActualModelAndGetUserMediaWakeEvents=true;checks.trayWakeShowsWindow=true;checks.offlineLocalInference=true;checks.noAutomaticRecordingUploadOrSend=true;
  await delay(3100);await js('window.WakeUI.start()');await wait('window.WakeUI.visible().active');await js("window.whale.invoke('settings',{baseUrl:'http://127.0.0.1:1'})");await wait('!window.WakeUI.visible().active');assert.equal((await js('window.WakeUI.visible()')).live_tracks,0);checks.identityChangeStopsCapture=true;
  controller.fetcher=original;
  await writeFile(join(config.outputPath,'wake-native.png'),(await window.webContents.capturePage()).toPNG());
  await writeFile(join(config.outputPath,'wake-native.json'),JSON.stringify({passed:true,checks,timings_ms:timings,source:'Windows SAPI Huihui synthesized phrase through Chromium fake microphone, actual worklet/IPC/native ONNX',real_microphone_tested:false,real_asr_tested:false},null,2));
}
