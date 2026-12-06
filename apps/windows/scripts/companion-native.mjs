import assert from 'node:assert/strict';
import {writeFile} from 'node:fs/promises';
import {join} from 'node:path';
import {setTimeout as delay} from 'node:timers/promises';
import {app} from 'electron';
export async function runCompanionNative({window,controller,companion,config}){
  const checks={},js=s=>window.webContents.executeJavaScript(s);
  const wait=async(fn)=>{const until=Date.now()+20000;while(!await fn()){if(Date.now()>until)throw Error('COMPANION_TIMEOUT');await delay(60);}};
  assert.equal(companion.window,null);checks.defaultClosed=true;
  await js("window.whale.invoke('companionShow')");const w=companion.window,cjs=s=>w.webContents.executeJavaScript(s);
  const logs=[];w.webContents.on('console-message',(_e,d)=>logs.push(d.message));
  await wait(async()=>{const d=await cjs('window.companionDiagnostics?.()');if(d?.errors.length)throw Error(JSON.stringify(d.errors));return d?.ready;});
  w.show();w.focus();w.moveTop();await delay(500);const before=await cjs('window.companionDiagnostics()');await delay(2000);const after=await cjs('window.companionDiagnostics()');await writeFile(join(config.outputPath,'animation-probe.json'),JSON.stringify({before,after},null,2));assert(after.webgl);assert(after.frames>before.frames+10);assert.notDeepEqual(after.parameters,before.parameters);checks.actualWebGLAnimatedParameters=true;
  await writeFile(join(config.outputPath,'companion.png'),(await w.webContents.capturePage()).toPNG());
  assert.deepEqual(await cjs('({node:typeof require,business:typeof window.whale})'),{node:'undefined',business:'undefined'});
  assert.equal((await cjs("window.companion.invoke('agentAction',{})")).ok,false);assert.equal(await cjs("navigator.mediaDevices.getUserMedia({audio:true}).then(()=>true,()=>false)"),false);checks.isolatedNoBusinessWritesOrMic=true;
  const state=companion.state();companion.binding='changed-for-rejection';assert.equal((await cjs(`window.companion.invoke('open',${JSON.stringify(state)})`)).error,'STALE_TARGET');checks.staleBindingRejected=true;
  await cjs("window.companion.invoke('size','small')");assert.equal(w.getBounds().width,260);await cjs("window.companion.invoke('top',false)");assert.equal(w.isAlwaysOnTop(),false);await cjs("window.companion.invoke('through',true)");assert.equal(companion.through,true);await companion.recover();assert.equal(companion.through,false);checks.sizeTopThroughRecovery=true;
  const original=companion.getState;for(const kind of ['idle','generating','confirmation','listening','recording']){companion.getState=()=>({kind,conversation_id:null,proposal_id:null});companion.push();await wait(async()=>(await cjs('window.companionDiagnostics().state')).kind===kind);}companion.getState=original;companion.push();checks.fivePresentationStates=true;
  await cjs("window.companion.invoke('open',window.companionDiagnostics().state)");await wait(()=>js('window.ChatUI.visible().mounted'));assert.equal(controller.snapshot().chat.messages.length,0);checks.openChatDoesNotSend=true;
  const pid=w.webContents.getOSProcessId(),metricsBefore=app.getAppMetrics();await delay(1000);const metricsAfter=app.getAppMetrics();
  companion.close();assert(w.isDestroyed());assert.equal(companion.timer,null);await delay(1000);const closedMetrics=app.getAppMetrics();assert(!closedMetrics.some(m=>m.pid===pid));checks.closeReleasesRenderer=true;
  await companion.show();const reopened=companion.window;await wait(()=>reopened.webContents.executeJavaScript('window.companionDiagnostics?.().ready'));assert.equal(companion.through,false);assert.equal(reopened.isAlwaysOnTop(),false);checks.reopenSafePreferences=true;
  const originalFile=companion.file;companion.file=join(config.outputPath,'absent-directory','preferences.json');companion.save();await companion.saveQueue;assert.equal(companion.state().preference_error,true);assert.equal(window.isDestroyed(),false);companion.file=originalFile;companion.save();await companion.saveQueue;assert.equal(companion.state().preference_error,false);checks.preferenceFailureDoesNotCrashMain=true;
  companion.close();await companion.saveQueue;
  await writeFile(join(config.outputPath,'companion-native.json'),JSON.stringify({passed:true,checks,animation:{before,after},metricsBefore,metricsAfter,closedMetrics,logs},null,2));
}
