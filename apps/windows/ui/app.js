const $ = id => document.getElementById(id);
const el = (tag, text, className) => { const node = document.createElement(tag); if (text !== undefined) node.textContent = text; if (className) node.className = className; return node; };
const add = (parent, ...children) => { children.forEach(child => parent.append(child)); return parent; };
const button = (text, click, className = '') => { const node = el('button', text, className); node.addEventListener('click', click); return node; };
const modules = [ ['首页', '⌂'], ['新对话', '✧'], ['随手记', '✎'], ['日程计划', '▦'], ['人生地图', '◎'], ['账单', '▤'], ['我的成就', '◇'], ['设置', '⚙'] ];
const stateNames = { synced: '已同步', pending: '待同步', syncing: '同步中', conflict: '冲突待处理', failed: '失败待处理', acked: '已完成' };
const messages = { AGENT_REVIEW_REQUIRED:'请回到鲸鲸聊天，查看完整草案与来源后确认。', AGENT_LOCAL_PENDING:'相关业务有本机未同步修改，请先处理后重新核对草案。', AGENT_HISTORY_CHANGED:'操作历史已变化，旧原请求仍保留，不会自动改投。',  IMPORT_CREDENTIALS: '请先在设置中导入 owner 设备凭据。', OWNER_CREDENTIALS_REQUIRED: '请选择有效的 owner 设备凭据 JSON。', INITIAL_SYNC_REQUIRED: '先完成一次同步，才能获得服务器标识并开始离线编辑。', UNAUTHORIZED: '设备凭据已过期或被撤销，请重新导入。', SYNC_RESET_REQUIRED: '服务器已恢复为另一份历史。旧缓存与修改已保留；重新配对后，请在设置中明确重置缓存并同步，再核对旧修改。', INVALID_SERVER_URL: '请输入服务器根地址。HTTP 仅支持本机地址，远程服务请使用 HTTPS。', INVALID_TITLE: '标题需为 1–500 个字符。', NETWORK_OR_STORAGE_ERROR: '网络或本地存储暂不可用。已保存的内容会保留，请检查后重试。', SYNC_RETRY_PENDING: '本轮同步未完成，命令仍保留在待同步队列。', RESOLVE_CONFLICT_FIRST: '请先在同步中心处理此记录的失败或冲突。', EPOCH_REQUIRES_NEW_COMMAND: '此修改属于恢复前的历史，请先核对当前内容，再明确重建修改。', SERVER_CHANGED_IMPORT_AND_SYNC: '后台地址已更换。凭据不会转发到新地址，请重新导入并同步。', CACHE_RESET_SYNC_REQUIRED: '服务器缓存已重置，离线修改仍保留。请手动同步获取当前数据。', UNRESOLVED_ONLINE_OPERATION: '上一项在线操作的结果尚不确定，请在操作记录中重试原请求。', UNDO_UNAVAILABLE: '此操作当前不可撤销，可能已经超过三天。', ALREADY_UNDONE: '此操作已经撤销。', VERSION_CONFLICT: '服务器已有后续修改，未覆盖当前内容。请同步后检查。' };
let connectionInput={};
let snapshot, page = '首页', tab = '概览', editing, busy = false, snapshotGeneration = 0;
Object.assign(messages, { CLIENT_UPGRADE_REQUIRED: '后台要求更新的客户端协议，请升级鲸鲸工作台。原有本机内容与待同步修改已保留。', SERVER_PROTOCOL_UNSUPPORTED: '当前后台协议与此客户端不兼容，请升级后台后重试。本机内容已保留。', ENTITY_EDITOR_UNAVAILABLE: '此操作不能使用普通记录编辑器，请进入对应的笔记或资料页面；未知格式保持只读。', RECORD_TYPE_UNSUPPORTED: '服务器包含当前版本无法理解的记录类型，本页未保存，请升级客户端。', CONTENT_VERSION_UNSUPPORTED: '服务器内容版本更新，本页未保存，请升级客户端。' });
Object.assign(messages, { INVALID_EVENT: '请检查日程时间、重复规则、提醒分钟数和关键节点。结束时间需晚于开始；改动重复规则前请处理已有单次调整。', INVALID_EVENT_QUERY: '请选择有效时间范围，最长一年。', EVENT_PAYLOAD_REQUIRED: '此活动需要完整日程内容，请在日程计划中编辑。', EVENT_EXPANSION_LIMIT: '范围内日程太多，请缩小日期范围。', CHECKPOINT_SERIES_CONFIRM_REQUIRED: '重复关键节点的完成状态作用于整个系列，需要明确确认。' });
Object.assign(messages, { SIMULATED_OFFLINE: '连接暂时中断，待同步内容已保存在本机。', INVALID_PUSH_RESPONSE: '服务器回执不完整，修改已保留，请稍后同步。', SECURE_STORAGE_PENDING:'系统加密存储尚未完成初始化，凭据未保存，请稍后重试导入。', SECURE_STORAGE_UNAVAILABLE: '系统安全存储暂不可用，凭据未保存。', CREDENTIALS_LOCKED: '无法读取系统加密凭据，请重新导入设备凭据。' });
Object.assign(messages, { DEPENDENCY_BLOCKED: '此前的离线修改有冲突，后续修改尚未发送。请核对并重建整条记录。', SUPERSEDED_BY_REVIEW: '已核对并建立新命令，原修改保留为历史。' });
Object.assign(messages, { INVALID_PROPOSAL_PAGE: '草案列表返回不完整，已保留上一次列表，请稍后重新同步。', PROPOSAL_PAGING_LIMIT: '草案列表尚未完整获取，旧列表已保留，请检查后台后重试。', SYNC_PAGING_LIMIT: '本轮数据尚未全部同步，已完成的内容已保存，请继续手动同步。' });
Object.assign(messages, { NOTE_RESTORE_COPY_REQUIRED:'无法在本机撤销原删除（可能已超期或由其他设备操作）。请使用恢复为新副本，原始记录仍保留。',DRAFT_REVIEW_CHANGED:'核对期间内容又有变化。新的文字已保存在本机，请重新查看两份内容后选择。', DRAFT_COMMAND_UNCERTAIN:'上一版结果尚未确定，本机文字已保留。请等待原命令重试确认后再处理冲突。', DRAFT_COPY_REQUIRED:'服务器已删除原笔记，请使用「恢复为新副本」。', DRAFT_INVALID_PAYLOAD:'文字已存本机，请填写有效标题后同步。', DRAFT_RICH_CONTENT_READONLY:'此笔记包含格式，当前纯文本编辑器不会覆盖它。', DRAFT_REFRESH_REQUIRED:'之前操作已撤销，请同步当前内容后再核对。', LOCAL_DRAFT_STALE:'本机草稿刚发生变化，请保留当前文字并重试保存。' });
Object.assign(messages, { UNSUPPORTED_ATTACHMENT: '仅支持 PNG、JPEG、GIF、WebP 图片和 PDF，HTML 等文件不会载入桌面页面。', ATTACHMENT_TOO_LARGE: '文件超过 20 MiB 上限。', ATTACHMENT_INTEGRITY_ERROR: '附件校验失败，未保存或打开不完整文件。', ATTACHMENT_CACHE_CORRUPT: '本地附件不完整，请重新缓存后再打开。', ATTACHMENT_OPEN_FAILED: '系统没有成功打开文件，请检查图片或 PDF 默认应用。' });
Object.assign(messages,{ATTACHMENT_DEPENDENCY_PENDING:'正文和图片引用已存本机。部分图片上传或缓存失败，正在延后重试；请在附件页检查原文件。',ATTACHMENT_OR_RECORD_DEPENDENCY_PENDING:'引用资料尚未同步，原操作仍在队列，联网后继续重试。',ATTACHMENT_ORIGIN_UNKNOWN:'旧附件没有可核对的来源，上传已暂停，缓存仍可打开。需要上传到当前后台时，请重新选择文件。',ATTACHMENT_SCOPE_CHANGED:'附件属于另一个后台，原文件已保留。请切回原后台重试，或重新选择文件上传到当前后台。'});
Object.assign(messages,{LIFE_BRANCH_TOO_LARGE:'这个分支的完整内容过大，请处理更小分支；不会截断确认范围。',LIFE_ROOT_PROTECTED:'中心节点需要保留；可以编辑名称或描述。',LIFE_BRANCH_CONFIRM_REQUIRED:'该节点含子节点，请使用分支归档并核对完整范围。',LIFE_PARENT_DEPENDENCY_PENDING:'父节点尚未同步完成，子节点保存在本机等待。',LIFE_PENDING_EDIT:'分支中有未同步修改，请同步并核对后重试。',LIFE_PARENT_INVALID:'父节点已归档或不存在，请核对两端修改。',LIFE_CYCLE:'移动会形成循环，请选择其他父节点。',LIFE_ROOT_EXISTS:'另一端已有中心节点，请核对本机草稿和当前树。'});
Object.assign(messages,{BILL_DEPENDENCY_PENDING:'账目引用的账户或原消费暂时不可用，原请求已保留。请恢复或核对引用记录后重试。',BILL_REVISION_CHANGED:'导入批次已更新，请重新查看完整摘要后确认。',BILL_LEDGER_CHANGED:'账户或账目在核对后变化，请更新核对版本并重新确认。',INVALID_BILL_PAGE:'账单结果分页不完整，原请求与已缓存原文保留，请重试。',UNSUPPORTED_BILL_FILE:'请选择有效的 CSV、TSV、XLS、XLSX 或 PDF 流水文件。HTML 和可执行文件不会载入。',BILL_PAGE_NOT_CACHED:'这一页尚未离线缓存，请联网后查看。'});
Object.assign(messages,{INVALID_INVITATION:'邀请代码需为 32 位。',PAIR_EXPIRED_OR_INVALID:'邀请已过期或无效，请生成新邀请。',PAIR_ALREADY_USED:'邀请已被使用，请生成新邀请。',PAIR_PENDING_WORK:'还有未完成的离线修改或在线操作。请先核对后再更换设备身份。',CONNECTION_FAILED:'连接未完成，请检查服务器地址后重试。'});
const notify = message => { $('notice').hidden = !message; $('notice').textContent = /^[A-Z][A-Z0-9_]+$/.test(message || '') ? (messages[message] || '操作暂未完成，已保存的内容仍在本机。请检查连接后重试。') : message || ''; };
const date = value => value ? new Date(value).toLocaleString('zh-CN', { hour12: false, timeZone: 'Asia/Shanghai' }) : '尚未同步';
let refreshPromise=null,refreshAgain=false;
function refresh() {
  if(refreshPromise){refreshAgain=true;return refreshPromise.then(()=>snapshot?.page!==page?refresh():undefined);}
  const requestedPage=page;
  refreshPromise=(async()=>{
    try {const result=await window.whale.invoke('snapshot',{page:requestedPage});if(requestedPage!==page){refreshAgain=true;return;}if(result.ok){snapshot=result.data;if(!((page==='设置'&&document.activeElement?.matches('input'))||(page==='日程计划'&&document.activeElement?.matches('.schedule-range input'))))await render();}else notify(messages[result.error]||result.error);}
    catch{notify('桌面连接暂不可用，请重新打开应用。');}
  })().finally(()=>{refreshPromise=null;if(refreshAgain){refreshAgain=false;setTimeout(()=>void refresh(),0);}});
  return refreshPromise;
}
async function act(action, payload) {
  const local = ['saveRelation','deleteRelation','saveRecord','saveEvent','changeEvent','deleteRecord','timeline'].includes(action);
  if (busy && !local) return false;
  if (!local) busy = true; $('sync-button').disabled = true;
  try {
    const result = await window.whale.invoke(action, payload);
    if (result.ok) { if(['chooseBackground','clearBackground'].includes(action))setWallpaper(result.data);await refresh(); notify(''); return true; }
    await refresh(); notify(messages[result.error] || '操作暂未完成，已保存的内容仍在本机。请检查连接后重试。'); return false;
  } catch { notify('操作未完成，已保存的内容会保留。'); return false; }
  finally { if (!local) busy = false; $('sync-button').disabled = busy || Boolean(snapshot?.status.syncing); }
}
function ask(title, description, action) {
  $('confirm-title').textContent = title; $('confirm-body').textContent = description;
  $('confirm-ok').onclick = async () => { $('confirm').close(); await action(); };
  $('confirm').showModal();
}
$('confirm-cancel').onclick = () => $('confirm').close();
$('editor-cancel').onclick = () => $('editor').close();
function edit(mode, row) {
  editing = { mode, row };
  $('editor-title').textContent = mode === 'proposal' ? '创建演示草案' : mode === 'resolve' ? '核对并重建修改' : row ? '修改示例记录' : '添加示例记录';
  $('editor-description').textContent = mode === 'proposal' ? '这会向真实后端提交一份待确认草案。此入口用于验证确认流程，尚未连接 AI。' : mode === 'resolve' ? '将以服务器当前内容为基准生成新命令。此记录此前的未同步修改全部保留为历史、不再重发；原记录已删除时会建立新副本。' : '先保存到本机，连接正常时自动同步。离线时也可以继续记录。';
  $('editor-save').textContent = mode === 'proposal' ? '在线提交草案' : mode === 'resolve' ? '确认并重建' : '保存到本机';
  $('record-title').value = row?.title ?? row?.command?.payload?.title ?? '';
  $('editor').showModal(); $('record-title').focus();
}
$('editor-form').addEventListener('submit', async event => {
  event.preventDefault(); const title = $('record-title').value.trim(); if (!title) return;
  const { mode, row } = editing;
  $('editor-save').disabled = true;
  const saved = await act(mode === 'proposal' ? 'createProposal' : mode === 'resolve' ? 'resolve' : 'saveRecord',
    mode === 'resolve' ? { commandId: row.command.command_id, title } : { ...(row?.id ? { id: row.id } : {}), title });
  $('editor-save').disabled = false; if (saved) $('editor').close();
});
$('sync-button').onclick = async () => { try { await window.NotesUI.flush(); await window.LifeUI.flush(); await window.BillsUI.flush(); await window.ChatUI.flush(); await act('sync'); } catch { notify('本机保存尚未完成，请检查笔记。'); } };
function nav() {
  $('navigation').replaceChildren();
  for (const [name, icon] of modules) {
    const node = button('', async () => { try { await window.VoiceUI?.leave(); if (window.NotesUI.hasPending()) await window.NotesUI.flush(); if(window.LifeUI.hasPending())await window.LifeUI.flush(); if(window.BillsUI.hasPending())await window.BillsUI.flush(); if(window.ChatUI.hasPending())await window.ChatUI.flush(); } catch { return; } page = name; tab = name === '首页' ? '概览' : name === '设置' ? '连接与外观' : name === '日程计划' ? '时间线' : '概览'; render(); }, page === name ? 'active' : '');
    add(node, el('span', icon, 'nav-icon'), el('span', name)); $('navigation').append(node);
  }
  $('page-title').textContent = page;
  $('subnav').replaceChildren();
  const tabs = page === '首页' ? ['概览', '同步中心', '在线草案'] : page === '日程计划' ? ['时间线', '全部活动', '提醒记录'] : page === '设置' ? ['连接与外观', '模型服务', '鲸鲸与记忆', '附件'] : ['概览'];
  for (const name of tabs) $('subnav').append(button(name, () => { tab = name; render(); }, tab === name ? 'active' : ''));
}
function card(title, description, action) {
  const node = el('section', undefined, 'card'), head = el('div', undefined, 'section-head'), words = el('div');
  add(words, el('h2', title)); if (description) words.append(el('p', description)); add(head, words); if (action) head.append(action); add(node, head); return node;
}
function empty(parent, title, description) { const box = el('div', undefined, 'empty'); add(box, el('strong', title), el('span', description)); parent.append(box); }
function badge(state) { return el('span', stateNames[state] || state, 'badge ' + (state === 'conflict' || state === 'failed' ? 'error' : state === 'pending' ? 'warn' : '')); }
function overview() {
  const content = $('content'), hero = el('div', undefined, 'hero');
  add(hero, el('span', 'A LITTLE MORE IN CONTROL', 'eyebrow'), el('h2', '今天，从一件小事开始。'), el('p', '狗修金，先看看接下来的安排，再把灵感和进展交给我记住。离线时显示上次同步的内容。'));
  content.append(hero);
  const stats = el('div', undefined, 'stats'), counts = [ ['本机可见记录', snapshot.recordCount, '包含尚未同步的内容'], ['等待处理', snapshot.pendingCount, '待同步、冲突及失败'], ['最近同步', snapshot.status.lastSync ? new Date(snapshot.status.lastSync).toLocaleTimeString('zh-CN', { hour: '2-digit', minute: '2-digit', hour12: false }) : '—', snapshot.status.lastSync ? `已同步 ${snapshot.serverRecordCount} 条记录` : '首次同步后开启离线编辑'] ];
  for (const [label, value, hint] of counts) add(stats, add(el('div', undefined, 'stat'), el('label', label), el('strong', String(value)), el('small', hint)));
  content.append(stats);
  const upcoming = snapshot.timeline.filter(row => !row.completed && row.at >= Date.now()).slice(0, 5);
  if (snapshot.records.some(row => row.event)) {
    const plan = card('接下来的安排', '活动与关键节点 · 北京时间', button('打开日程计划', () => { page = '日程计划'; tab = '时间线'; render(); }));
    if (!upcoming.length) empty(plan, '当前查看范围内没有未完成的安排', '可以在日程计划中调整日期范围。');
    for (const row of upcoming) plan.append(add(el('div', undefined, 'record'), el('div', '◷', 'record-dot'), add(el('div', undefined, 'record-body'), el('div', row.title, 'record-title'), el('div', date(row.at), 'small'))));
    content.append(plan);
  }
  if (!snapshot.records.some(row => row.event)) { const plan=card('接下来的安排','目前没有本机可见日程。',button('打开日程计划',()=>{page='日程计划';tab='时间线';render();}));empty(plan,'把想做的事交给鲸鲸','发来文字、语音或活动链接，核对草案后加入日程。');content.append(plan); }
  const records = card('基础记录', '之前保存的基础记录仍在这里。', button('＋ 添加记录', () => edit('record'), 'primary'));
  if (!snapshot.records.filter(row => row.recordType === 'basic').length) empty(records, '还没有基础示例记录', snapshot.epoch ? '真实日程请在日程计划中创建。这里保留基础同步验证入口。' : '先导入设备凭据，完成首次同步。');
  for (const row of snapshot.records.filter(row => row.recordType === 'basic')) {
    const line = el('div', undefined, 'record'), body = el('div', undefined, 'record-body'), meta = el('div', undefined, 'record-meta');
    add(body, el('div', row.title, 'record-title'));
    add(meta, badge(row.localState), el('span', row.deleted ? '删除待同步 · 原内容保留' : `版本 ${row.version}`));
    if (row.oldEpoch) meta.append(el('span', '属于恢复前历史', 'danger'));
    body.append(meta);
    const actions = el('div', undefined, 'row-actions');
    if (!row.deleted && !['conflict', 'failed'].includes(row.localState) && !row.oldEpoch) add(actions,
      button('修改', () => edit('record', row)), button('删除', () => ask('删除这条记录？', '删除会先保存到本地队列，同步成功后可在三天内尝试撤销。', () => act('deleteRecord', { id: row.id })), 'danger'));
    else if (row.localState === 'conflict' || row.localState === 'failed') actions.append(button('处理', () => { tab = '同步中心'; render(); }));
    add(line, el('div', row.deleted ? '−' : '✦', 'record-dot'), body, actions); records.append(line);
  }
  content.append(records);
  const other = snapshot.records.filter(row => !row.editorAvailable);
  if (other.length) {
    const readonly = card('工作台中的其他记录', '首页展示摘要；进入对应页面查看完整内容和继续编辑。');
    const names={note:'随手记',relation:'关联关系',life_node:'人生地图',achievement:'我的成就',bill_account:'账单账户',bill_entry:'账目'};
    for (const row of other) {const line=add(el('div', undefined, 'record'), add(el('div', undefined, 'record-body'), el('div', row.title, 'record-title'), el('p', `${names[row.recordType]??'未知格式 · 只读'}${row.deleted ? ' · 删除待处理' : ''}`, 'small')));if(names[row.recordType]&&row.recordType!=='relation')line.append(button('查看记录',()=>openRecord(row.id)));readonly.append(line);}
    content.append(readonly);
  }
}
function syncCenter() {
  const content = $('content'), pending = card('本地修改队列', '每条命令保留创建时的服务器标识；原始修改不会静默清除。');
  const rows = snapshot.queue.filter(row => row.state !== 'acked').slice().reverse();
  if (!rows.length) empty(pending, '暂时没有待处理修改', '所有已提交修改都已收到服务器回执。');
  for (const row of rows) {
    const box = el('div', undefined, 'history-row'), head = el('div', undefined, 'section-head');
    add(head, el('span', row.command.payload.title || '删除记录'), row.resolved ? el('span', '已结束或已替代', 'badge') : badge(row.state)); box.append(head);
    add(box, el('p', `操作：${row.command.action} · 原始版本 ${row.command.base_version} · ${date(row.created_at)}`, 'small'));
    const current = snapshot.serverRecords?.find(item => item.id === row.command.entity_id) ?? row.receipt?.details?.current ?? row.receipt?.record;
    if (current) box.append(el('p', `已同步的服务器内容：${current.title}（版本 ${current.version}${current.deleted ? '，已删除' : ''}）`, 'detail'));
    if (current?.event) box.append(el('p', `服务器日程：${current.event.start_at === null ? '仅关键节点' : date(current.event.start_at)}${current.event.location ? ' · ' + current.event.location : ''}\n${current.event.checkpoints.map(point => `${point.title}：${date(point.at)}`).join('\n')}`, 'detail'));
    const error = typeof row.last_error === 'string' ? row.last_error : row.last_error?.code;
    if (error) box.append(el('p', messages[error] || '服务器未接受此项操作，请核对后重试。', 'detail'));
    const actions = el('div', undefined, 'row-actions');
    if (!row.editorAvailable) box.append(el('p', '当前版本没有此类内容的编辑器，原命令完整保留，不能通过普通记录入口重建。', 'small'));
    if (row.editorAvailable && !row.resolved && ['conflict', 'failed'].includes(row.state)) actions.append(button('核对并重建', () => {
      const event = row.command.payload.event ?? current?.event;
      if (event) window.ScheduleUI.editEvent({ act, ask, notify }, { id: row.command.entity_id, title: row.command.payload.title ?? current?.title, event }, { commandId: row.command.command_id });
      else if(['bill_account','bill_entry'].includes(row.command.payload.type)){page='账单';tab='概览';render();window.BillsUI.select(row.command.entity_id);}else if(['life_node','achievement'].includes(row.command.payload.type)){page=row.command.payload.type==='life_node'?'人生地图':'我的成就';tab='概览';render();window.LifeUI.select(row.command.entity_id);}else if(row.command.payload.type){page='随手记';tab='概览';render();window.NotesUI.select(row.command.entity_id);}else edit('resolve', row);
    }));
    if (row.editorAvailable && !row.resolved && row.state === 'failed' && !['SYNC_RESET_REQUIRED', 'DEPENDENCY_BLOCKED'].includes(error)) actions.append(button('重试原命令', () => act('retry', { commandId: row.command.command_id })));
    box.append(actions); pending.append(box);
  }
  content.append(pending);
  const history = card('已完成与在线操作', '撤销仅在线执行，72 小时内有效；已有后续修改时服务器会拒绝覆盖。');
  const receipts = [...snapshot.queue.filter(row => row.state === 'acked').map(row => ({ id: row.command.command_id, title: row.command.payload.title || '删除记录', receipt: row.receipt, at: row.updated_at })),
    ...snapshot.operations.map(row => ({ id: row.id, title: { proposal: '提交演示草案', decision: '处理草案', undo: '撤销操作',restore:'恢复原笔记' }[row.kind], receipt: row.receipt, at: row.created_at, operation: row }))].reverse();
  if (!receipts.length) empty(history, '还没有操作记录', '同步和在线操作的结果会保存在这里。');
  const undone = new Set(snapshot.operations.filter(row => row.kind === 'undo' && row.status === 'completed').map(row => row.key.slice(5)));
  for (const row of receipts.slice(0, 100)) {
    const box = el('div', undefined, 'history-row'), head = el('div', undefined, 'section-head'), actions = el('div', undefined, 'row-actions');
    add(head, el('span', row.title));
    const receipt = row.receipt;
    if (row.operation?.editorAvailable && ['pending', 'uncertain'].includes(row.operation?.status)) actions.append(button('重试原在线请求', () => act('retryOperation', { id: row.id })));
    const receiptEditable = [...(receipt?.record ? [receipt.record] : []), ...(receipt?.records ?? [])].every(record => record.type === undefined||['note','relation'].includes(record.type));
    for(const record of [...(receipt?.record?[receipt.record]:[]),...(receipt?.records??[])])if(record.type)box.append(window.RichUI.fullRecord(record,{act}));
    if (receiptEditable && receipt?.undo_until && Date.now() <= receipt.undo_until && !receipt.undone && !undone.has(receipt.command_id)) actions.append(button('三天内撤销', () => ask('撤销这次操作？', '将请求服务器恢复此前内容。存在后续修改时不会强行覆盖。', () => act('undo', { commandId: receipt.command_id }))));
    add(head, actions); add(box, head, el('div', `${date(row.at)} · ${row.operation?.status === 'uncertain' ? '结果未确定，原请求已保留' : row.operation?.status === 'failed' ? '服务器已拒绝：' + (messages[row.operation.error] || '请核对当前内容后重试。') : undone.has(receipt?.command_id) || receipt?.undone ? '已撤销' : '已保存回执'}`, 'small')); history.append(box);
  }
  content.append(history);
}
function proposals() {
  const section = card('在线草案', '确认后才写入业务记录；取消不会执行。草案入口仅用于验证流程，尚未连接 AI。', button('＋ 演示草案', () => edit('proposal'), 'primary'));
  if (!snapshot.proposals.length) empty(section, '没有草案', '先同步查看服务器草案，或手动提交演示草案。');
  for (const row of snapshot.proposals.filter(r=>!snapshot.agent?.proposals.some(p=>p.kind==='records'&&p.plan.proposal_id===r.id)).slice().reverse()) {
    const block = el('div', undefined, 'history-row'), head = el('div', undefined, 'section-head');
    const status = row.status === 'pending' && Date.now() >= row.expires_at ? 'expired' : row.status;
    add(head, el('span', `${row.mutations.length} 项操作`), el('span', ({ pending: '等待确认', completed: '已执行', cancelled: '已取消', expired: '已过期', undone: '已撤销' })[status] || status, 'badge'));
    add(block, head);
    for (const mutation of row.mutations) {block.append(el('p', `${mutation.action} · ${mutation.payload.title || mutation.entity_id} · 基准版本 ${mutation.base_version}`, 'detail'));const previous=snapshot.serverRecords.find(r=>r.id===mutation.entity_id);if(previous){block.append(el('h4','当前内容'),window.RichUI.fullRecord(previous,{act}));}block.append(el('h4',mutation.action==='delete'?'将删除以上记录':'拟执行完整内容'),window.RichUI.fullRecord(mutation.payload,{act}));}
    block.append(el('p', '有效期至 ' + date(row.expires_at), 'small'));
    if (!row.editorAvailable) block.append(el('p', '包含当前版本尚无编辑器的内容，仅展示摘要，不能在此确认或取消。', 'small'));
    if (status === 'pending' && row.editorAvailable) add(block, add(el('div', undefined, 'row-actions'),
      button('确认执行', () => ask('确认这份草案？', '列出的操作会提交到服务器执行。', () => act('decide', { proposalId: row.id, decision: 'confirm' })), 'primary'),
      button('取消草案', () => act('decide', { proposalId: row.id, decision: 'cancel' }))));
    section.append(block);
  }
  $('content').append(section);
}
function settings() {
  const section = card('连接与设备', '模型 API 和 Codex 登录仍放在服务器，本客户端只保存设备访问凭据。');
  const grid = el('div', undefined, 'settings-grid'), server = el('div');
  add(server, el('label', '后台地址'), el('p', '输入你的服务器根地址，再填写管理员生成的邀请。远程连接使用 HTTPS。', 'small'));
  const url = el('input'); url.type = 'url'; url.value = connectionInput.url ?? snapshot.settings.baseUrl;url.oninput=()=>connectionInput.url=url.value; url.setAttribute('aria-label', '后台地址');
  add(server, add(el('div', undefined, 'input-row'), url, button('保存地址', () => act('settings', { baseUrl: url.value }))));
  const credentials = el('div', undefined, 'setting-row');
  add(credentials, add(el('div'), el('label', '设备凭据'), el('p', snapshot.credentials.configured ? `${snapshot.credentials.name} · 已通过系统加密保存` : snapshot.credentials.boundElsewhere ? '现有凭据绑定了其他后台地址。' : '尚未配对，填写邀请即可连接。')), button('导入凭据 JSON', () => ask('导入新的设备身份？','若身份变化，将隔离旧未完成修改并保留内容，需核对后重新提交。',()=>act('importCredentials'))));
  const invite=el('input');invite.type='password';invite.autocomplete='off';invite.placeholder='32 位邀请代码';invite.setAttribute('aria-label','邀请代码');invite.maxLength=32;invite.value=connectionInput.code??'';invite.oninput=()=>connectionInput.code=invite.value;
  const pair=button(snapshot.credentials.configured?'重新配对':'确认配对',()=>{const code=invite.value.trim();ask('连接这台服务器？','将在本机加密保存新设备身份。未完成的旧修改会被隔离并保留，需逐条核对后重建；旧聊天不会自动改投。',async()=>{if(await act('connectionAction',{action:'pair',code,quarantine:true})){connectionInput={};render();}});},'primary');
  add(server,add(el('div',undefined,'input-row'),invite,pair),el('p','先保存地址，再配对。邀请过期请重新生成；响应丢失可输入原邀请重试。','small'));
  if(snapshot.credentials.configured){const identity=el('div',undefined,'detail');identity.textContent=`设备：${snapshot.credentials.id||'旧版导入设备'}\n有效期：${date(snapshot.credentials.expires_at)}`;server.append(identity);add(server,button('检查设备状态',()=>act('connectionAction',{action:'refresh'})),button('续期 30 天',()=>act('connectionAction',{action:'renew'})));}
  add(grid, server, el('div', undefined, 'divider'), credentials); section.append(grid); $('content').append(section);
  const automatic=card('自动同步', '应用与托盘运行时持续同步；日程及你手动编辑的笔记可自动上传，AI 草案仍需确认。');
  automatic.append(el('p',snapshot.autoSync?.paused?'自动同步已暂停。请处理设备凭据或协议问题，再点击手动同步重试。':snapshot.autoSync?.failures?'暂时无法连接，正在延后重试。文字会继续保存在本机。':'已启用。前台、联网恢复及本机修改会触发同步；正常轮询间隔 1.5 秒。','small'));$('content').append(automatic);
  const look = card('外观与窗口', '玻璃按钮、留白和低干扰的桌面工作区。'), lookGrid = el('div', undefined, 'settings-grid');
  const themes = el('div', undefined, 'segmented');
  for (const [name, label] of [['ocean', '深海蓝'], ['mist', '晨雾白']]) themes.append(button(label, () => act('settings', { theme: name }), snapshot.settings.theme === name ? 'active' : ''));
  add(lookGrid, add(el('div', undefined, 'setting-row'), el('label', '主题配色'), themes));
  const check = el('input'); check.type = 'checkbox'; check.checked = snapshot.settings.closeToTray; check.setAttribute('aria-label', '关闭后保留托盘'); check.onchange = () => act('settings', { closeToTray: check.checked });
  add(lookGrid, add(el('div', undefined, 'setting-row'), add(el('div'), el('label', '关闭窗口后保留托盘'), el('p', '从托盘可以再次打开、手动同步或退出。')), check));
  lookGrid.append(button('选择背景（图片 / GIF / HTML）',()=>act('chooseBackground')),button('恢复默认背景',()=>act('clearBackground')),el('p','HTML 为隔离静态背景，不运行脚本、不联网、不读取本机文件。背景不随服务器同步。','small'));
  look.append(lookGrid); $('content').append(look);
  const reset = card('恢复服务器后的重新同步', '仅在服务器恢复或切换后使用。不会删除离线命令，旧命令需逐条核对后重建。');
  reset.append(button('明确重置服务器缓存', () => ask('重置本机服务器缓存？', '当前服务端缓存会转存为只读旧快照，新的工作区等待下次同步。未同步命令与操作记录全部保留。', () => act('resetCache')), 'danger'));
  reset.append(button('查看保留的旧快照',async()=>{const r=await window.whale.invoke('retainedSnapshots');if(!r.ok)return;const d=el('dialog');d.append(el('h2','旧服务器快照 · 只读'));for(const item of r.data){const box=el('details');box.append(el('summary',`${date(item.at)} · ${item.scope} · ${item.records.length} 条`));for(const record of item.records){const row=el('details');row.append(el('summary',record.title||record.id),el('pre',JSON.stringify(record,null,2),'complete-record'));box.append(row);}d.append(box);}if(!r.data.length)d.append(el('p','暂未产生旧快照。'));d.append(button('关闭',()=>d.close()));d.onclose=()=>d.remove();document.body.append(d);d.showModal();}));
  $('content').append(reset);
}
function attachmentsView() {
  const section = card('图片与 PDF 附件', '最多 20 MiB。下载后校验 SHA-256，再原子保存；已缓存文件可离线通过系统应用打开。', button('＋ 选择文件上传', () => act('attachmentsUpload'), 'primary'));
  section.append(button('刷新服务器附件列表', () => act('attachmentsRefresh')));
  if (!snapshot.attachments?.length) empty(section, '没有本机附件记录', '可以刷新服务器列表，或选择本机图片/PDF 上传。');
  for (const file of snapshot.attachments ?? []) {
    const handle=file.local_id??file.id,bound=file.server_scope===snapshot.settings.baseUrl&&file.epoch===snapshot.epoch;
    const row = el('div', undefined, 'history-row'), head = el('div', undefined, 'section-head'), actions = el('div', undefined, 'row-actions');
    add(head, el('span', file.filename), el('span', file.uploadState === 'pending' ? bound?'上传待重试':file.server_scope?'上传暂停 · 原后台内容保留':'上传暂停 · 来源未知' : file.cached ? '已缓存 · 可离线打开' : '尚未缓存', 'badge'));
    add(row, head, el('p', `${file.mime} · ${(file.size / 1024).toFixed(1)} KiB · SHA-256 ${file.id.slice(0, 12)}…`, 'small'));
    if(file.local_stage&&file.server_scope===null&&file.epoch===null)actions.append(button('绑定当前后台并上传',()=>ask('把这份本机文件上传到当前后台？','这会将未配对时保存的文件绑定到当前服务器及历史分支。',()=>act('attachmentsBind',{id:handle}))));
    if (file.uploadState === 'pending'&&bound) actions.append(button('重试原上传', () => act('attachmentsRetry', { id: handle })));
    if(file.cached||bound)actions.append(button(file.cached ? '打开缓存文件' : '下载并打开', () => act('attachmentsOpen', { id: handle })));
    if(bound)actions.append(button(file.cached ? '重新缓存' : '只下载缓存', () => act('attachmentsCache', { id: handle })));
    if(!bound)row.append(el('p',file.server_scope?'属于另一后台或较早的服务器历史；可打开已缓存文件。':'此旧条目的来源未知，可打开已缓存文件。需要传到当前后台时请重新选择原文件。','small'));
    row.append(actions); section.append(row);
  }
  section.append(el('p', '附件在主进程处理。文件名不会成为路径，HTML、脚本和未知类型不会作为特权页面打开。上传失败保留本地文件副本及原 epoch。', 'small'));
  $('content').append(section);
}
async function flushAllEditors(){await window.NotesUI.flush();await window.LifeUI.flush();await window.BillsUI.flush();await window.ChatUI.flush();}
async function openRecord(id){const binding={scope:snapshot.settings.baseUrl,epoch:snapshot.epoch};await flushAllEditors();await act('refreshAgentBusiness');const lookup=await window.whale.invoke('readRecord',{id,...binding});const record=lookup.ok?lookup.data:null;if(!record){notify('当前业务记录尚未同步，已保留操作历史。');return;}if(record.deleted){const dialog=el('dialog');add(dialog,el('h2','当前记录已删除'),window.RichUI.fullRecord(record,{act}),button('关闭',()=>dialog.close()));document.body.append(dialog);dialog.onclose=()=>dialog.remove();dialog.showModal();return;}if(record.type==='note'){page='随手记';tab='概览';await render();await window.NotesUI.select(id);}else if(['life_node','achievement'].includes(record.type)){page=record.type==='life_node'?'人生地图':'我的成就';tab='概览';await render();await window.LifeUI.select(id);}else if(['bill_account','bill_entry'].includes(record.type)){page='账单';tab='概览';await render();await window.BillsUI.select(id);}else if(record.event){page='日程计划';tab='全部活动';await render();window.ScheduleUI.editEvent({act,ask,notify},record);}else{page='首页';tab='同步中心';render();}}
async function openBillImport(id){await flushAllEditors();await act('billImportAction',{action:'get',id});page='账单';tab='概览';await render();await window.BillsUI.selectImport(id);}
async function openAgent(proposal){await flushAllEditors();page='新对话';tab='概览';await render();await window.ChatUI.select(proposal.conversation_id);await window.AgentUI.review(proposal.id);}
async function openMemory(){await flushAllEditors();page='设置';tab='鲸鲸与记忆';render();}
async function openChatMessage(input){await flushAllEditors();await act('syncChat');if(!snapshot.chat?.conversations.some(c=>c.id===input.conversation_id)){notify('原对话尚未同步，可先在来源详情查看已核对的原始消息。');return;}page='新对话';tab='概览';await render();await window.ChatUI.select(input.conversation_id);window.ChatUI.focusMessage(input.message_id);}
function modelSettings(){
  const section=card('服务器模型服务','API配置和Codex登录留在服务器，Windows与手机只连接鲸鲸后台。',button('刷新状态',()=>act('syncChat')));
  if(!snapshot.chat?.providers?.length)empty(section,'尚未配置服务器模型','按服务器运行说明配置提供方后刷新；没有配置时不会生成模拟回复。');
  for(const provider of snapshot.chat?.providers??[]){const row=card(provider.name,provider.configured?'服务器已配置；连接情况需单独探测。':'服务器尚未配置');if(provider.status)row.append(el('p','服务器状态：'+provider.status,'small'));const agent=provider.capabilities.tools&&snapshot.agent?.supported;row.append(el('p','文字对话 · '+(provider.capabilities.attachments?'提供方支持原生附件内容':agent?'支持通过受控工具读取文本、文字 PDF 和账单；图片理解 / OCR 尚未接通':'仅保存附件引用，尚不读取文件内容')+(agent?' · 业务草案经你确认后执行':provider.capabilities.tools?' · 当前后台Agent协议或身份尚未就绪':' · 提供方不具备业务工具能力'),'small'));row.append(button('检测连接',async()=>{const r=await window.whale.invoke('probeChatProvider',{provider_id:provider.id});if(!r.ok){notify(messages[r.error]||'模型连接检测未完成，请在服务器核对配置。');return;}const result=r.data;notify(result?.ok===true||result?.available===true?'提供方连接探测成功；实际模型回复另行验证。':'提供方探测未确认可用，请查看服务器配置。');}));section.append(row);} $('content').append(section);
}
async function render() {
  if(snapshot?.page!==page){await refresh();return;}
  if (!snapshot) return;
  void window.VoiceUI?.observe(snapshot,page);
  document.body.classList.toggle('mist', snapshot.settings.theme === 'mist');document.body.classList.toggle('chat-page',page==='新对话');
  nav(); if (!['随手记','人生地图','我的成就','账单','新对话'].includes(page)&&!(page==='设置'&&tab==='鲸鲸与记忆')) $('content').replaceChildren();
  $('connection').textContent = snapshot.autoSync?.paused ? '自动同步已暂停' : snapshot.status.syncing ? '正在同步' : snapshot.status.online ? '已连接 · 自动同步' : '本机数据可离线使用';
  $('connection').classList.toggle('online', snapshot.status.online);
  $('credential-label').textContent = snapshot.credentials.configured ? snapshot.credentials.name : '未导入设备凭据';
  $('sync-button').textContent = snapshot.status.syncing ? '↻ 同步中…' : '↻ 手动同步'; $('sync-button').disabled = busy || snapshot.status.syncing;
  notify(snapshot.status.error ? messages[snapshot.status.error] || snapshot.status.error : '');
  if (page === '首页') ({ '概览': overview, '同步中心': syncCenter, '在线草案': proposals })[tab]();
  else if (page === '设置') tab === '附件' ? attachmentsView() : tab === '模型服务' ? modelSettings() : tab==='鲸鲸与记忆'?window.MemoryUI.render($('content'),snapshot,{ask,notify,refresh,act,openChatMessage}):settings();
  else if(page==='新对话') window.ChatUI.render($('content'),snapshot,{ask,notify,refresh,act,openRecord,openBillImport,openAgent,openMemory,openChatMessage});
  else if (page === '日程计划') window.ScheduleUI.render($('content'), snapshot, { act, ask, notify }, tab);
  else if (page==='账单') await window.BillsUI.render($('content'),snapshot,{ask,notify,refresh,act,openRecord,openBillImport,openAgent,openMemory,openChatMessage});
  else if (['人生地图','我的成就'].includes(page)) window.LifeUI.render($('content'),snapshot,{ask,notify,refresh,act},page==='人生地图'?'life_node':'achievement');
  else if (page === '随手记') window.NotesUI.render($('content'), snapshot, { ask, notify, refresh, act });
  else {
    const placeholder = el('section', undefined, 'card placeholder');
    add(placeholder, el('div', modules.find(item => item[0] === page)[1], 'large-icon'), el('h2', `${page}，下一步见。`), el('p', '本轮先验证真实的 Windows 客户端基础。此模块尚未接入业务功能，页面没有生成任何演示数据。'), button('返回首页验证同步', () => { page = '首页'; tab = '概览'; render(); }));
    $('content').append(placeholder);
  }
}
window.whale.onFlush(async()=>{await window.VoiceUI?.leave();await window.NotesUI.flush();await window.LifeUI.flush(); await window.BillsUI.flush();await window.ChatUI.flush();});
window.whale.onChanged(refresh);
window.addEventListener('online', () => window.whale.invoke('networkOnline'));
refresh();

$('companion-show').onclick=async()=>{const r=await window.whale.invoke('companionShow');if(!r.ok)notify('数字人暂未打开，请从系统托盘重试。');};
setInterval(()=>{const v=window.VoiceUI?.visible();void window.whale.invoke('companionVoice',{recording:Boolean(v?.recording&&v?.capture?.live_tracks),conversation_id:v?.conversation_id??null});},750);
let companionOpening=false;
window.whale.onCompanionOpen(async target=>{
  if(companionOpening)return;companionOpening=true;
  try {
    if(!(await window.whale.invoke("companionValidate",target)).ok)return;
    if(target.kind==='recording'&&window.VoiceUI?.visible().recording)return;
    await flushAllEditors();await refresh();
    if(!(await window.whale.invoke('companionValidate',target)).ok)return;
    page='新对话';tab='概览';render();
    const deadline=Date.now()+5000;while(!window.ChatUI.visible().mounted){if(Date.now()>deadline)throw Error('CHAT_MOUNT_TIMEOUT');await new Promise(r=>setTimeout(r,20));}
    if(target.conversation_id){if(!snapshot.chat.conversations.some(c=>c.id===target.conversation_id)&&!snapshot.chat.drafts.some(c=>c.conversation_id===target.conversation_id)){notify('原对话尚未同步，请先刷新。');return;}await window.ChatUI.select(target.conversation_id);}
    if(target.proposal_id){const p=snapshot.agent.proposals.find(p=>p.id===target.proposal_id&&p.conversation_id===target.conversation_id&&p.status==='pending');if(!p){notify('草案状态已变化，请查看最新内容。');return;}await window.AgentUI.review(p.id);}
  }catch{notify('尚未打开原对话，当前输入仍保留，请重试。');}finally{companionOpening=false;}
});

window.whale.invoke('getBackground').then(r=>{if(r.ok)setWallpaper(r.data);}).catch(()=>{});

function setWallpaper(value){$('wallpaper').hidden=!value;$('wallpaper').srcdoc=value||'';}
