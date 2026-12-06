import {Background} from './background.mjs';
import { app, BrowserWindow, ipcMain, dialog, safeStorage, Menu, Tray, nativeImage, session, shell, Notification, systemPreferences } from 'electron';
import { join, dirname, resolve } from 'node:path';
import { fileURLToPath, pathToFileURL } from 'node:url';
import { mkdir, writeFile, readFile } from 'node:fs/promises';
import { DesktopController, errorCode } from './controller.mjs';
import { CredentialVault, waitForWindowsProfileKey } from './vault.mjs';
import { AttachmentLibrary } from './attachment-library.mjs';
import { LocalReminders } from './reminders.mjs';
import { AutoSync } from './auto-sync.mjs';
import { planReminders } from './shared.mjs';
import { WakeService } from './wake-service.mjs';
import { CompanionWindow } from './companion-window.mjs';
import { presentation } from './companion-state.mjs';
import { MicrophoneGate } from './voice-permission.mjs';

const root = dirname(fileURLToPath(import.meta.url));
const smokePath = process.env.JINGJING_SMOKE_CONFIG;
if(smokePath){const configuration=JSON.parse(await readFile(smokePath,'utf8'));if(configuration.fakeAudioPath){const fakePath=resolve(configuration.fakeAudioPath);if(!fakePath.startsWith(resolve(dirname(smokePath))+'\\')||!fakePath.endsWith('.wav'))throw Error('UNSAFE_FAKE_AUDIO_PATH');app.commandLine.appendSwitch('use-fake-device-for-media-stream');app.commandLine.appendSwitch('use-file-for-fake-audio-capture',fakePath);}}
app.setPath('userData', smokePath ? resolve(dirname(smokePath), 'electron-profile') : join(app.getPath('appData'), 'JingjingWorkbenchDev'));
app.setName('鲸鲸工作台开发版');
app.setAppUserModelId('local.jingjing.workstation.dev');
let window, tray, quitting = false, controller, attachments, reminders, autoSync, chatAutoSync, agentAutoSync, memoryAutoSync, shutdown = false, shutdownComplete = false;
let flushId = 0, chatConnectionSeen = null, microphoneGate, wake, companion, companionVoice=null;
const smokeErrors = [];
async function flushEditor() {
  if (!window || window.isDestroyed()) return;
  const id = ++flushId;
  await new Promise((resolve, reject) => {
    const timer = setTimeout(() => finish(Error('EDITOR_FLUSH_TIMEOUT')), 6000);
    const listener = (event, value) => { if (event.sender === window.webContents && event.senderFrame === window.webContents.mainFrame && value?.id === id) finish(value.ok ? null : Error('EDITOR_FLUSH_FAILED')); };
    const finish = error => { clearTimeout(timer); ipcMain.removeListener('whale:flush-result', listener); error ? reject(error) : resolve(); };
    ipcMain.on('whale:flush-result', listener); window.webContents.send('whale:flush-request', id);
  });
}
const nativeNotifications = new Map();
function cancelStaleNotifications() {
  if (!controller) return;
  const view = controller.snapshot({page:"新对话"});
  for (const [id, entry] of nativeNotifications) {
    const row = view.records.find(item => item.id === entry.alarm.entity_id && !['conflict', 'failed'].includes(item.localState) && !item.oldEpoch && !item.awaitingRefresh);
    const valid = view.settings.notificationsEnabled && row && planReminders([row], { from: entry.alarm.fire_at, to: entry.alarm.fire_at + 1, epoch: view.epoch }).some(item => item.id === id);
    if (!valid) { entry.notice.close(); entry.settle(false); nativeNotifications.delete(id); }
  }
}
if (!app.requestSingleInstanceLock()) app.quit();
else {
  app.on('second-instance', () => { window?.show(); window?.focus(); });
  app.on('before-quit', event => {
    if (shutdownComplete) return;
    event.preventDefault(); if (shutdown) return; shutdown = true; quitting = true;
    Promise.resolve(wake?.stop()).then(()=>flushEditor()).then(()=>companion?.dispose()).then(() => autoSync?.stop()).then(() => chatAutoSync?.stop()).then(() => agentAutoSync?.stop()).then(() => memoryAutoSync?.stop()).then(() => reminders?.stop()).then(() => Promise.all([attachments?.drain(), controller?.close()])).then(() => { shutdownComplete = true; app.quit(); }).catch(error => { shutdown = false; quitting = false; window?.show(); dialog.showErrorBox('尚未退出', '文字还未确认保存，窗口已保留。请重试保存后退出。' + errorCode(error)); });
  });
  app.on('window-all-closed', () => { if (!tray) app.quit(); });
  const startupTrace={module_ready_ms:performance.now()};
  app.whenReady().then(async () => { try {
    startupTrace.app_ready_ms=performance.now();
    const dataDir = join(app.getPath('userData'), 'state'); await mkdir(dataDir, { recursive: true });
    const crypto = {
      isAvailable: () => safeStorage.isAsyncEncryptionAvailable(),
      encrypt: value => safeStorage.encryptStringAsync(value),
      decrypt: async value => (await safeStorage.decryptStringAsync(value)).result,
      ensureDurable: () => process.platform==='win32'?waitForWindowsProfileKey(join(app.getPath('userData'),'Local State')):undefined
    };
    const vault = await new CredentialVault(join(dataDir, 'credentials.encrypted.json'), crypto).open();
    const background=new Background(join(dataDir,'background.json'));
    startupTrace.controller_start_ms=performance.now();
    controller = await DesktopController.open({ dataDir, vault, notify: () => { cancelStaleNotifications(); if(controller&&chatAutoSync&&!smokePath){const current=controller.meta.settings.baseUrl+'|'+(controller.cache.epoch??'');if(current!==chatConnectionSeen){chatConnectionSeen=current;chatAutoSync.start();chatAutoSync.trigger('paired');agentAutoSync?.start();agentAutoSync?.trigger('paired');memoryAutoSync?.start();memoryAutoSync?.trigger('paired');}} if (window && !window.isDestroyed()) window.webContents.send('whale:changed'); void reminders?.tick(); } });
    startupTrace.controller_ready_ms=performance.now();
    attachments = await AttachmentLibrary.open({ directory: join(dataDir, 'attachments'),
      context: () => ({ baseUrl: controller.meta.settings.baseUrl, epoch: controller.cache.epoch, token: vault.token(controller.meta.settings.baseUrl) }),
      fetcher: (...args) => controller.fetcher(...args) });
    controller.attachments=attachments;
    reminders = new LocalReminders({ database: controller.local, snapshot: () => controller.snapshot({page:"日程计划"}), supported: () => Notification.isSupported(), notify: () => { if (window && !window.isDestroyed()) window.webContents.send('whale:changed'); },
      deliver: alarm => new Promise((resolve, reject) => {
        const notice = new Notification({ title: alarm.title, body: `${alarm.kind === 'event' ? '活动' : '关键节点'} · ${new Date(alarm.target_at).toLocaleString('zh-CN', { timeZone: 'Asia/Shanghai', hour12: false })}`,
          icon: join(root, 'assets', 'icon.png'), silent: false });
        const settle = value => { clearTimeout(timeout); resolve(value); };
        const timeout = setTimeout(() => { nativeNotifications.delete(alarm.id); notice.close(); resolve(false); }, 5000);
        nativeNotifications.set(alarm.id, { notice, alarm, settle });
        notice.once('show', () => { clearTimeout(timeout); resolve(true); });
        notice.once('failed', () => { clearTimeout(timeout); nativeNotifications.delete(alarm.id); reject(Error('NATIVE_NOTIFICATION_FAILED')); });
        notice.once('close', () => { nativeNotifications.delete(alarm.id); settle(false); });
        notice.on('click', () => { window?.show(); window?.focus(); }); notice.show();
      }) });
    autoSync = new AutoSync({ sync: () => controller.sync(), enabled: () => vault.info(controller.meta.settings.baseUrl).configured,
      notify: () => { if (window && !window.isDestroyed()) window.webContents.send('whale:changed'); } });
    chatAutoSync = new AutoSync({sync:()=>controller.syncChat(),enabled:()=>vault.info(controller.meta.settings.baseUrl).configured&&Boolean(controller.cache.epoch),interval:500});
    controller.onChatChange=()=>{chatAutoSync.start();chatAutoSync.trigger('local');};
    agentAutoSync=new AutoSync({sync:()=>controller.syncAgent(),enabled:()=>vault.info(controller.meta.settings.baseUrl).configured&&Boolean(controller.cache.epoch),interval:750});
    controller.onAgentChange=()=>{agentAutoSync.start();agentAutoSync.trigger('local');};
    memoryAutoSync=new AutoSync({sync:()=>controller.syncMemory(),enabled:()=>vault.info(controller.meta.settings.baseUrl).configured&&Boolean(controller.cache.epoch),interval:1500});
    controller.onMemoryChange=()=>{memoryAutoSync.start();memoryAutoSync.trigger('local');};
    controller.onLocalChange = () => autoSync.trigger('local');
    microphoneGate=new MicrophoneGate({context:controller.voiceContext});
    wake=new WakeService({root,context:controller.voiceContext,eligible:()=>{const s=controller.snapshot({page:"新对话"});return controller.voiceContext().configured&&Boolean(controller.voiceContext().epoch)&&!s.voice.tasks.some(t=>!t.consumed&&!t.locally_cancelled&&!['failed','cancelled','interrupted'].includes(t.local_status))&&!s.chat.runs.some(r=>['queued','running'].includes(r.status));},onChange:()=>{const state=wake.snapshot();if(state.state==='off')microphoneGate.clear();if(window&&!window.isDestroyed())window.webContents.send('whale:wake-state',state);tray?.setToolTip(state.state==='listening'?'鲸鲸工作台 · 语音唤醒监听中':'鲸鲸工作台 · 唤醒关闭');},onHit:()=>{window?.show();window?.focus();window?.webContents.send('whale:wake-hit');}});
    const snapshot = options => ({ ...controller.snapshot(options), attachments: attachments.snapshot(), reminders: reminders.status(), autoSync: autoSync.snapshot() });
    const uiPath = join(root, 'ui', 'index.html'), uiUrl = pathToFileURL(uiPath).href;
    const actions = new Set(['searchRecords','queryBills','readSummaries','readRecord','retainedSnapshots','chooseBackground','clearBackground','getBackground','connectionAction','companionShow','companionValidate','companionVoice','wakeStart','wakeStop','wakeStatus','wakeAudio','voiceState','voiceBegin','voiceSubmit','voiceRefresh','voiceContinue','voiceCancel','voiceAbandon','voiceEdit','voiceReview','voiceConsume','voiceRetained','voicePermissionStatus','openMicrophoneSettings','releaseMicrophone','syncMemory','memoryDetail','prepareMemoryChange','confirmMemoryChange','retryMemoryRequest','resetMemoryHistory','retainedMemory','snapshot', 'retainedAgent','syncAgent', 'prepareAgentReview', 'agentReviewPage', 'agentResults', 'agentAction', 'retryAgentRequest', 'resetAgentHistory', 'refreshAgentBusiness', 'saveChatDraft', 'sendChat', 'chatAction', 'retryChatRequest', 'resetChatHistory', 'retainedChatDrafts', 'syncChat', 'probeChatProvider', 'stageChatFile', 'saveBillRecord', 'deleteBillRecord', 'restoreBillRecord', 'resolveBillRecord', 'billImportAction', 'billImportPage', 'billSources', 'billReport', 'stageBillFile', 'sync', 'saveLifeRecord', 'deleteLifeRecord', 'copyLifeRecord', 'restoreLifeRecord', 'resolveLifeRecord', 'previewLifeBranch', 'applyLifeBranch', 'saveNote', 'deleteNote', 'copyNote', 'resolveNote', 'restoreNote', 'saveRelation', 'deleteRelation', 'stageImage', 'attachmentImage', 'externalLink', 'attachmentsBind', 'networkOnline', 'saveRecord', 'saveEvent', 'changeEvent', 'timeline', 'retryReminder', 'deleteRecord', 'retry', 'resolve', 'settings', 'resetCache', 'createProposal', 'decide', 'undo', 'retryOperation', 'importCredentials', 'attachmentsRefresh', 'attachmentsUpload', 'attachmentsCache', 'attachmentsOpen', 'attachmentsRetry']);
    ipcMain.handle('whale:invoke', async (event, action, payload = {}) => {
      if (event.sender !== window?.webContents || event.senderFrame !== window.webContents.mainFrame || event.senderFrame.url !== uiUrl || !actions.has(action)) return { ok: false, error: 'IPC_REJECTED' };
      try {
        if(action==='syncMemory'||action==='resetMemoryHistory'){memoryAutoSync.start();memoryAutoSync.trigger('manual');}
        if(action==='syncAgent'||action==='resetAgentHistory'){agentAutoSync.start();agentAutoSync.trigger('manual');}
        if(action==='syncChat'){chatAutoSync.start();chatAutoSync.trigger('manual');}
        if(action==='companionValidate')return {ok:payload?.token===companion.state().token};
        if(action==='companionShow'){await companion.show();return {ok:true};}
        if(action==='companionVoice'){companionVoice=payload?.recording===true?{recording:true,conversation_id:payload.conversation_id,binding:JSON.stringify(controller.voiceContext()),at:Date.now()}:null;return {ok:true};}
        if(action==='retainedSnapshots')return {ok:true,data:controller.retainedSnapshots()};
        if(action==='getBackground')return {ok:true,data:await background.load()};
        if(action==='clearBackground')return {ok:true,data:await background.clear()};
        if(action==='chooseBackground'){const choice=await dialog.showOpenDialog(window,{title:'选择背景（最多 8 MiB）',properties:['openFile'],filters:[{name:'背景',extensions:['jpg','jpeg','png','gif','webp','html','htm']}]});return {ok:true,data:choice.canceled?await background.load():await background.import(choice.filePaths[0])};}
        if(action==='connectionAction')return {ok:true,data:await controller.connectionAction(payload)};
        if(action==='searchRecords')return {ok:true,data:controller.searchRecords(payload)};
        if(action==='queryBills')return {ok:true,data:controller.queryBills(payload)};
        if(action==='readSummaries')return {ok:true,data:controller.readSummaries(payload)};
        if(action==='readRecord')return {ok:true,data:controller.readRecord(payload)};
        if (action === 'snapshot') return { ok: true, data: snapshot(payload?.page ? {page:payload.page} : undefined) };
        if(action==='wakeStatus')return {ok:true,data:wake.snapshot()};
        if(action==='wakeStop')return {ok:true,data:await wake.stop()};
        if(action==='wakeStart'){const state=await wake.start();microphoneGate.arm(state.session_id,controller.voiceContext());return {ok:true,data:state};}
        if(action==='wakeAudio')return {ok:true,data:await wake.accept(payload)};
        if(['connectionAction','settings','importCredentials','resetCache','voiceBegin','sendChat'].includes(action))await wake.stop('操作或身份变化，监听已停止');
        if(action==='voicePermissionStatus')return {ok:true,data:{microphone:systemPreferences.getMediaAccessStatus('microphone')}};
        if(action==='openMicrophoneSettings'){await shell.openExternal('ms-settings:privacy-microphone');return {ok:true};}
        if(action==='releaseMicrophone'){microphoneGate.clear();return {ok:true};}
        if(action==='voiceBegin'){const item=controller.voiceBegin(payload);microphoneGate.arm(item.id,item.binding);return {ok:true,data:item};}
        if(['voiceSubmit','voiceCancel'].includes(action))microphoneGate.clear();
        if(['voiceState','voiceSubmit','voiceRefresh','voiceContinue','voiceCancel','voiceAbandon','voiceEdit','voiceReview','voiceConsume','voiceRetained'].includes(action))return {ok:true,data:await controller[action](payload)};
        if (['syncMemory','memoryDetail','prepareMemoryChange','confirmMemoryChange','retryMemoryRequest','resetMemoryHistory','retainedMemory','retainedAgent','syncAgent', 'prepareAgentReview', 'agentReviewPage', 'agentResults', 'agentAction', 'retryAgentRequest', 'resetAgentHistory', 'refreshAgentBusiness', 'saveChatDraft','sendChat','chatAction','retryChatRequest','resetChatHistory','retainedChatDrafts','syncChat','probeChatProvider','saveBillRecord', 'deleteBillRecord', 'restoreBillRecord', 'resolveBillRecord', 'billImportAction', 'billImportPage', 'billSources', 'billReport', 'saveLifeRecord', 'deleteLifeRecord', 'copyLifeRecord', 'restoreLifeRecord', 'resolveLifeRecord', 'previewLifeBranch', 'applyLifeBranch', 'saveNote', 'deleteNote', 'copyNote', 'resolveNote', 'restoreNote'].includes(action)) return { ok: true, data: await controller[action](payload) };
        if(action==='externalLink'){const u=new URL(payload.url);if(!['http:','https:'].includes(u.protocol)||u.username||u.password||/[\s\\\u0000-\u001f]/.test(payload.url))throw Error('INVALID_LINK');await shell.openExternal(u.href);return {ok:true};}
        if(action==='attachmentImage')return {ok:true,data:await attachments.imageData(payload.id)};
        if(action==='stageBillFile'){const choice=await dialog.showOpenDialog(window,{title:'选择原始流水（最多20 MiB）',properties:['openFile'],filters:[{name:'账单',extensions:['csv','tsv','xlsx','xls','pdf']}]});const file=choice.canceled?null:await attachments.stageBillFile(choice.filePaths[0]);controller.onLocalChange?.();return {ok:true,data:file};}
        if(action==='stageChatFile'){const choice=await dialog.showOpenDialog(window,{title:'为聊天添加图片或PDF（最多20 MiB）',properties:['openFile'],filters:[{name:'图片或PDF',extensions:['png','jpg','jpeg','gif','webp','pdf']}]});const file=choice.canceled?null:await attachments.stageFile(choice.filePaths[0]);controller.onLocalChange?.();return {ok:true,data:file};}
        if(action==='stageImage'){const choice=await dialog.showOpenDialog(window,{title:'选择离线图片',properties:['openFile'],filters:[{name:'图片',extensions:['png','jpg','jpeg','gif','webp']}]});const file=choice.canceled?null:await attachments.stageFile(choice.filePaths[0]);controller.onLocalChange?.();return {ok:true,data:file};}
        if (action === 'networkOnline') { autoSync.trigger('online');chatAutoSync.trigger('online');agentAutoSync.trigger('online');memoryAutoSync.trigger('online'); return { ok: true }; }
        if (action === 'sync') autoSync.trigger('manual');
        if (action === 'importCredentials') {
          const choice = await dialog.showOpenDialog(window, { title: '导入本地 owner 设备凭据', properties: ['openFile'], filters: [{ name: '设备凭据 JSON', extensions: ['json'] }] });
          if (!choice.canceled) { await controller.importCredentialsFile(choice.filePaths[0]); autoSync.trigger('paired');chatAutoSync.trigger('paired');agentAutoSync.trigger('paired');memoryAutoSync.trigger('paired'); }
          return { ok: true, data: snapshot() };
        }
        if(action==='attachmentsBind')await attachments.bindLocal(payload.id);
        else if (action === 'retryReminder') await reminders.retry(payload);
        else if (action === 'attachmentsRefresh') await attachments.refresh();
        else if (action === 'attachmentsUpload') {
          const choice = await dialog.showOpenDialog(window, { title: '上传图片或 PDF（最多 20 MiB）', properties: ['openFile'], filters: [{ name: '图片或 PDF', extensions: ['png', 'jpg', 'jpeg', 'gif', 'webp', 'pdf'] }] });
          if (!choice.canceled) {await attachments.stageFile(choice.filePaths[0]);controller.onLocalChange?.();}
        } else if (action === 'attachmentsCache') await attachments.cache(payload.id, { force: true });
        else if (action === 'attachmentsRetry') await attachments.retry(payload.id);
        else if (action === 'attachmentsOpen') {
          const path = await attachments.cache(payload.id);
          if (await shell.openPath(path)) throw Error('ATTACHMENT_OPEN_FAILED');
        } else await controller[action](payload);
        return { ok: true, data: snapshot() };
      } catch (error) { return { ok: false, error: errorCode(error) }; }
    });
    session.defaultSession.setPermissionRequestHandler((contents,permission,callback,details)=>callback(microphoneGate.allows({ownContents:contents===window?.webContents,ownUrl:details.requestingUrl===uiUrl,mainFrame:details.isMainFrame===true,permission,mediaTypes:details.mediaTypes})));
    session.defaultSession.setPermissionCheckHandler((contents,permission,_origin,details)=>microphoneGate.allows({ownContents:contents===window?.webContents,ownUrl:details.requestingUrl===uiUrl,mainFrame:details.isMainFrame===true,permission,mediaTypes:details.mediaType?[details.mediaType]:[]}));
    session.defaultSession.on('will-download', event => event.preventDefault());
    startupTrace.window_start_ms=performance.now();
    window = new BrowserWindow({ width: 1320, height: 880, minWidth: 980, minHeight: 680, show: false,
      title: '鲸鲸工作台 · Windows 开发版', backgroundColor: '#0b1525', icon: join(root, 'assets', 'icon.png'),
      webPreferences: { preload: join(root, 'preload.cjs'), sandbox: true, contextIsolation: true, nodeIntegration: false, webSecurity: true, backgroundThrottling:false, devTools: Boolean(smokePath) }
    });
    companion=await new CompanionWindow({root,dataDir,smoke:Boolean(smokePath),getBinding:controller.voiceContext,
      getState:()=>presentation(controller.snapshot({page:"新对话"}),wake.snapshot(),companionVoice&&Date.now()-companionVoice.at<2500&&companionVoice.binding===JSON.stringify(controller.voiceContext())?companionVoice:{}),
      openTarget:async target=>{window.show();window.focus();window.webContents.send('whale:companion-open',target);}
    }).init();
    Menu.setApplicationMenu(null);
    if (smokePath) window.webContents.on('console-message', (_event, details) => { if (details?.message) smokeErrors.push(details.message.slice(0, 500)); });
    window.webContents.setWindowOpenHandler(() => ({ action: 'deny' }));
    window.webContents.on('render-process-gone',()=>{companionVoice=null;void wake.stop('界面进程退出');});
    window.webContents.on('will-navigate', event => event.preventDefault());
    window.webContents.on('will-attach-webview', event => event.preventDefault());
    window.on('focus', () => autoSync.trigger('foreground'));
    window.on('hide',()=>{companionVoice=null;microphoneGate.clear();window.webContents.send('whale:voice-stop');});
    window.on('close', event => { if (!quitting) { event.preventDefault(); flushEditor().then(() => { if (tray && controller.meta.settings.closeToTray) window.hide(); else app.quit(); }).catch(() => dialog.showErrorBox('尚未关闭', '本机保存尚未完成，已保留编辑窗口，请重试。')); } });
    window.once('ready-to-show', () => window.show());
    const icon = nativeImage.createFromPath(join(root, 'assets', 'icon.png'));
    if (!icon.isEmpty()) {
      tray = new Tray(icon.resize({ width: 24, height: 24 })); tray.setToolTip('鲸鲸工作台 · 开发版');
      tray.setContextMenu(Menu.buildFromTemplate([
        { label: '打开鲸鲸工作台', click: () => { window.show(); window.focus(); } },
        { label:'显示数字人',click:()=>void companion.show() },
        { label:'找回数字人（取消穿透）',click:()=>void companion.recover() },
        { label:'关闭数字人',click:()=>companion.close() },
        { label:'停止语音唤醒',click:()=>void wake.stop('已从托盘停止') },
        { label: '同步', click: () => { autoSync.trigger('manual'); controller.sync().catch(() => {}); } }, { type: 'separator' },
        { label: '退出', click: () => app.quit() }
      ]));
      tray.on('double-click', () => { window.show(); window.focus(); });
    }
    startupTrace.load_start_ms=performance.now();
    await window.loadFile(uiPath);
    startupTrace.load_ready_ms=performance.now();
    reminders.start();
    if (!smokePath) {autoSync.start();chatAutoSync.start();agentAutoSync.start();memoryAutoSync.start();}
    if (smokePath) {
      const { runElectronSmoke } = await import('./scripts/electron-smoke.mjs');
      await runElectronSmoke({ window, controller, vault, attachments, reminders, autoSync, chatAutoSync, agentAutoSync, memoryAutoSync, microphoneGate, companion, dialog, dataDir, configPath: smokePath, startupTrace });
      quitting = true; app.quit();
    }
  } catch (error) {
    if (smokePath) {
      await writeFile(join(dirname(smokePath), 'smoke-failure.json'), JSON.stringify({ error: errorCode(error), message: error.message, stack: error.stack, rendererErrors: smokeErrors.slice(-8) }, null, 2));
    } else dialog.showErrorBox('鲸鲸工作台无法启动', `本地数据已保留。错误：${errorCode(error)}`);
    app.exit(1);
  } });
}
