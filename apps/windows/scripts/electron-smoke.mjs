import assert from 'node:assert/strict';
import { isDeepStrictEqual } from 'node:util';
import { cpus, totalmem } from 'node:os';
import { readFile, writeFile, mkdir } from 'node:fs/promises';
import { join, dirname } from 'node:path';
import { setTimeout as delay } from 'node:timers/promises';

/** Explicit developer smoke mode only; uses isolated generated credentials and data. */
export async function runElectronSmoke({ window, controller, vault, attachments, reminders, autoSync, chatAutoSync, agentAutoSync, memoryAutoSync, microphoneGate, companion, dialog, dataDir, configPath, startupTrace }) {
  const config = JSON.parse(await readFile(configPath, 'utf8'));
  window.webContents.setBackgroundThrottling(false);
  if(config.phase==='references'){
    const js=value=>window.webContents.executeJavaScript(value);await js("(async()=>{page='随手记';await refresh();await window.RelationsUI.open('scale-note-0',snapshot,{notify(){},act,ask});})()");
    const count=await js("document.querySelector('.relations-dialog select').options.length");assert(count>0&&count<=200,'REFERENCE_CHOICES_NOT_BOUNDED');await js("(async()=>{const e=document.querySelector('[aria-label=\"搜索关联记录\"]');e.value='规模消费 49999';e.dispatchEvent(new Event('input'));})()");const until=Date.now()+10000;while(await js("document.querySelector('.relations-dialog select').options.length")!==1){assert(Date.now()<until,'SEARCH_TIMEOUT');await delay(20);}assert.equal(await js("document.querySelector('.relations-dialog select').value"),'record:scale-bill-49999');
    const detail=await js("window.whale.invoke('readRecord',{id:'scale-bill-00000',scope:snapshot.settings.baseUrl,epoch:snapshot.epoch})");assert(detail.ok);assert.deepEqual(detail.data,controller.cache.get('scale-bill-00000'));
    const stale=await js("window.whale.invoke('readSummaries',{scope:snapshot.settings.baseUrl,epoch:'old-history'})");assert.equal(stale.ok,false);
    await js("document.querySelector('.relations-dialog').close()");await writeFile(join(config.outputPath,'references.json'),JSON.stringify({passed:true,checks:3,choices:count,complete_record:true,old_epoch_rejected:true}));return;
  }
  if(config.phase==='cold'){const end=performance.now()+60000;while(!await window.webContents.executeJavaScript("Boolean(document.querySelector('.hero')&&document.querySelector('.stats'))")){assert(performance.now()<end,'COLD_HOME_TIMEOUT');await delay(20);}await window.webContents.executeJavaScript('new Promise(r=>requestAnimationFrame(()=>requestAnimationFrame(r)))');await writeFile(join(config.outputPath,'cold-ready.json'),JSON.stringify({ready_at:Date.now(),phases:{...startupTrace,home_interactive_ms:performance.now()},recordCount:await window.webContents.executeJavaScript('snapshot.recordCount'),pid:process.pid}));return;}
  if(config.phase==='scale'){const {runScaleNative}=await import('./scale-native.mjs');return runScaleNative({window,controller,config});}
  if(config.phase==='business'){const {runShellNative}=await import('./shell-native.mjs');await runShellNative({window,controller,config,dialog});const {runBusinessNative}=await import('./business-native.mjs');return runBusinessNative({window,controller,config});}
  if(config.phase==='workspaces'){const {runShellNative}=await import('./shell-native.mjs');await runShellNative({window,controller,config,dialog});const {runWorkspacesNative}=await import('./workspaces-native.mjs');return runWorkspacesNative({window,controller,config});}
  if(config.phase==='shell'){const {runShellNative}=await import('./shell-native.mjs');return runShellNative({window,controller,config,dialog});}
  if(config.phase==='companion'){const {runCompanionNative}=await import('./companion-native.mjs');return runCompanionNative({window,controller,companion,config});}
  if(config.phase==='wake-ui'||config.phase==='wake-reopen'){const {runWakeNative}=await import('./wake-native.mjs');return runWakeNative({window,controller,vault,config,microphoneGate});}
  // Isolated acceptance mode: keep frame capture observable when other test windows overlap.
  window.webContents.setBackgroundThrottling(false);
  const invoke = async (action, payload = {}) => {
    const result = await window.webContents.executeJavaScript(`window.whale.invoke(${JSON.stringify(action)}, ${JSON.stringify(payload)})`);
    assert.equal(result.ok, true, result.error); return result.data;
  };
  const waitRendered = async expression => { const started=performance.now(); while(!await window.webContents.executeJavaScript(expression)){assert(performance.now()-started<5000,'LEGACY_RENDER_TIMEOUT '+expression);await delay(20);} };
  const prefs = window.webContents.getLastWebPreferences();
  assert.equal(prefs.sandbox, true); assert.equal(prefs.contextIsolation, true); assert.equal(prefs.nodeIntegration, false);
  const isolation = await window.webContents.executeJavaScript('({require:typeof require,process:typeof process,bridge:typeof window.whale.invoke})');
  assert.deepEqual(isolation, { require: 'undefined', process: 'undefined', bridge: 'function' });
  assert.equal((await window.webContents.executeJavaScript("window.whale.invoke('shell-exec', {})")).ok, false);
  await window.webContents.executeJavaScript('refresh()');
  if(['voice-ui','voice-reopen'].includes(config.phase)){const {runVoiceNative}=await import('./voice-native.mjs');return runVoiceNative({window,controller,vault,config,microphoneGate});}
  if(['memory-ui','memory-reopen'].includes(config.phase)){const {runMemoryNative}=await import('./memory-native.mjs');return runMemoryNative({window,controller,vault,autoSync,chatAutoSync,agentAutoSync,memoryAutoSync,config});}
  if(['agent-vault','agent-ui','agent-reopen'].includes(config.phase)){const {runAgentNative}=await import('./agent-native.mjs');return runAgentNative({window,controller,vault,companion,attachments,autoSync,chatAutoSync,agentAutoSync,dataDir,config});}
  if(['chat-ui','chat-reopen'].includes(config.phase)){
    const wait=async(expression,ms=15000)=>{const deadline=performance.now()+ms;while(!await window.webContents.executeJavaScript(expression)){if(performance.now()>deadline)throw Error('CHAT_UI_WAIT_TIMEOUT '+expression);await delay(15);}};
    const click=async text=>window.webContents.executeJavaScript(`(()=>{const b=[...document.querySelectorAll('button')].find(b=>b.textContent===${JSON.stringify(text)});if(!b)throw Error('MISSING_CHAT_BUTTON '+${JSON.stringify(text)});b.click();})()`);
    const openChat=async()=>{await window.webContents.executeJavaScript("[...document.querySelectorAll('#navigation button')].find(b=>b.textContent.includes('新对话')).click()");await wait('window.ChatUI.visible().mounted');};
    const fill=async(text,title='原生聊天验收')=>window.webContents.executeJavaScript(`(()=>{const title=document.querySelector('[aria-label="对话标题"]'),body=document.querySelector('[aria-label="聊天消息"]'),provider=document.querySelector('[aria-label="服务器模型"]');title.value=${JSON.stringify(title)};body.value=${JSON.stringify(text)};provider.value='fixture';title.dispatchEvent(new Event('input',{bubbles:true}));body.dispatchEvent(new Event('input',{bubbles:true}));provider.dispatchEvent(new Event('change',{bubbles:true}));})()`);
    window.setAlwaysOnTop(true);window.show();window.focus();window.moveTop();
    await Promise.race([window.webContents.executeJavaScript('new Promise(r=>requestAnimationFrame(()=>requestAnimationFrame(r)))'),delay(5000).then(()=>{throw Error('CHAT_PRESENTATION_TIMEOUT');})]);
    if(config.phase==='chat-reopen'){
      controller.fetcher=async()=>{throw Error('SIMULATED_OFFLINE');};const snapshot=controller.snapshot().chat;assert.deepEqual(snapshot.messages,config.messages);assert.equal(snapshot.cursor,config.cursor);for(const saved of config.saved){const draft=snapshot.drafts.find(d=>d.conversation_id===saved.conversation_id);assert.deepEqual(draft,saved);}assert.deepEqual(await attachments.cachedIds([config.image_id]),[config.image_id]);
      await openChat();await window.webContents.executeJavaScript(`window.ChatUI.select(${JSON.stringify(config.saved.at(-1).conversation_id)})`);assert.equal((await window.webContents.executeJavaScript('window.ChatUI.visible()')).text,config.saved.at(-1).text);
      await window.webContents.executeJavaScript(`window.ChatUI.select(${JSON.stringify(config.online_conversation_id)})`);assert((await window.webContents.executeJavaScript('window.ChatUI.visible()')).messages.some(text=>text.includes('已完整结束。')));await window.webContents.executeJavaScript('new Promise(r=>requestAnimationFrame(()=>requestAnimationFrame(r)))');await delay(100);await writeFile(join(config.outputPath,'windows-chat-offline-reopen.png'),(await window.webContents.capturePage()).toPNG());
      controller.fetcher=fetch;await controller.sync();await controller.syncChat();await window.webContents.executeJavaScript('refresh()');assert.deepEqual(controller.snapshot().chat.messages,config.messages);await writeFile(join(config.outputPath,'chat-reopen.json'),JSON.stringify({ok:true,actualNewProcess:true,completeMessages:config.messages.length,twentyFullDraftsMatched:true,privateAttachmentChecksumVerified:true,offlineMountedHistory:true,stableCursor:true,reconnectNoDuplicate:true},null,2));return;
    }
    await controller.settings({baseUrl:config.baseUrl});await vault.importFile(config.credentialsPath,config.baseUrl);await controller.sync();await controller.syncChat();const existingImage=await attachments.stageFile(config.imagePath);await attachments.uploadPending();await window.webContents.executeJavaScript('refresh()');await openChat();assert.equal((await window.webContents.executeJavaScript('window.ChatUI.visible()')).conversation_id,null);await click('选择已有附件');await wait("Boolean(document.querySelector('.chat-file-dialog[open]'))");await click(existingImage.filename);await wait('snapshot.chat.drafts.some(d=>d.attachments.length===1)');await fill('原生文字 <script>纯文本</script> 📚');
    const originalPicker=dialog.showOpenDialog;dialog.showOpenDialog=async()=>({canceled:false,filePaths:[config.imagePath]});await click('添加图片 / PDF');await wait('snapshot.chat.drafts.some(d=>d.attachments.length===1)');dialog.showOpenDialog=originalPicker;const image_id=controller.snapshot().chat.drafts.find(d=>d.attachments.length).attachments[0];await attachments.uploadPending();assert.equal(await window.webContents.executeJavaScript("document.querySelector('.chat-composer').getBoundingClientRect().bottom<=window.innerHeight"),true,'CHAT_COMPOSER_BELOW_VIEWPORT');const online_conversation_id=(await window.webContents.executeJavaScript('window.ChatUI.visible()')).conversation_id;
    await click('发送');await wait("snapshot.chat.messages.some(m=>m.role==='assistant'&&m.status==='streaming'&&m.text.includes('部分回复'))");assert((await window.webContents.executeJavaScript('window.ChatUI.visible()')).messages.some(text=>text.includes('<script>纯文本</script>')));assert.equal(await window.webContents.executeJavaScript("document.querySelectorAll('.chat-text script').length"),0);
    await chatAutoSync.stop();controller.fetcher=async()=>{throw Error('SIMULATED_OFFLINE');};await delay(1100);assert.equal(controller.snapshot().chat.messages.find(m=>m.role==='assistant').status,'streaming');controller.fetcher=fetch;await controller.syncChat();chatAutoSync.start();await wait("snapshot.chat.messages.some(m=>m.role==='assistant'&&m.status==='complete')");await window.webContents.executeJavaScript('new Promise(r=>requestAnimationFrame(()=>requestAnimationFrame(r)))');await delay(100);await writeFile(join(config.outputPath,'windows-chat-streaming.png'),(await window.webContents.capturePage()).toPNG());
    await window.webContents.executeJavaScript('window.ChatUI.newChat()');await fill('停止验收');await click('发送');await wait("snapshot.chat.runs.some(r=>r.status==='running')&&window.ChatUI.visible().messages.some(t=>t.includes('部分回复：停止验收'))");await click('停止回复');await wait("snapshot.chat.runs.some(r=>r.status==='cancelled')");await click('重新生成回复');await wait("document.getElementById('confirm').open");await window.webContents.executeJavaScript("document.getElementById('confirm-ok').click()");await wait("snapshot.chat.runs.filter(r=>r.status==='completed').length===2");
    await window.webContents.executeJavaScript('window.ChatUI.newChat()');await fill('断流验收');await click('发送');await wait("snapshot.chat.runs.some(r=>r.status==='interrupted')");await click('重新生成回复');await wait("document.getElementById('confirm').open");await window.webContents.executeJavaScript("document.getElementById('confirm-ok').click()");await wait("snapshot.chat.runs.filter(r=>r.status==='completed').length===3");assert.equal(controller.snapshot().chat.messages.filter(m=>m.role==='user').length,3);assert.equal(controller.snapshot().chat.messages.filter(m=>m.role==='assistant').length,5);
    await window.webContents.executeJavaScript("[...document.querySelectorAll('#navigation button')].find(b=>b.textContent.includes('设置')).click()");await wait("document.getElementById('page-title').textContent==='设置'");await click('模型服务');assert((await window.webContents.executeJavaScript("document.getElementById('content').textContent")).includes('提供方不具备业务工具能力'));assert.equal(await window.webContents.executeJavaScript("document.querySelectorAll('#content input[type=password]').length"),0);await click('检测连接');await openChat();
    await window.webContents.executeJavaScript(`(()=>{const first={...snapshot,epoch:'native-reset-check',chat:{...snapshot.chat,history_changed:true}},second={...first,chat:{...first.chat,epoch:'native-reset-check',conversations:[],messages:[],runs:[],drafts:[],requests:[]}};window.ChatUI.render(document.getElementById('content'),first,{ask,notify,refresh,act});window.ChatUI.render(document.getElementById('content'),second,{ask,notify,refresh,act});})()`);assert.equal((await window.webContents.executeJavaScript('window.ChatUI.visible()')).conversation_id,null,'CHAT_RESET_RETAINED_OLD_COMPOSER');await window.webContents.executeJavaScript('refresh()');
    await chatAutoSync.stop();await autoSync.stop();controller.fetcher=async()=>{throw Error('SIMULATED_OFFLINE');};const saved=[],durations=[];
    for(let i=0;i<20;i++){await window.webContents.executeJavaScript('window.ChatUI.newChat()');const id=(await window.webContents.executeJavaScript('window.ChatUI.visible()')).conversation_id,text='离线草稿 '+i+'\n中文、emoji 📚 与完整文字。'.repeat(8),title='未发送 '+i,start=performance.now();await fill(text,title);while(controller.snapshot().chat.drafts.find(d=>d.conversation_id===id)?.text!==text){if(performance.now()-start>=1000){await writeFile(join(config.outputPath,'chat-local-save-slow.json'),JSON.stringify({i,elapsed:performance.now()-start,durations,visible:await window.webContents.executeJavaScript('window.ChatUI.visible()')},null,2));throw Error('CHAT_LOCAL_SAVE_TOO_SLOW');}await delay(15);}durations.push(performance.now()-start);assert.equal((await window.webContents.executeJavaScript('window.ChatUI.visible()')).text,text);saved.push(controller.snapshot().chat.drafts.find(d=>d.conversation_id===id));}
    await window.webContents.executeJavaScript('new Promise(r=>requestAnimationFrame(()=>requestAnimationFrame(r)))');await delay(100);await writeFile(join(config.outputPath,'windows-chat-offline-draft.png'),(await window.webContents.capturePage()).toPNG());const snapshot=controller.snapshot().chat;await writeFile(join(dirname(configPath),'chat-kill-ready.json'),JSON.stringify({saved,durations,image_id,online_conversation_id,messages:snapshot.messages,cursor:snapshot.cursor}));await new Promise(()=>{});return;
  }
  if(['bill-editor','bill-reopen','bill-import-ui'].includes(config.phase)){
    const wait=async(expression,ms=10000)=>{const deadline=performance.now()+ms;while(!await window.webContents.executeJavaScript(expression)){if(performance.now()>deadline)throw Error('BILL_UI_WAIT_TIMEOUT: '+expression);await delay(15);}};
    await controller.settings({baseUrl:config.baseUrl});await vault.importFile(config.credentialsPath,config.baseUrl);
    if(config.phase!=='bill-reopen')await controller.sync();
    await window.webContents.executeJavaScript('refresh()');
    await window.webContents.executeJavaScript(`[...document.querySelectorAll('#navigation button')].find(b=>b.textContent.includes('账单')).click()`);await wait("document.getElementById('page-title').textContent==='账单'");
    window.setAlwaysOnTop(true);window.show();window.focus();window.moveTop();
    await Promise.race([window.webContents.executeJavaScript('new Promise(r=>requestAnimationFrame(()=>requestAnimationFrame(r)))'),delay(5000).then(()=>{throw Error('BILL_PRESENTATION_FRAME_TIMEOUT');})]);
    if(config.phase==='bill-editor'){
      controller.fetcher=async()=>{throw Error('SIMULATED_OFFLINE');};const saved=[],durations=[];
      for(const item of config.cases){await window.webContents.executeJavaScript(`window.BillsUI.create(${JSON.stringify(item.payload.type)},${JSON.stringify(item.id)})`);await wait(`window.BillsUI.visible().id===${JSON.stringify(item.id)}&&window.BillsUI.visible().mounted`);const start=performance.now();await window.webContents.executeJavaScript(`window.BillsUI.fill(${JSON.stringify(item.payload)})`);while(!isDeepStrictEqual(controller.bills.get(item.id)?.payload,item.payload)){if(performance.now()-start>=1000){await writeFile(join(dirname(configPath),'bill-local-save-slow.json'),JSON.stringify({id:item.id,elapsed:performance.now()-start,durations,visibility:await window.webContents.executeJavaScript('({visibility:document.visibilityState,focused:document.hasFocus(),bill:window.BillsUI.visible()})')},null,2));throw Error('BILL_LOCAL_SAVE_TOO_SLOW');}await delay(15);}const duration=performance.now()-start;assert.ok(duration<=1000,'BILL_LOCAL_SAVE_TOO_SLOW');durations.push(duration);assert.deepEqual((await window.webContents.executeJavaScript('window.BillsUI.visible()')).payload,item.payload);saved.push(item);}
      await writeFile(join(config.outputPath,'windows-bill-editor.png'),(await window.webContents.capturePage()).toPNG());await writeFile(join(dirname(configPath),'bill-kill-ready.json'),JSON.stringify({ok:true,durations,saved}));await new Promise(()=>{});
    }
    if(config.phase==='bill-import-ui'){
      const click=async text=>window.webContents.executeJavaScript(`(()=>{const b=[...document.querySelectorAll('button')].find(b=>b.textContent===${JSON.stringify(text)});if(!b)throw Error('MISSING_BUTTON '+${JSON.stringify(text)});b.click();})()`);
      await click('流水导入');await click('＋ 导入流水');await wait("!!document.querySelector('dialog[open] [data-bill-field=source]')");
      await window.webContents.executeJavaScript("document.querySelector('dialog[open] [data-bill-field=source]').value='boc';document.querySelector('dialog[open] [data-bill-field=account_id]').value='cash'");
      dialog.showOpenDialog=async()=>({canceled:false,filePaths:[config.statementPath]});await click('选择原始文件');await wait("document.querySelector('dialog[open]').textContent.includes('已存本机')");await click('上传并解析');await wait("snapshot.billImports.imports.some(i=>i.status==='draft')",60000);
      const batch=controller.snapshot().billImports.imports.find(i=>i.status==='draft');assert.equal(batch.row_count,config.rowCount);await window.webContents.executeJavaScript(`window.BillsUI.selectImport(${JSON.stringify(batch.id)})`);await wait('window.BillsUI.visible().import_page?.rows===200');assert.equal(await window.webContents.executeJavaScript("document.querySelector('.bill-unvalued-pending')?.textContent"),'其中 1 行金额或币种未知，不包含于上述待核对金额小计。');
      await click('下一页');await wait('window.BillsUI.visible().import_page?.from===200');await click('上一页');await wait('window.BillsUI.visible().import_page?.from===0');
      await click('核对 / 纠错 / 账户映射');await wait("!!document.querySelector('dialog[open] [data-bill-field=action]')");assert.equal(await window.webContents.executeJavaScript("document.querySelector('dialog[open] [data-bill-field=amount_minor]').value"),'');await window.webContents.executeJavaScript("(()=>{const a=document.querySelector('dialog[open] [data-bill-field=action]');a.value='exclude';a.dispatchEvent(new Event('change',{bubbles:true}));document.querySelector('dialog[open] [data-bill-field=reason]').value='合成验收：本行明确排除';})()");await click('确认该行决定');await wait('snapshot.billImports.imports[0].revision===2&&window.BillsUI.visible().import_page?.revision===2&&window.BillsUI.visible().import_page?.rows===200');
      const revised=controller.snapshot().billImports.imports[0];assert.equal(revised.summary.counts.exclude,1);assert.equal(revised.summary.counts.create,config.rowCount-1);assert.equal(await window.webContents.executeJavaScript("document.querySelector('.bill-unvalued-pending')===null"),true);
      const onlineFetch=controller.fetcher;controller.fetcher=async()=>{throw Error('SIMULATED_OFFLINE');};await window.webContents.executeJavaScript(`window.BillsUI.selectImport(${JSON.stringify(batch.id)})`);assert.equal((await window.webContents.executeJavaScript('window.BillsUI.visible()')).import_page.rows,200);controller.fetcher=onlineFetch;
      let loseReply=true,losePage=true,confirmRequests=[];controller.fetcher=async(url,opts)=>{if(url.endsWith('/confirm')){confirmRequests.push(JSON.parse(opts.body));const r=await fetch(url,opts);if(loseReply){loseReply=false;throw Error('CONFIRM_REPLY_LOST');}return r;}if(url.includes('/bills/commands/')&&url.includes('cursor=200')&&losePage)throw Error('RESULT_PAGE_LOST');return fetch(url,opts);};
      await click('确认完整批次');await wait("[...document.querySelectorAll('dialog[open]')].some(d=>d.textContent.includes('确认这个完整批次'))");await click('确认入账');await wait("snapshot.billImports.operations.some(o=>o.action==='confirm'&&o.status==='uncertain')");assert.equal(controller.cache.list().filter(r=>r.type==='bill_entry').length,0);
      await window.webContents.executeJavaScript("[...document.querySelectorAll('dialog[open]')].forEach(d=>d.close())");await window.webContents.executeJavaScript("[...document.querySelectorAll('.bill-list button')].find(b=>b.textContent.includes('恢复原请求')).click()");await wait("snapshot.billImports.operations.some(o=>o.status==='materializing')");assert.equal(controller.cache.list().filter(r=>r.type==='bill_entry').length,0);assert.equal(confirmRequests.length,2);assert.deepEqual(confirmRequests[0],confirmRequests[1]);
      losePage=false;await window.webContents.executeJavaScript("[...document.querySelectorAll('.bill-list button')].find(b=>b.textContent.includes('继续下载结果')).click()");await wait("snapshot.billImports.operations.some(o=>o.action==='confirm'&&o.status==='completed')",60000);assert.equal(controller.cache.list().filter(r=>r.type==='bill_entry').length,config.rowCount-1);assert.equal(confirmRequests.length,3);assert.deepEqual(confirmRequests[0],confirmRequests[2]);
      await click('账目');await wait("document.querySelectorAll('.bill-list .bill-row').length===200");for(let page=0;page<5;page++)await click('下一页账目');assert.equal(await window.webContents.executeJavaScript("document.querySelectorAll('.bill-list .bill-row').length"),199);await window.webContents.executeJavaScript("[...document.querySelectorAll('.bill-list .bill-row')].at(-1).click()");await wait('window.BillsUI.visible().mounted');await click('月度开销');await wait("document.querySelectorAll('.bill-editor .bill-row').length===200");await window.webContents.executeJavaScript("(()=>{const input=document.querySelector('[data-bill-field=report_category]');input.focus();input.value='未分类';input.dispatchEvent(new Event('input',{bubbles:true}));if(!input.isConnected||document.activeElement!==input)throw Error('REPORT_FILTER_FOCUS_LOST');})()");for(let page=0;page<5;page++)await click('下一页明细');assert.equal(await window.webContents.executeJavaScript("document.querySelectorAll('.bill-editor .bill-row').length"),199);await writeFile(join(config.outputPath,'windows-bill-report.png'),(await window.webContents.capturePage()).toPNG());await click('流水导入');
      await window.webContents.executeJavaScript(`window.BillsUI.selectImport(${JSON.stringify(batch.id)})`);await wait("snapshot.billImports.imports[0].status==='confirmed'");await writeFile(join(config.outputPath,'windows-bill-import.png'),(await window.webContents.capturePage()).toPNG());
      await click('72 小时内撤销整批');await wait("document.getElementById('confirm').open");await window.webContents.executeJavaScript("document.getElementById('confirm-ok').click()");await wait("snapshot.billImports.imports[0].status==='cancelled'",60000);assert.equal(controller.cache.list().filter(r=>r.type==='bill_entry').length,0);assert.equal(controller.cache.list({includeDeleted:true}).filter(r=>r.type==='bill_entry'&&r.deleted).length,config.rowCount-1);
      await click('＋ 导入流水');await wait("!!document.querySelector('dialog[open] [data-bill-field=source]')");await window.webContents.executeJavaScript("document.querySelector('dialog[open] [data-bill-field=source]').value='boc';document.querySelector('dialog[open] [data-bill-field=account_id]').value='cash'");await click('选择原始文件');await wait("document.querySelector('dialog[open]').textContent.includes('已存本机')");await click('上传并解析');await wait("snapshot.billImports.imports.length===2&&[...document.querySelectorAll('button')].some(b=>b.textContent==='取消本批')",60000);await click('取消本批');await wait("document.getElementById('confirm').open");await window.webContents.executeJavaScript("document.getElementById('confirm-ok').click()");await wait("snapshot.billImports.imports.every(i=>i.status==='cancelled')");assert.deepEqual(await attachments.cachedIds([batch.attachment_id]),[batch.attachment_id]);
      await writeFile(join(config.outputPath,'bill-import-ui.json'),JSON.stringify({ok:true,actualFileDialog:true,canonicalParser:true,syntheticStatement:true,rawRows:config.rowCount,previewPageRows:200,actualNextAndPrevious:true,rowCorrectionViaControls:true,missingAmountNeverInvented:true,unvaluedPendingExcludedFromSubtotalExplained:true,explanationRemovedAfterExplicitExclusion:true,offlineCachedPreviewViaActualControls:true,atomicPostedRows:config.rowCount-1,allLedgerRowsReachableThroughPagination:true,ledgerLastPageRows:199,allReportRowsReachableThroughPagination:true,reportCategoryTypingKeepsFocus:true,confirmationReplyLost:true,secondResultPageLost:true,sameCommandRetried:true,allPagesMaterialized:true,batchUndoViaActualControls:true,cancelViaActualControls:true,originalFileRetainedAfterCancel:true},null,2));return;
    }
    if(config.phase==='bill-reopen'){
      for(const item of config.saved){assert.deepEqual(controller.bills.get(item.id).payload,item.payload);await window.webContents.executeJavaScript(`window.BillsUI.select(${JSON.stringify(item.id)})`);await wait(`window.BillsUI.visible().id===${JSON.stringify(item.id)}&&window.BillsUI.visible().mounted`);assert.deepEqual((await window.webContents.executeJavaScript('window.BillsUI.visible()')).payload,item.payload);}
      await controller.sync();for(const item of config.saved){assert.deepEqual(controller.cache.get(item.id).content,item.payload.content);assert.equal(controller.bills.get(item.id).ack_revision,controller.bills.get(item.id).revision);}
      await writeFile(join(config.outputPath,'bill-reopen.json'),JSON.stringify({ok:true,actualMountedForms:config.saved.length,allFieldsReopened:true,afterKill:true,allRecordsSynced:true,schema:controller.local.migrationInfo().schema},null,2));return;
    }
  }
  if(['life-editor','life-reopen','life-scene'].includes(config.phase)){
    const wait=async(expression,ms=10000)=>{const deadline=performance.now()+ms;while(!await window.webContents.executeJavaScript(expression)){if(performance.now()>deadline)throw Error('LIFE_UI_WAIT_TIMEOUT: '+expression);await delay(15);}};
    const navigate=async type=>{const page=type==='life_node'?'人生地图':'我的成就';await window.webContents.executeJavaScript(`document.getElementById('page-title').textContent===${JSON.stringify(page)}||[...document.querySelectorAll('#navigation button')].find(b=>b.textContent.includes(${JSON.stringify(page)})).click()`);await wait(`document.getElementById('page-title').textContent===${JSON.stringify(page)}`);};
    const show=async item=>{await navigate(item.payload.type);await window.webContents.executeJavaScript(`window.LifeUI.select(${JSON.stringify(item.id)})`);await wait(`window.LifeUI.visible().id===${JSON.stringify(item.id)}&&window.LifeUI.visible().mounted`);};
    window.setAlwaysOnTop(true);window.show();window.focus();window.moveTop();
    const present=async()=>{window.show();window.focus();window.moveTop();await Promise.race([window.webContents.executeJavaScript('new Promise(r=>requestAnimationFrame(()=>requestAnimationFrame(r)))'),delay(5000).then(()=>{throw Error('PRESENTATION_FRAME_TIMEOUT');})]);};
    if(config.phase==='life-editor'){
      const oldPicker=dialog.showOpenDialog;dialog.showOpenDialog=async()=>({canceled:false,filePaths:[config.imagePath]});const image=await invoke('stageImage');dialog.showOpenDialog=oldPicker;assert.equal(image.server_scope,null);
      const saved=[],durations=[];
      for(const item of config.cases){await navigate(item.payload.type);await window.webContents.executeJavaScript(`window.LifeUI.create(${JSON.stringify(item.payload.type)},${JSON.stringify(item.payload.content.kind??'goal')},${JSON.stringify(item.id)})`);await wait(`window.LifeUI.visible().id===${JSON.stringify(item.id)}&&window.LifeUI.visible().mounted`);const start=performance.now();await window.webContents.executeJavaScript(`window.LifeUI.testFill(${JSON.stringify(item.payload)})`);if(await window.webContents.executeJavaScript("document.getElementById('confirm').open"))await window.webContents.executeJavaScript("document.getElementById('confirm-ok').click()");while(!isDeepStrictEqual(controller.life.get(item.id)?.payload,item.payload)){assert.ok(performance.now()-start<1500,'LIFE_LOCAL_SAVE_TOO_SLOW');await delay(15);}durations.push(performance.now()-start);const visible=await window.webContents.executeJavaScript('window.LifeUI.visible()');assert.equal(visible.mounted,true);assert.deepEqual(visible.content,item.payload.content);saved.push(item);}
      await writeFile(join(dirname(configPath),'life-progress.json'),JSON.stringify({phase:'twenty-forms-saved',durations}));await wait("[...document.querySelectorAll('.life-photos img')].every(img=>img.complete&&img.naturalWidth>0)");await present();await writeFile(join(config.outputPath,'windows-achievements.png'),(await window.webContents.capturePage()).toPNG());
      await show(config.cases[0]);await present();const before=await window.webContents.executeJavaScript('window.LifeUI.sceneState()');
      await window.webContents.executeJavaScript(`(()=>{const c=document.querySelector('.life-scene canvas'),r=c.getBoundingClientRect(),opts={pointerId:7,bubbles:true,clientX:r.left+r.width/2,clientY:r.top+r.height/2};c.dispatchEvent(new PointerEvent('pointerdown',opts));c.dispatchEvent(new PointerEvent('pointermove',{...opts,clientX:opts.clientX+70,clientY:opts.clientY+30}));c.dispatchEvent(new PointerEvent('pointerup',{...opts,clientX:opts.clientX+70,clientY:opts.clientY+30}));c.dispatchEvent(new WheelEvent('wheel',{deltaY:-100,bubbles:true,cancelable:true}));})()`);
      await delay(70);const after=await window.webContents.executeJavaScript('window.LifeUI.sceneState()');assert.notEqual(after.yaw,before.yaw);assert.notEqual(after.pitch,before.pitch);assert(after.zoom>before.zoom);const target=after.points.find(p=>p.id!==config.cases[0].id);assert.ok(target);
      await window.webContents.executeJavaScript(`(()=>{const c=document.querySelector('.life-scene canvas'),r=c.getBoundingClientRect(),p=${JSON.stringify(target)},opts={pointerId:8,bubbles:true,clientX:r.left+p.x*r.width/c.width,clientY:r.top+p.y*r.height/c.height};c.dispatchEvent(new PointerEvent('pointerdown',opts));c.dispatchEvent(new PointerEvent('pointerup',opts));})()`);await wait(`window.LifeUI.visible().id===${JSON.stringify(target.id)}`);await show(config.cases[0]);await present();await writeFile(join(config.outputPath,'windows-life-map.png'),(await window.webContents.capturePage()).toPNG());
      await writeFile(join(dirname(configPath),'life-kill-ready.json'),JSON.stringify({saved,durations,image_id:image.id,actualMountedControls:true,rotationAndZoom:true,hitSelectionId:target.id,photosDecoded:true}));await new Promise(()=>{});return;
    }
    if(config.phase==='life-reopen'){
      for(const item of config.saved)assert.deepEqual(controller.life.get(item.id).payload,item.payload);assert.deepEqual(await attachments.cachedIds([config.image_id]),[config.image_id]);await show(config.saved.at(-1));assert.deepEqual((await window.webContents.executeJavaScript('window.LifeUI.visible()')).content,config.saved.at(-1).payload.content);
      await controller.settings({baseUrl:config.baseUrl});await vault.importFile(config.credentialsPath,config.baseUrl);await controller.sync();const unbound=attachments.snapshot().find(f=>f.id===config.image_id&&f.server_scope===null);if(unbound)await invoke('attachmentsBind',{id:unbound.local_id});autoSync.start();const start=performance.now();while(config.saved.some(item=>!isDeepStrictEqual(controller.cache.get(item.id)?.content,item.payload.content))){assert.ok(performance.now()-start<20000,'LIFE_REOPEN_SYNC_TIMEOUT');await delay(40);}
      const goal=config.saved.find(r=>r.payload.type==='achievement'&&r.payload.content.kind==='goal'&&!r.payload.content.achieved);await show(goal);assert.equal(await window.webContents.executeJavaScript("document.getElementById('life-date').disabled"),true);
      const remoteEdit=async(label)=>{const r=controller.cache.get(goal.id),payload={title:r.title,type:r.type,content_version:r.content_version,content:{...r.content,description:label}};const response=await fetch(config.baseUrl+'/v1/records',{method:'POST',headers:{Authorization:'Bearer '+vault.token(config.baseUrl),'Content-Type':'application/json','X-Jingjing-Protocol':'4'},body:JSON.stringify({epoch:controller.cache.epoch,command_id:'race-'+label,entity_id:r.id,base_version:r.version,action:'update',payload})});assert.equal(response.status,200);await controller.sync();await window.webContents.executeJavaScript('refresh()');return payload;};
      await window.webContents.executeJavaScript("document.getElementById('life-achieved').click()");await wait("document.getElementById('confirm').open");let remote=await remoteEdit('remote-during-checkbox-confirm');await window.webContents.executeJavaScript("document.getElementById('confirm-ok').click()");await delay(650);assert.deepEqual(controller.life.get(goal.id).payload,remote);
      const candidate={...remote,content:{...remote.content,kind:'record',achieved:true,date:'2026-12-02'}};await window.webContents.executeJavaScript(`window.LifeUI.testFill(${JSON.stringify(candidate)})`);await wait("document.getElementById('confirm').open");remote=await remoteEdit('remote-during-full-form-confirm');await window.webContents.executeJavaScript("document.getElementById('confirm-ok').click()");await delay(650);assert.deepEqual(controller.life.get(goal.id).payload,remote);
      await window.webContents.executeJavaScript("document.getElementById('life-achieved').click()");await wait("document.getElementById('confirm').open");await window.webContents.executeJavaScript("document.getElementById('confirm-cancel').click()");await delay(100);assert.equal(await window.webContents.executeJavaScript("document.getElementById('life-achieved').checked"),false);assert.equal(controller.life.get(goal.id).payload.content.achieved,false);
      await window.webContents.executeJavaScript("document.getElementById('life-achieved').click();document.getElementById('confirm-ok').click()");await wait("!window.LifeUI.hasPending()&&document.getElementById('life-achieved').checked");assert.equal(controller.life.get(goal.id).payload.content.achieved,true);assert.equal(await window.webContents.executeJavaScript("document.getElementById('life-date').disabled"),false);await controller.sync();
      const branch=config.saved.find(r=>r.id==='life-ui-2');await show(branch);await window.webContents.executeJavaScript("[...document.querySelectorAll('#life-actions button')].find(b=>b.textContent==='核对并归档分支').click()");await wait("!!document.querySelector('.life-branch-dialog[open]')");const previewText=await window.webContents.executeJavaScript("document.querySelector('.life-branch-dialog').textContent");assert(previewText.includes('life-ui-18'));await window.webContents.executeJavaScript("[...document.querySelectorAll('.life-branch-dialog button')].find(b=>b.textContent==='取消').click()");assert.equal(controller.life.get(branch.id).deleted,false);
      await window.webContents.executeJavaScript("[...document.querySelectorAll('#life-actions button')].find(b=>b.textContent==='核对并归档分支').click()");await wait("!!document.querySelector('.life-branch-dialog[open]')");await window.webContents.executeJavaScript("[...document.querySelectorAll('.life-branch-dialog button')].find(b=>b.textContent==='确认归档').click()");await wait("snapshot.life.find(r=>r.id==='life-ui-18').deleted");assert.equal(controller.life.get(branch.id).deleted,true);
      await window.webContents.executeJavaScript("[...document.querySelectorAll('#life-actions button')].find(b=>b.textContent==='核对并恢复原归档分支').click()");await wait("!!document.querySelector('.life-branch-dialog[open]')");await window.webContents.executeJavaScript("[...document.querySelectorAll('.life-branch-dialog button')].find(b=>b.textContent==='确认恢复').click()");await wait("!snapshot.life.find(r=>r.id==='life-ui-18').deleted");assert.equal(controller.life.get(branch.id).deleted,false);
      await window.webContents.executeJavaScript("(()=>{const input=document.querySelector('.life-sidebar input');input.value='知识清单 18';input.dispatchEvent(new Event('input',{bubbles:true}));})()");assert.equal(await window.webContents.executeJavaScript("document.querySelectorAll('.life-list button').length"),1);assert((await window.webContents.executeJavaScript("document.querySelector('.life-list').textContent")).includes('方向 18'));
      await writeFile(join(config.outputPath,'life-reopen.json'),JSON.stringify({ok:true,actualNewProcess:true,records:config.saved.length,allFullContentMatched:true,privatePhotoHashVerified:true,allAutomaticallyUploaded:true,staleCheckboxConfirmationRejected:true,staleFullFormConfirmationRejected:true,goalCancelAndConfirm:true,unachievedDateDisabled:true,branchCompletePreviewCancelArchiveRestore:true,knowledgeSearch:true},null,2));return;
    }
    await controller.settings({baseUrl:config.baseUrl});await vault.importFile(config.credentialsPath,config.baseUrl);await controller.sync();await window.webContents.executeJavaScript('refresh()');await wait('snapshot.life.length>=500');await show({id:'life-0000',payload:{type:'life_node'}});window.show();window.focus();await present();const measurement=await window.webContents.executeJavaScript(`window.LifeUI.benchmark(${config.durationMs??60000})`);await writeFile(join(config.outputPath,'life-performance.json'),JSON.stringify({ok:measurement.nodes===500&&measurement.frames>100&&measurement.p95_ms<=33.3,...measurement,cpu:cpus()[0]?.model,logicalCpus:cpus().length,totalMemoryBytes:totalmem(),actualRafIntervals:true,renderedChildren:101,electron:process.versions.electron,platform:process.platform,arch:process.arch,scope:'500 total records with 8-level path; focused root renders its 101 immediate children, not 500 simultaneous labels'},null,2));assert.equal(measurement.nodes,500);assert.ok(measurement.frames>100,'FRAME_SAMPLE_TOO_SMALL');assert.ok(measurement.p95_ms<=33.3,'LIFE_FRAME_P95_EXCEEDED');await writeFile(join(config.outputPath,'windows-life-500.png'),(await window.webContents.capturePage()).toPNG());return;
  }
  if(config.phase==='rich-editor'){
    const originalPicker=dialog.showOpenDialog;dialog.showOpenDialog=async()=>({canceled:false,filePaths:[config.imagePath]});const image=await invoke('stageImage');dialog.showOpenDialog=originalPicker;assert.equal(image.server_scope,null);assert.ok((await invoke('attachmentImage',{id:image.id})).startsWith('data:image/png;base64,'));assert.equal((await window.webContents.executeJavaScript("window.whale.invoke('externalLink',{url:'javascript:alert(1)'})")).error,'INVALID_LINK');
    await window.webContents.executeJavaScript(`[...document.querySelectorAll('#navigation button')].find(b=>b.textContent.includes('随手记')).click()`);await window.webContents.executeJavaScript('refresh()');
    const saved=[],durations=[];
    for(const [i,item]of config.richCases.entries()){
      await window.webContents.executeJavaScript(`[...document.querySelectorAll('button')].find(b=>b.textContent==='＋ 新建').click()`);
      for(let n=0;n<100&&(!await window.webContents.executeJavaScript("document.getElementById('note-title')?.value===''"));n++)await delay(20);
      const id=controller.snapshot().notes.find(n=>n.title==='')?.id;assert.ok(id);const start=performance.now();
      await window.webContents.executeJavaScript(`window.NotesUI.testFill(${JSON.stringify(item.payload.title)},${JSON.stringify(item.payload.content)})`);
      while(JSON.stringify(controller.notes.get(id).payload)!==JSON.stringify(item.payload)){assert.ok(performance.now()-start<1000,'RICH_UI_SAVE_EXCEEDED_1_SECOND');await delay(15);}
      durations.push(performance.now()-start);const visible=await window.webContents.executeJavaScript('window.NotesUI.visible()');assert.deepEqual(visible.content,item.payload.content);saved.push({id,payload:item.payload});
    }
    const paste=await window.webContents.executeJavaScript(`(()=>{window.__pasteExecution=0;const blocks=window.RichUI.pasteHtml('<p><strong>A</strong><a href="javascript:alert(1)">B</a><script>window.__pasteExecution=99</script><img src="https://evil.invalid/a.png"></p>');return {blocks,executed:window.__pasteExecution};})()`);assert.equal(paste.executed,0);assert.equal(paste.blocks.length,1);assert.equal(paste.blocks[0].runs[1].marks.href,null);assert.equal(paste.blocks[0].runs.map(r=>r.text).join(''),'AB');
    const ordered=await window.webContents.executeJavaScript(`(()=>{const run={text:'item',marks:{bold:false,color:null,font_size:null,href:null}};const preview=window.RichUI.preview({blocks:[0,1,2].map(i=>({id:'ordered'+i,type:'list_item',style:'ordered',indent:0,runs:[run]}))});document.body.append(preview);const text=[...preview.children].map(p=>p.textContent);preview.remove();return text;})()`);assert.deepEqual(ordered,['1. item','2. item','3. item']);
    const selected=saved.at(-1);const pasted=await window.webContents.executeJavaScript(`(()=>{const field=document.getElementById('note-body');field.setSelectionRange(0,field.value.length);const data=new DataTransfer();data.setData('text/plain','粘贴 <script>文字</script>');data.setData('text/html','<b>不应导入此格式</b>');field.dispatchEvent(new ClipboardEvent('paste',{clipboardData:data,bubbles:true,cancelable:true}));return {text:field.value,blocks:window.NotesUI.visible().content.blocks.length};})()`);assert.equal(pasted.text,'粘贴 <script>文字</script>');assert.equal(pasted.blocks,selected.payload.content.blocks.length);await window.webContents.executeJavaScript(`window.NotesUI.testFill(${JSON.stringify(selected.payload.title)},${JSON.stringify(selected.payload.content)});window.NotesUI.flush()`);
    const colorCheck=await window.webContents.executeJavaScript(`(()=>{const color=document.querySelector('[aria-label="文字颜色 #RRGGBB"]'),field=document.getElementById('note-body');color.value='#';color.dispatchEvent(new Event('input'));field.value+='附加';field.dispatchEvent(new Event('input'));return window.NotesUI.visible();})()`);
    for(let n=0;n<100&&JSON.stringify(controller.notes.get(selected.id).payload.content)!==JSON.stringify(colorCheck.content);n++)await delay(15);assert.deepEqual(controller.notes.get(selected.id).payload.content,colorCheck.content);
    await window.webContents.executeJavaScript(`window.NotesUI.testFill(${JSON.stringify(selected.payload.title)},${JSON.stringify(selected.payload.content)});window.NotesUI.flush()`);
    await window.webContents.executeJavaScript(`[...document.querySelectorAll('button')].find(b=>b.textContent==='查看排版').click()`);await delay(300);assert.equal(await window.webContents.executeJavaScript("[...document.querySelectorAll('dialog .rich-preview img')].every(img=>img.complete&&img.naturalWidth>0)"),true,'PREVIEW_IMAGE_NOT_RENDERED');await writeFile(join(config.outputPath,'windows-rich-preview.png'),(await window.webContents.capturePage()).toPNG());await window.webContents.executeJavaScript(`[...document.querySelectorAll('button')].find(b=>b.textContent==='关闭预览').click()`);await delay(150);
    await writeFile(join(config.outputPath,'windows-rich-editor.png'),(await window.webContents.capturePage()).toPNG());
    await writeFile(join(dirname(configPath),'rich-kill-ready.json'),JSON.stringify({saved,image_id:image.id,durations,actualControls:true,htmlSanitized:true,invalidFormatDoesNotBlockText:true,orderedListNumbering:true,plainPasteInSelection:true}));await new Promise(()=>{});return;
  }
  if(config.phase==='rich-reopen'){
    for(const item of config.saved)assert.deepEqual(controller.notes.get(item.id).payload,item.payload);assert.deepEqual(await attachments.cachedIds([config.image_id]),[config.image_id]);
    await window.webContents.executeJavaScript(`[...document.querySelectorAll('#navigation button')].find(b=>b.textContent.includes('随手记')).click()`);await window.webContents.executeJavaScript('refresh()');await window.webContents.executeJavaScript(`window.NotesUI.select(${JSON.stringify(config.saved[0].id)})`);assert.deepEqual((await window.webContents.executeJavaScript('window.NotesUI.visible()')).content,config.saved[0].payload.content);
    await controller.settings({baseUrl:config.baseUrl});await vault.importFile(config.credentialsPath,config.baseUrl);await controller.sync();
    const file=attachments.snapshot().find(f=>f.id===config.image_id&&f.server_scope===null);await invoke('attachmentsBind',{id:file.local_id});autoSync.start();
    const start=performance.now();while(controller.snapshot().notes.some(n=>n.status!=='synced')||config.saved.some(item=>JSON.stringify(controller.cache.get(item.id)?.content)!==JSON.stringify(item.payload.content))){assert.ok(performance.now()-start<10000,'RICH_REOPEN_SYNC_TIMEOUT');await delay(30);}
    for(const item of config.saved)assert.deepEqual(controller.cache.get(item.id).content,item.payload.content);
    const source=config.saved[0].id,target=config.saved[1].id;await invoke('saveRelation',{source_id:source,target:{kind:'record',id:target}});const edge=controller.snapshot().records.find(r=>r.type==='relation');assert.ok(edge);await invoke('deleteRelation',{id:edge.id});await invoke('deleteNote',{id:source});
    const deletedAt=performance.now();while(!controller.cache.get(source)?.deleted||controller.snapshot().records.some(r=>r.id===edge.id&&!r.deleted)){assert.ok(performance.now()-deletedAt<10000);await delay(30);}await invoke('restoreNote',{id:source,base_version:controller.cache.get(source).version});assert.equal(controller.notes.get(source).deleted,false);assert.deepEqual(controller.notes.get(source).payload.content,config.saved[0].payload.content);
    await writeFile(join(config.outputPath,'rich-reopen.json'),JSON.stringify({ok:true,actualElectronReopen:true,twentyFullContentsMatched:true,offlineImageVerified:true,explicitFirstBinding:true,allTwentyUploadedAutomatically:true,newPreloadActionsVerified:true,relationCreateUnlinkActualIPC:true,originalNoteRestoreActualIPC:true}));await autoSync.stop();return;
  }
  if (config.phase === 'notes-crash-reopen') {
    const actual=controller.snapshot().notes.map(({id,title,text})=>({id,title,text})).sort((a,b)=>a.id.localeCompare(b.id));
    assert.deepEqual(actual,config.killedNotes.slice().sort((a,b)=>a.id.localeCompare(b.id))); assert.equal(actual.length,20);
    await writeFile(join(config.outputPath,'forced-termination-reopen.json'),JSON.stringify({ok:true,realElectronReopened:true,notes:actual.length,allSavedTextMatched:true,recoveredProcessLock:true},null,2));return;
  }
  if (['notes-editor','notes-kill'].includes(config.phase)) {
    assert.equal(controller.snapshot().credentials.configured, false);
    await window.webContents.executeJavaScript(`[...document.querySelectorAll('#navigation button')].find(b => b.textContent.includes('随手记')).click()`);
    await waitRendered("document.getElementById('page-title').textContent==='随手记'&&[...document.querySelectorAll('button')].some(b=>b.textContent==='＋ 新建')");
    await window.webContents.executeJavaScript(`[...document.querySelectorAll('button')].find(b => b.textContent === '＋ 新建').click()`);
    for (let i = 0; i < 60 && !await window.webContents.executeJavaScript("Boolean(document.getElementById('note-body'))"); i++) await delay(25);
    const start = performance.now();
    await window.webContents.executeJavaScript(`document.getElementById('note-title').value='尚未配对也能写';document.getElementById('note-title').dispatchEvent(new Event('input'));document.getElementById('note-body').value='本机草稿第一行\\n中文与 emoji 🐋';document.getElementById('note-body').dispatchEvent(new Event('input'));`);
    while (!controller.snapshot().notes.some(n => n.text.includes('本机草稿第一行'))) { assert.ok(performance.now() - start < 1000, 'DEBOUNCE_EXCEEDED_1_SECOND'); await delay(20); }
    const persistedMs = performance.now() - start;
    const persistedTimes = [persistedMs];
    for (let index = 1; index < 20; index++) {
      await window.webContents.executeJavaScript(`[...document.querySelectorAll('button')].find(b=>b.textContent==='＋ 新建').click();`);
      while (controller.snapshot().notes.length !== index + 1 || await window.webContents.executeJavaScript("document.getElementById('note-title')?.value !== ''")) await delay(15);
      const began = performance.now(), title = `未配对灵感 ${index}`, text = `第 ${index} 条本机正文，离线也能持续写。`;
      await window.webContents.executeJavaScript(`document.getElementById('note-title').value=${JSON.stringify(title)};document.getElementById('note-title').dispatchEvent(new Event('input'));document.getElementById('note-body').value=${JSON.stringify(text)};document.getElementById('note-body').dispatchEvent(new Event('input'));`);
      while (!controller.snapshot().notes.some(n=>n.title===title && n.text===text)) { assert.ok(performance.now()-began<1000,'DEBOUNCE_EXCEEDED_1_SECOND'); await delay(15); }
      persistedTimes.push(performance.now()-began);
    }
    const editedId = controller.snapshot().notes[0].id;
    if(config.phase==='notes-kill'){
      await writeFile(join(dirname(configPath),'kill-ready.json'),JSON.stringify({notes:controller.snapshot().notes.map(({id,title,text})=>({id,title,text})),persistedTimes}));
      await new Promise(()=>{});return;
    }
    await window.webContents.executeJavaScript(`document.getElementById('note-body').value='切页前最后一笔';document.getElementById('note-body').dispatchEvent(new Event('input'));[...document.querySelectorAll('#navigation button')].find(b=>b.textContent.includes('首页')).click();`);
    for (let i = 0; i < 60 && controller.snapshot().notes[0].text !== '切页前最后一笔'; i++) await delay(20);
    assert.equal(controller.snapshot().notes[0].text, '切页前最后一笔');
    await window.webContents.executeJavaScript(`[...document.querySelectorAll('#navigation button')].find(b=>b.textContent.includes('随手记')).click();`);
    await delay(100); await writeFile(join(config.outputPath, 'windows-notes.png'), (await window.webContents.capturePage()).toPNG());
    assert.equal(await window.webContents.executeJavaScript("document.getElementById('note-body').value"),'切页前最后一笔');
    await writeFile(join(config.outputPath, 'notes-editor.json'), JSON.stringify({ ok: true, actualRendererInputs: true, unpaired: true, noteCount:20, debouncePersistedMs:persistedTimes, maxPersistedMs:Math.max(...persistedTimes), navigationFlushed:true, returnedEditorPreserved:true, noteId:editedId },null,2));
    await window.webContents.executeJavaScript(`document.getElementById('note-body').value='正常退出前未等防抖的文字';document.getElementById('note-body').dispatchEvent(new Event('input'));`);
    return;
  }
  if (config.phase === 'notes-reopen') {
    const note = () => controller.snapshot().notes.find(row=>row.id===config.noteId);
    assert.equal(controller.snapshot().notes.length,20);
    assert.equal(controller.snapshot().credentials.configured, false); assert.equal(note().text, '正常退出前未等防抖的文字');
    await controller.settings({ baseUrl: config.baseUrl }); await vault.importFile(config.credentialsPath, config.baseUrl); autoSync.start();
    const start = performance.now();
    while (controller.snapshot().notes.some(row=>row.status!=='synced')) { assert.ok(performance.now() - start < 5000); await delay(30); }
    await window.webContents.executeJavaScript(`[...document.querySelectorAll('#navigation button')].find(b=>b.textContent.includes('随手记')).click();`);
    await window.webContents.executeJavaScript(`window.NotesUI.select(${JSON.stringify(config.noteId)})`);
    await delay(100);
    await window.webContents.executeJavaScript(`document.getElementById('note-body').value='关闭到托盘前的文字';document.getElementById('note-body').dispatchEvent(new Event('input'));`);
    window.close();
    for(let i=0;i<100&&(window.isVisible()||note().text!=='关闭到托盘前的文字');i++) await delay(20);
    assert.equal(window.isVisible(),false); assert.equal(note().text,'关闭到托盘前的文字');
    const trayStart=performance.now();while(note().status!=='synced'){assert.ok(performance.now()-trayStart<5000);await delay(30);}window.show();await delay(100);
    let release, entered; const gate = new Promise(resolve => release = resolve), started = new Promise(resolve => entered = resolve); const realFetch = controller.fetcher;
    controller.fetcher = async (...args) => { const response = await realFetch(...args); if (String(args[0]).endsWith('/v1/sync/push')) { entered(); await gate; } return response; };
    await window.webContents.executeJavaScript(`(async()=>{document.getElementById('note-body').value='正在发送的版本';document.getElementById('note-body').dispatchEvent(new Event('input')); await window.NotesUI.flush();})()`);
    await started;
    for (let i = 0; i < 10; i++) {
      await window.webContents.executeJavaScript(`(async()=>{document.getElementById('note-body').value=${JSON.stringify('回执等待中继续写 ')}+${i};document.getElementById('note-body').dispatchEvent(new Event('input'));await window.NotesUI.flush();})()`);
    }
    assert.equal(note().text, '回执等待中继续写 9'); release(); controller.fetcher = realFetch;
    const finish = performance.now(); while (note().status !== 'synced') { assert.ok(performance.now() - finish < 5000); await delay(30); }
    assert.equal(note().text, '回执等待中继续写 9');
    await delay(200); await writeFile(join(config.outputPath, 'windows-notes-synced.png'), (await window.webContents.capturePage()).toPNG());
    await writeFile(join(config.outputPath, 'notes-reopen.json'), JSON.stringify({ ok: true, normalExitFlushed: true, offlineReopen: true, reopenedUnpairedNotes:20, pairedUploadAutomatic: true, trayCloseFlushed:true, automaticSyncWhileInTray:true, actualRendererTenEditsDuringDelayedAck: true, lastTextPreserved: true, schema: controller.local.migrationInfo().schema }, null, 2));
    await autoSync.stop(); return;
  }
  if (config.phase === 'cross') {
    const { AtomicJsonStorage } = await import('../shared.mjs');
    await controller.settings({ baseUrl: config.baseUrl }); await vault.importFile(config.credentialsPath, config.baseUrl);
    autoSync.start(); await controller.sync();chatAutoSync.start();await controller.syncChat();agentAutoSync.start();await controller.syncAgent();memoryAutoSync.start();await controller.syncMemory();
    const response = new AtomicJsonStorage(join(config.bridgeDir, 'response.json')); let previous = null, visibleId = null;
    await response.save({ request_id: null, ok: true, ready: true, notes: controller.snapshot().notes });
    const waitRenderer=async(expression)=>{const deadline=performance.now()+5000;while(!await window.webContents.executeJavaScript(expression)){if(performance.now()>deadline)throw Error('RICH_EDITOR_NOT_READY');await delay(15);}};
    const showNote=async(id)=>{
      // Native notifications may supersede select()'s snapshot generation. Wait
      // for the actual mounted editor, never assume a resolved refresh painted.
      await waitRenderer(`Boolean(snapshot?.notes?.some(n=>n.id===${JSON.stringify(id)}))`);
      await window.webContents.executeJavaScript(`document.getElementById('page-title').textContent==='随手记'||[...document.querySelectorAll('#navigation button')].find(b=>b.textContent.includes('随手记')).click()`);
      await waitRenderer(`document.getElementById('page-title').textContent==='随手记'`);
      await window.webContents.executeJavaScript(`window.NotesUI.select(${JSON.stringify(id)})`);
      await waitRenderer(`Boolean(document.getElementById('note-title')?.isConnected)&&window.NotesUI.visible().id===${JSON.stringify(id)}`);
      visibleId=id;
    };

    let visibleLifeId=null;
    const showLife=async(id,type,create=false,kind='goal')=>{
      const page=type==='life_node'?'人生地图':'我的成就';
      await window.webContents.executeJavaScript(`document.getElementById('page-title').textContent===${JSON.stringify(page)}||[...document.querySelectorAll('#navigation button')].find(b=>b.textContent.includes(${JSON.stringify(page)})).click()`);
      await waitRenderer(`document.getElementById('page-title').textContent===${JSON.stringify(page)}`);
      if(create)await window.webContents.executeJavaScript(`window.LifeUI.create(${JSON.stringify(type)},${JSON.stringify(kind)},${JSON.stringify(id)})`);
      else{await waitRenderer(`Boolean(snapshot?.life?.some(r=>r.id===${JSON.stringify(id)}))`);await window.webContents.executeJavaScript(`window.LifeUI.select(${JSON.stringify(id)})`);}
      await waitRenderer(`window.LifeUI.visible().id===${JSON.stringify(id)}&&window.LifeUI.visible().mounted`);visibleLifeId=id;
    };

    let visibleBillId=null;
    const showBill=async(id,type,create=false)=>{
      await window.webContents.executeJavaScript(`document.getElementById('page-title').textContent==='账单'||[...document.querySelectorAll('#navigation button')].find(b=>b.textContent.includes('账单')).click()`);
      await waitRenderer("document.getElementById('page-title').textContent==='账单'");
      if(create)await window.webContents.executeJavaScript(`window.BillsUI.create(${JSON.stringify(type)},${JSON.stringify(id)})`);
      else{await waitRenderer(`Boolean(snapshot?.bills?.some(r=>r.id===${JSON.stringify(id)}))`);await window.webContents.executeJavaScript(`window.BillsUI.select(${JSON.stringify(id)})`);}
      await waitRenderer(`window.BillsUI.visible().id===${JSON.stringify(id)}&&window.BillsUI.visible().mounted`);visibleBillId=id;
    };

    for (;;) {
      let request;
      try { request = JSON.parse(await readFile(join(config.bridgeDir, 'request.json'), 'utf8')); } catch { await delay(100); continue; }
      if (typeof request.id !== 'string' || request.id === previous) { await delay(100); continue; }
      previous = request.id;
      try {
        const timings={received_at:Date.now()};
        let note_id = request.note_id; const record_id=request.record_id;
        let attachment_id,chat_sent=null;request.memory_id??=request.item_id??request.payload?.id;request.skill_id??=request.payload?.id;request.task_id??=request.payload?.id;
        if(['voice-open','voice-start','voice-stop','voice-cancel','read-voice-status','voice-edit','voice-apply','voice-refresh','voice-continue','voice-rebase','send-chat-draft'].includes(request.action)){
          if(request.action==='voice-open'){
            await window.webContents.executeJavaScript('window.VoiceUI.leave()');
            await window.webContents.executeJavaScript("document.getElementById('page-title').textContent==='新对话'||[...document.querySelectorAll('#navigation button')].find(b=>b.textContent.includes('新对话')).click()");await waitRenderer('window.ChatUI.visible().mounted');
            if(request.conversation_id)await window.webContents.executeJavaScript(`window.ChatUI.select(${JSON.stringify(request.conversation_id)})`);else await window.webContents.executeJavaScript('window.ChatUI.newChat()');
            await window.webContents.executeJavaScript(`(()=>{const text=document.querySelector('[aria-label="聊天消息"]'),provider=document.querySelector('[aria-label="服务器模型"]');text.value=${JSON.stringify(request.initial_text??'')};provider.value=${JSON.stringify(request.provider_id??'fixture')};text.dispatchEvent(new Event('input',{bubbles:true}));provider.dispatchEvent(new Event('change',{bubbles:true}));})()`);await window.webContents.executeJavaScript('window.ChatUI.flush()');
            await window.webContents.executeJavaScript("[...document.querySelectorAll('.chat-composer button')].find(b=>b.textContent==='语音输入').click()");await waitRenderer('window.VoiceUI.visible().mounted');await waitRenderer(`document.querySelector('[aria-label="语音识别服务"]').options.length>1`);
            await window.webContents.executeJavaScript(`(()=>{const provider=document.querySelector('[aria-label="语音识别服务"]');provider.value=${JSON.stringify(request.asr_provider_id??'asr-fixture')};provider.dispatchEvent(new Event('change',{bubbles:true}));})()`);
          }else if(request.action==='voice-edit'){
            await window.webContents.executeJavaScript(`(()=>{const input=document.querySelector('[aria-label="完整转写，可编辑"]');if(!input||input.disabled)throw Error('VOICE_EDITOR_DISABLED');input.value=${JSON.stringify(request.text)};input.dispatchEvent(new Event('input',{bubbles:true}));})()`);await waitRenderer('window.VoiceUI.visible().editor_saved');
          }else if(request.action==='send-chat-draft'){
            await window.webContents.executeJavaScript('window.VoiceUI.leave()');const prior=new Set(controller.snapshot().chat.requests.map(r=>r.request_id));await window.webContents.executeJavaScript("[...document.querySelectorAll('.chat-composer button')].find(b=>b.textContent==='发送').click()");const deadline=performance.now()+5000;while(!(chat_sent=controller.snapshot().chat.requests.find(r=>r.kind==='send'&&!prior.has(r.request_id)))){if(performance.now()>deadline)throw Error('CHAT_SEND_TIMEOUT');await delay(15);}chat_sent={...chat_sent.body,conversation_id:chat_sent.conversation_id};
          }else if(request.action!=='read-voice-status'){
            const action=request.action.slice(6);await window.webContents.executeJavaScript(`(()=>{const b=document.querySelector('[data-voice-action="${action}"]');if(!b||b.disabled)throw Error('VOICE_BUTTON_DISABLED');b.click();})()`);
          }
        } else if(['read-memory-status','open-memory','edit-memory' ,'delete-memory','confirm-memory-change','cancel-memory-change','set-memory-paused','set-memory-auto-extract','set-memory-retrieval','toggle-memory-skill','backfill-memory','retry-memory-job','retry-memory-request'].includes(request.action)){
          await window.webContents.executeJavaScript('openMemory()');await waitRenderer('window.MemoryUI.visible().mounted');
          const clickMemory=async(selector,text)=>window.webContents.executeJavaScript(`(()=>{const b=[...document.querySelectorAll(${JSON.stringify(selector)})].find(x=>${text===undefined?'true':`x.textContent===${JSON.stringify(text)}`});if(!b||b.disabled)throw Error('MEMORY_CONTROL_UNAVAILABLE');b.click();})()`);
          if(['read-memory-status','open-memory','edit-memory','delete-memory'].includes(request.action)||request.query!==undefined){await clickMemory('[data-memory-tab=memories]');await window.webContents.executeJavaScript(`(()=>{const input=document.querySelector('[aria-label="搜索记忆"]'),filter=document.querySelector('[aria-label="记忆状态"]');input.value=${JSON.stringify(request.query??'')};input.dispatchEvent(new Event('input',{bubbles:true}));filter.value='all';filter.dispatchEvent(new Event('change',{bubbles:true}));})()`);}
          if(['open-memory','edit-memory','delete-memory'].includes(request.action)){await waitRenderer(`Boolean(document.querySelector('[data-memory-id="${request.memory_id}"]'))`);await clickMemory(`[data-memory-id="${request.memory_id}"]`);await waitRenderer(`window.MemoryUI.visible().detail?.entity.id===${JSON.stringify(request.memory_id)}`);await window.webContents.executeJavaScript("(()=>{for(const s of document.querySelectorAll('.memory-detail .memory-source details > summary'))if(s.textContent==='查看完整原始消息'&&!s.parentElement.open)s.click();})()");await waitRenderer("[...document.querySelectorAll('.memory-detail .memory-source details')].filter(d=>d.querySelector('summary').textContent==='查看完整原始消息').every(d=>d.open&&d.querySelector('pre').getClientRects().length>0)");}
          if(request.action==='edit-memory'){await window.webContents.executeJavaScript("[...document.querySelectorAll('.memory-detail button')].find(b=>b.textContent==='纠错'||b.textContent==='纠正并恢复这条记忆').click()");await waitRenderer('Boolean(window.MemoryUI.visible().editor)');await window.webContents.executeJavaScript(`(()=>{const input=document.querySelector('[aria-label="更正后的记忆"]');input.value=${JSON.stringify(request.value)};input.dispatchEvent(new Event('input',{bubbles:true}));})()`);await clickMemory('[data-memory-prepare=correct]');await waitRenderer('Boolean(window.MemoryUI.visible().review?.mounted)');}
          if(request.action==='delete-memory'){await clickMemory('.memory-detail button','删除这条记忆');await waitRenderer('Boolean(window.MemoryUI.visible().review?.mounted)');}
          if(request.action==='confirm-memory-change'){const before=await window.webContents.executeJavaScript('window.MemoryUI.visible().last_request_id');await clickMemory('[data-memory-confirm]');await waitRenderer(`window.MemoryUI.visible().last_request_id&&window.MemoryUI.visible().last_request_id!==${JSON.stringify(before)}`);}
          if(request.action==='cancel-memory-change')await clickMemory('[data-memory-cancel]');
          if(request.action==='toggle-memory-skill'){await clickMemory('[data-memory-tab=skills]');const current=controller.snapshot().memory.skills.find(s=>s.id===request.skill_id);if(!current||current.enabled===request.enabled)throw Error('MEMORY_SKILL_ALREADY_SET');await clickMemory(`[data-skill-toggle="${request.skill_id}"]`);await waitRenderer('Boolean(window.MemoryUI.visible().review?.mounted)');}
          if(['set-memory-paused','set-memory-auto-extract','set-memory-retrieval','backfill-memory','retry-memory-job'].includes(request.action)){await clickMemory('[data-memory-tab=tasks]');if(request.action.startsWith('set-memory-')){const key=request.action==='set-memory-paused'?'paused':request.action==='set-memory-auto-extract'?'auto_extract':'retrieval_enabled',desired=key==='paused'?request.paused:request.enabled;if(controller.snapshot().memory.settings[key]===desired)throw Error('MEMORY_SETTING_ALREADY_SET');await clickMemory(`[data-memory-setting=${key}]`);}else if(request.action==='backfill-memory')await clickMemory('[data-memory-backfill]');else await clickMemory(`[data-memory-retry="${request.task_id}"]`);await waitRenderer('Boolean(window.MemoryUI.visible().review?.mounted)');}
          if(request.action==='retry-memory-request')await clickMemory(`[data-request-id="${request.owner_request_id}"] button`);
        } else if(['read-agent-status','review-agent-proposal','confirm-agent-proposal','cancel-agent-proposal','undo-agent-proposal'].includes(request.action)){
          const target=request.conversation_id??controller.snapshot().agent.proposals.find(p=>p.id===request.proposal_id)?.conversation_id;
          await window.webContents.executeJavaScript("document.getElementById('page-title').textContent==='新对话'||[...document.querySelectorAll('#navigation button')].find(b=>b.textContent.includes('新对话')).click()");await waitRenderer('window.ChatUI.visible().mounted');if(target)await window.webContents.executeJavaScript(`window.ChatUI.select(${JSON.stringify(target)})`);
          if(request.action!=='read-agent-status'){
            if(request.action==='undo-agent-proposal')await window.webContents.executeJavaScript(`window.AgentUI.review(${JSON.stringify(request.proposal_id)},{kind:'undo'})`);
            else if(!await window.webContents.executeJavaScript(`window.AgentUI.visible().agent_review?.proposal.id===${JSON.stringify(request.proposal_id)}`))await window.webContents.executeJavaScript(`window.AgentUI.review(${JSON.stringify(request.proposal_id)})`);
            await waitRenderer(`window.AgentUI.visible().agent_review?.proposal.id===${JSON.stringify(request.proposal_id)}`);await window.webContents.executeJavaScript("(()=>{for(const s of document.querySelectorAll('.agent-review .agent-source summary'))if(s.textContent==='查看实际来源全文'&&!s.parentElement.open)s.click();})()");
            if(request.action!=='review-agent-proposal'){const decision=request.action==='confirm-agent-proposal'?'confirm':request.action==='cancel-agent-proposal'?'cancel':'undo',before=await window.webContents.executeJavaScript('window.AgentUI.visible().last_request_id');await window.webContents.executeJavaScript(`(()=>{const b=document.querySelector('.agent-review [data-agent-decision=${decision}]');if(!b||b.disabled)throw Error('AGENT_DECISION_DISABLED');b.click();})()`);await waitRenderer(`window.AgentUI.visible().last_request_id&&window.AgentUI.visible().last_request_id!==${JSON.stringify(before)}`);}
          }
        } else if(['write-chat-message','write-chat-draft','read-chat-status','cancel-chat-run','retry-chat-run'].includes(request.action)){
          await window.webContents.executeJavaScript("document.getElementById('page-title').textContent==='新对话'||[...document.querySelectorAll('#navigation button')].find(b=>b.textContent.includes('新对话')).click()");
          await waitRenderer("document.getElementById('page-title').textContent==='新对话'&&window.ChatUI.visible().mounted");
          if(request.conversation_id){await waitRenderer(`snapshot.chat.conversations.some(c=>c.id===${JSON.stringify(request.conversation_id)})||snapshot.chat.drafts.some(d=>d.conversation_id===${JSON.stringify(request.conversation_id)})`);await window.webContents.executeJavaScript(`window.ChatUI.select(${JSON.stringify(request.conversation_id)})`);}
          else if(request.action.startsWith('write-chat'))await window.webContents.executeJavaScript('window.ChatUI.newChat()');
          if(request.action.startsWith('write-chat')){
            timings.editor_mounted_at=Date.now();await window.webContents.executeJavaScript(`(()=>{const text=document.querySelector('[aria-label="聊天消息"]'),title=document.querySelector('[aria-label="对话标题"]'),provider=document.querySelector('[aria-label="服务器模型"]');text.value=${JSON.stringify(request.text)};title.value=${JSON.stringify(request.title??'跨端对话')};provider.value=${JSON.stringify(request.provider_id??'fixture')};for(const element of [text,title,provider])element.dispatchEvent(new Event(element===provider?'change':'input',{bubbles:true}));})()`);timings.input_dispatched_at=Date.now();
            for(const attachment of request.attachments??[]){const filename=attachments.snapshot().find(f=>f.id===attachment&&f.server_scope===controller.meta.settings.baseUrl&&f.epoch===controller.cache.epoch)?.filename;if(!filename)throw Error('CHAT_TEST_ATTACHMENT_NOT_LOCAL');await window.webContents.executeJavaScript("[...document.querySelectorAll('.chat-composer button')].find(b=>b.textContent==='选择已有附件').click()");await window.webContents.executeJavaScript(`[...document.querySelectorAll('.chat-file-dialog[open] button')].find(b=>b.textContent===${JSON.stringify(filename)}).click()`);}
            await waitRenderer('!window.ChatUI.hasPending()');timings.local_saved_at=Date.now();
            if(request.action==='write-chat-message'){const prior=new Set(controller.snapshot().chat.requests.map(r=>r.request_id));await window.webContents.executeJavaScript("[...document.querySelectorAll('.chat-composer button')].find(b=>b.textContent==='发送').click()");const start=performance.now();while(!(chat_sent=controller.snapshot().chat.requests.find(r=>r.kind==='send'&&!prior.has(r.request_id)))){if(performance.now()-start>5000)throw Error('CHAT_SEND_TIMEOUT');await delay(15);}chat_sent={...chat_sent.body,conversation_id:chat_sent.conversation_id};}
          }
          if(request.action==='cancel-chat-run')await invoke('chatAction',{kind:'cancel',run_id:request.run_id});
          if(request.action==='retry-chat-run')await invoke('chatAction',{kind:'retry',run_id:request.run_id,provider_id:request.provider_id??'fixture'});
        } else if(request.action==='stage-cross-file'){
          const temporary=join(config.bridgeDir,'staged-'+request.id);await writeFile(temporary,Buffer.from(request.base64,'base64'));const file=await attachments.stageFile(temporary);attachment_id=file.id;controller.onLocalChange?.();
        } else if(request.action==='write-bill-record'){
          const exists=controller.snapshot().bills.some(r=>r.id===record_id);await showBill(record_id,request.payload.type,!exists);timings.editor_mounted_at=Date.now();
          await window.webContents.executeJavaScript(`window.BillsUI.fill(${JSON.stringify(request.payload)})`);timings.input_dispatched_at=Date.now();
          const started=performance.now();while(await window.webContents.executeJavaScript('window.BillsUI.hasPending()')||!isDeepStrictEqual(controller.bills.get(record_id)?.payload,request.payload)){if(performance.now()-started>5000)throw Error('BILL_SOURCE_SAVE_TIMEOUT');await delay(15);}timings.local_saved_at=Date.now();
        } else if(request.action==='write-life-record'){
          const exists=controller.snapshot().life.some(r=>r.id===record_id);
          await showLife(record_id,request.payload.type,!exists,request.payload.content.kind??'goal');
          await window.webContents.executeJavaScript(`window.LifeUI.testFill(${JSON.stringify(request.payload)})`);
          if(await window.webContents.executeJavaScript("document.getElementById('confirm').open"))await window.webContents.executeJavaScript("document.getElementById('confirm-ok').click()");
          const started=performance.now();while(await window.webContents.executeJavaScript('window.LifeUI.hasPending()')||!isDeepStrictEqual(controller.life.get(record_id)?.payload,request.payload)){if(performance.now()-started>5000)throw Error('LIFE_SOURCE_SAVE_TIMEOUT');await delay(15);}
        } else if (request.action === 'write-note') note_id = controller.saveNote({ id: note_id, title: request.title, text: request.text }).id;
        else if(request.action==='write-rich-note'){
          if(!note_id||!controller.snapshot().notes.some(n=>n.id===note_id))note_id=controller.saveNote({...(note_id?{id:note_id}:{}),title:'',text:''}).id;
          await showNote(note_id);await window.webContents.executeJavaScript(`window.NotesUI.testFill(${JSON.stringify(request.title)},${JSON.stringify(request.content)})`);
          const started=performance.now();while(await window.webContents.executeJavaScript('window.NotesUI.hasPending()')||controller.notes.get(note_id)?.payload.title!==request.title||!isDeepStrictEqual(controller.notes.get(note_id)?.payload.content,request.content)){if(performance.now()-started>5000)throw Error('RICH_SOURCE_SAVE_TIMEOUT');await delay(15);}
        } else if (request.action === 'delete-note') controller.deleteNote({ id: note_id });
        else if (!['read-status','read-life-status','read-bill-status','capture','quit'].includes(request.action)) throw Error('UNKNOWN_BRIDGE_ACTION');
        let visible=null;if(request.action.startsWith('voice-')||request.action==='read-voice-status'||request.action==='send-chat-draft'){visible=await window.webContents.executeJavaScript('window.VoiceUI.visible()');timings.target_visible_checked_at=Date.now();}if(request.action.includes('memory')){visible=await window.webContents.executeJavaScript('window.MemoryUI.visible()');timings.target_visible_checked_at=Date.now();}if(request.action.includes('agent')){visible={...await window.webContents.executeJavaScript('window.ChatUI.visible()'),...await window.webContents.executeJavaScript('window.AgentUI.visible()')};timings.target_visible_checked_at=Date.now();}if(request.action.includes('chat')){visible=await window.webContents.executeJavaScript('window.ChatUI.visible()');timings.target_visible_checked_at=Date.now();}
        if(['read-status','write-rich-note'].includes(request.action) && note_id && controller.snapshot().notes.some(row=>row.id===note_id&&!row.deleted&&row.editable)){
          if(visibleId!==note_id)await showNote(note_id);
          visible=await window.webContents.executeJavaScript('window.NotesUI.visible()');
        }
        if(['write-life-record','read-life-status'].includes(request.action)&&record_id){const row=controller.snapshot().life.find(r=>r.id===record_id&&!r.deleted);if(row){if(visibleLifeId!==record_id)await showLife(record_id,row.type);visible=await window.webContents.executeJavaScript('window.LifeUI.visible()');}}
        if(['write-bill-record','read-bill-status'].includes(request.action)&&record_id){const row=controller.snapshot().bills.find(r=>r.id===record_id&&!r.deleted);if(row){if(visibleBillId!==record_id)await showBill(record_id,row.type);visible=await window.webContents.executeJavaScript('window.BillsUI.visible()');timings.target_visible_checked_at=Date.now();}}
        const lifeIds=controller.snapshot().life.filter(r=>r.id===record_id).flatMap(r=>(r.content.photos??[]).map(p=>p.attachment_id));
        const ids=controller.snapshot().notes.filter(n=>n.id===note_id).flatMap(n=>n.content.blocks.filter(b=>b.type==='image').map(b=>b.attachment_id));
        if(['quit','capture'].includes(request.action)){window.setAlwaysOnTop(true);window.show();window.focus();window.moveTop();await Promise.race([window.webContents.executeJavaScript('new Promise(r=>requestAnimationFrame(()=>requestAnimationFrame(r)))'),delay(5000).then(()=>{throw Error('CROSS_FRAME_PRESENTATION_TIMEOUT');})]);await delay(100);await writeFile(join(config.outputPath,'windows-cross.png'),(await window.webContents.capturePage()).toPNG());}
        const voiceVisible=await window.webContents.executeJavaScript('window.VoiceUI?.visible()??null');
        await response.save({ request_id: request.id, ok: true, note_id, record_id, attachment_id, records:request.action.includes('bill')?controller.snapshot().bills:controller.snapshot().life, bills:controller.snapshot().bills, timings, notes: controller.snapshot().notes, visible,cached_attachment_ids:await attachments.cachedIds([...ids,...lifeIds,...controller.snapshot().chat.messages.filter(m=>!request.conversation_id||m.conversation_id===request.conversation_id).flatMap(m=>m.attachments)]), chat:controller.snapshot().chat,chat_sent,voice:(()=>{const v=controller.snapshot().voice,id=voiceVisible?.item_id,local=v.tasks.find(t=>t.id===id)??null;return {...v,local:local?{...local,task_id:local.id,status:local.local_status}:null,task:local?.task??null,visible:voiceVisible,synthetic_audio:Boolean(config.fakeAudioPath),draft:controller.snapshot().chat.drafts.find(d=>d.conversation_id===(local?.target_draft.conversation_id??voiceVisible?.conversation_id))??null};})(),memory:(()=>{const m=controller.snapshot().memory;return{scope:controller.meta.settings.baseUrl,epoch:m.epoch,device_id:m.device_id,cursor:m.cursor,memory:m.memories,task:m.tasks,suppression:m.suppressions,settings:m.settings?[m.settings]:[],persona:m.persona?[m.persona]:[],skill:m.skills,requests:m.requests,status:m.status,history_changed:m.history_changed};})(),memory_request_id:request.action.includes('memory')?visible?.last_request_id:null,requests:controller.snapshot().memory.requests,agent:controller.snapshot().agent,bill_imports:controller.billImports.agentRows(controller.snapshot().agent.proposals.filter(p=>!request.conversation_id||p.conversation_id===request.conversation_id)),agent_review:request.action.includes('agent')?(await window.webContents.executeJavaScript('window.AgentUI.visible()')).agent_review:null,business_records:controller.cache.list({includeDeleted:true}), sync: { ...controller.status, ...autoSync.snapshot(),epoch:controller.cache.epoch }, bridge_mode: 'actual-rich-editor-controls-durable-draft-autosync-and-verified-attachment-cache' });
        if (request.action === 'quit') { await autoSync.stop();await chatAutoSync.stop();await agentAutoSync.stop();await memoryAutoSync.stop(); return; }
      } catch (error) { await response.save({ request_id: request.id, ok: false, error: error.code ?? error.message }); }
    }
  }
  if (['schema-migration','schema2-migration'].includes(config.phase)) {
    assert.equal(controller.local.migrationInfo().schema, 9);
    assert.deepEqual(controller.queue.list()[0].command, config.originalLegacyCommand);
    const backup = JSON.parse(controller.local.db.prepare('SELECT backup_json FROM schema_migrations WHERE version=?').get(config.phase==='schema2-migration'?3:2).backup_json); assert.ok(backup.sha256);
    await controller.settings({ baseUrl: config.baseUrl }); await vault.importFile(config.credentialsPath, config.baseUrl); await invoke('sync');
    assert.equal(controller.queue.list()[0].state, 'acked'); assert.deepEqual(controller.queue.list()[0].command, config.originalLegacyCommand);
    await writeFile(join(config.outputPath, config.phase+'.json'), JSON.stringify({ ok: true, electron: process.versions.electron, sqlite: process.versions.sqlite, fromSchema:config.phase==='schema2-migration'?2:1, toSchema: controller.local.migrationInfo().schema, originalCommandPreserved: true, consistentBackupCreated: true, backup, idempotentLegacyReplay: true, cacheRecordsPreserved:controller.cache.list({includeDeleted:true}).length }, null, 2)); return;
  }
  if (config.phase === 'compatibility') {
    await controller.settings({ baseUrl: config.baseUrl }); await vault.importFile(config.credentialsPath, config.baseUrl); await invoke('sync');
    const note = controller.snapshot().records.find(row => row.id === 'readonly-note'); assert.deepEqual(note.content, config.readonlyPayload.content); assert.equal(note.editorAvailable, false);
    const denied = await window.webContents.executeJavaScript("window.whale.invoke('deleteRecord', {id:'readonly-note'})"); assert.equal(denied.error, 'ENTITY_EDITOR_UNAVAILABLE');
    await window.webContents.executeJavaScript('refresh()'); await delay(250);
    const evidence = await window.webContents.executeJavaScript(`(() => { const row = [...document.querySelectorAll('.record')].find(row => row.textContent.includes('新类型完整保留，只读展示')); if (!row) throw Error('READONLY_SUMMARY_MISSING'); row.closest('section').scrollIntoView(); return { summaryVisible: true, buttons: row.querySelectorAll('button').length, readonlyLabel: row.textContent.includes('只读') }; })()`);
    assert.equal(evidence.buttons, 0); assert.equal(evidence.readonlyLabel, true);
    await delay(300); assert.equal(await window.webContents.executeJavaScript("document.body.textContent.includes('新类型完整保留，只读展示')"), true);
    await writeFile(join(config.outputPath, 'windows-compatibility.png'), (await window.webContents.capturePage()).toPNG());
    await writeFile(join(config.outputPath, 'compatibility.json'), JSON.stringify({ ok: true, ...evidence, fullContentPreserved: true, mainProcessDeleteRejected: true, protocol: controller.snapshot().capabilities.protocol_version }, null, 2)); return;
  }
  if (config.phase === 'migration') {
    assert.equal(controller.snapshot().records[0].title, '旧版未同步内容'); assert.equal(controller.snapshot().queue[0].command.command_id, 'legacy-offline-command');
    assert.equal(controller.local.migrationInfo().sources.length, 3); assert.equal(controller.local.migrationInfo().completed, true);
    assert.equal(JSON.parse(await readFile(join(dataDir, 'outbox.json'), 'utf8')).schema_version, 2147483647);
    assert.equal(controller.local.db.prepare('SELECT payload_title FROM outbox').get().payload_title, '旧版未同步内容');
    await writeFile(join(config.outputPath, 'migration.json'), JSON.stringify({ ok: true, electron: process.versions.electron, sqlite: process.versions.sqlite, normalizedTables: true, oldJsonMigrated: true, pendingIdAndPayloadPreserved: true, downgradeGuardPublished: true }, null, 2)); return;
  }
  if (config.phase === 'reopen') {
    assert.equal(controller.snapshot().credentials.configured, true);
    assert.ok(controller.snapshot().records.some(row => row.title === '断网时记录的一条灵感（示例）' && row.localState === 'pending'));
    assert.ok(controller.snapshot().records.some(row => row.title === '计算机图形学研讨会' && row.event.exceptions.length === 2));
    assert.equal(attachments.snapshot()[0].cached, true);
    const offlineFetch = attachments.fetcher; attachments.fetcher = async () => { throw Error('offline'); };
    await attachments.cache(attachments.snapshot()[0].id); attachments.fetcher = offlineFetch;
    await writeFile(join(config.outputPath, 'reopen.json'), JSON.stringify({ ok: true, persistedRecords: controller.snapshot().records.length, credentialsDecrypted: true, pendingSurvivedRestart: true, scheduleAndExceptionsSurvived: true, normalizedSqlite: true }, null, 2));
    return;
  }
  await controller.settings({ baseUrl: config.baseUrl });
  await vault.importFile(config.credentialsPath, config.baseUrl);
  const credentials = JSON.parse(await readFile(config.credentialsPath, 'utf8'));
  await invoke('sync');
  assert.equal(JSON.stringify(await invoke('snapshot')).includes(credentials.token), false);
  assert.equal((await readFile(join(dataDir, 'credentials.encrypted.json'), 'utf8')).includes(credentials.token), false);

  // Exercise the actual renderer dialog, not just the controller API.
  await window.webContents.executeJavaScript(`
    [...document.querySelectorAll('button')].find(b => b.textContent.includes('添加记录')).click();
    document.getElementById('record-title').value = '整理鲸鲸第一阶段验收清单（示例）';
    document.getElementById('editor-form').requestSubmit();
  `);
  for (let i = 0; i < 60 && controller.snapshot().pendingCount === 0; i++) await delay(50);
  assert.equal(controller.snapshot().pendingCount, 1);
  for (let i = 0; i < 60 && await window.webContents.executeJavaScript("document.getElementById('editor').open"); i++) await delay(50);
  const record = controller.snapshot().records[0];
  await invoke('saveRecord', { id: record.id, title: '整理鲸鲸第一阶段验收清单 · 已更新（示例）' });
  const realFetch = controller.fetcher;
  controller.fetcher = async () => { throw Error('SIMULATED_OFFLINE'); };
  const offline = await window.webContents.executeJavaScript("window.whale.invoke('sync')");
  assert.equal(offline.ok, false); assert.equal(controller.snapshot().pendingCount, 2);
  controller.fetcher = realFetch; await invoke('sync');
  assert.equal(controller.snapshot().pendingCount, 0);

  await invoke('deleteRecord', { id: record.id }); await invoke('sync');
  assert.equal(controller.snapshot().records.length, 0);
  const deletion = controller.snapshot().queue.find(row => row.command.action === 'delete');
  await invoke('undo', { commandId: deletion.command.command_id });
  assert.equal(controller.snapshot().records.length, 1);
  await invoke('createProposal', { title: '从活动链接提取关键节点（示例）' });
  const proposal = controller.snapshot().proposals.find(row => row.status === 'pending');
  await invoke('decide', { proposalId: proposal.id, decision: 'confirm' });
  await invoke('createProposal', { title: '不会执行的取消草案（示例）' });
  const cancelled = controller.snapshot().proposals.find(row => row.status === 'pending');
  await invoke('decide', { proposalId: cancelled.id, decision: 'cancel' });

  const day = 86400000, tomorrow = Math.floor((Date.now() + 8 * 3600000) / day) * day - 8 * 3600000 + day;
  const shanghaiInput = time => new Date(time + 8 * 3600000).toISOString().slice(0, 16);
  await window.webContents.executeJavaScript(`[...document.querySelectorAll('#navigation button')].find(b => b.textContent.includes('日程计划')).click()`);
  await waitRendered("document.getElementById('page-title').textContent==='日程计划'&&[...document.querySelectorAll('button')].some(b=>b.textContent.includes('新建活动'))");
  await window.webContents.executeJavaScript(`[...document.querySelectorAll('button')].find(b => b.textContent.includes('新建活动')).click()`);
  await window.webContents.executeJavaScript(`(() => {
    const dialog = document.querySelector('.schedule-editor');
    const input = label => [...dialog.querySelectorAll('label')].find(row => row.querySelector('span')?.textContent === label).querySelector('input,select,textarea');
    input('活动名称').value = '计算机图形学研讨会'; input('开始时间').value = ${JSON.stringify(shanghaiInput(tomorrow + 10 * 3600000))};
    input('结束时间（可选；全天活动包含所选结束日期）').value = ${JSON.stringify(shanghaiInput(tomorrow + 12 * 3600000))};
    input('地点（可选）').value = '图书馆 · 三楼报告厅'; input('说明').value = '复习坐标变换与光照模型，带上课程笔记。';
    input('重复规则').value = 'daily'; input('重复截止（可选，包含该日期）').value = ${JSON.stringify(shanghaiInput(tomorrow + 3 * day).slice(0,10))};
    [...dialog.querySelectorAll('button')].find(b => b.textContent.includes('添加节点')).click();
    input('节点名称').value = '报名截止'; input('节点时间').value = ${JSON.stringify(shanghaiInput(tomorrow + 8 * 3600000))};
    dialog.querySelector('form').requestSubmit();
  })()`);
  for (let i = 0; i < 60 && !controller.snapshot().records.some(row => row.event); i++) await delay(50);
  const activity = controller.snapshot().records.find(row => row.title === '计算机图形学研讨会'); assert.ok(activity?.event); assert.equal(activity.event.checkpoints.length, 1);
  for (let i = 0; i < 60 && await window.webContents.executeJavaScript("Boolean(document.querySelector('.schedule-editor'))"); i++) await delay(50);
  await invoke('sync');
  await invoke('changeEvent', { id: activity.id, occurrenceAt: activity.event.start_at + day, startAt: activity.event.start_at + day + 2 * 3600000, endAt: null });
  await invoke('changeEvent', { id: activity.id, occurrenceAt: activity.event.start_at + 2 * day, completed: true }); await invoke('sync');
  assert.equal(controller.snapshot().records.find(row => row.id === activity.id).event.exceptions.length, 2);
  await delay(200); await writeFile(join(config.outputPath, 'windows-schedule.png'), (await window.webContents.capturePage()).toPNG());

  // Real native API attempt; the evidence records shown/failed/uncertain rather than asserting delivery.
  const alarmStart = Date.now();
  await invoke('saveEvent', { title: 'Windows 本地提醒验收', event: { ...activity.event, start_at: alarmStart, end_at: alarmStart + 60000, reminder_minutes: [0], checkpoints: [], recurrence: null, exceptions: [] } });
  await invoke('settings', { notificationsEnabled: true }); await reminders.tick();
  const nativeStatus = reminders.status();
  if (nativeStatus.supported) assert.ok(nativeStatus.recent.some(row => ['shown', 'failed', 'uncertain'].includes(row.status)));
  await invoke('settings', { notificationsEnabled: false });
  await invoke('sync');
  await invoke('saveRecord', { title: '断网时记录的一条灵感（示例）' });
  await attachments.uploadFile(config.attachmentPath);
  await invoke('attachmentsRefresh');
  await invoke('attachmentsCache', { id: attachments.snapshot()[0].id });
  await window.webContents.executeJavaScript(`[...document.querySelectorAll('#navigation button')].find(b => b.textContent.includes('首页')).click();`);
  await delay(250);
  await writeFile(join(config.outputPath, 'windows-ocean.png'), (await window.webContents.capturePage()).toPNG());
  await invoke('settings', { theme: 'mist' }); await delay(200);
  await writeFile(join(config.outputPath, 'windows-mist.png'), (await window.webContents.capturePage()).toPNG());
  await invoke('settings', { theme: 'ocean' });
  const blocked = await window.webContents.executeJavaScript(`fetch(${JSON.stringify(config.baseUrl + '/health')}).then(()=>false,()=>true)`);
  assert.equal(blocked, true);
  await writeFile(join(config.outputPath, 'smoke.json'), JSON.stringify({ ok: true, electron: process.versions.electron, chromium: process.versions.chrome,
    rendererIsolation: isolation, sandbox: prefs.sandbox, contextIsolation: prefs.contextIsolation, nodeIntegration: prefs.nodeIntegration,
    rendererNetworkBlocked: blocked, tokenAbsentFromRenderer: true, safeStorageEncryptedFile: true,
    uiFormCreate: true, offlineQueuePreserved: true, updateSync: true, deleteUndo: true, proposalConfirmCancel: true, attachmentUploadAndVerifiedCache: true,
    realScheduleFormCreate: true, recurrenceRescheduleAndComplete: true, nativeNotificationSupported: nativeStatus.supported, nativeNotificationResults: nativeStatus.recent.map(row => row.status), sqlite: process.versions.sqlite,
    persistedRecords: controller.snapshot().records.length, pendingCommands: controller.snapshot().pendingCount }, null, 2));
}
