(() => {
  let completionFilter="all";
  const DAY = 86400000;
  const node = (tag, text, cls) => { const item = document.createElement(tag); if (text !== undefined) item.textContent = text; if (cls) item.className = cls; return item; };
  const add = (parent, ...items) => { items.forEach(item => parent.append(item)); return parent; };
  const btn = (text, handler, cls = '') => { const item = node('button', text, cls); item.type = 'button'; item.onclick = handler; return item; };
  const local = (time, dateOnly = false) => time === null || time === undefined ? '' : new Date(time + 8 * 3600000).toISOString().slice(0, dateOnly ? 10 : 16);
  const utc = (value, allDay = false, inclusiveEnd = false) => value ? Date.parse((allDay ? value.slice(0, 10) + 'T00:00' : value) + ':00+08:00') + (inclusiveEnd ? DAY : 0) : null;
  const minuteList = value => value.trim() ? [...new Set(value.split(/[,，\s]+/).filter(Boolean).map(Number))] : [];
  const kindNames = { event: '活动', registration_deadline: '报名截止', deadline: '截止时间', milestone: '关键节点' };
  function field(label, type, value = '') {
    const box = node('label', undefined, 'form-field'), caption = node('span', label), input = node(type === 'textarea' ? 'textarea' : 'input');
    if (type !== 'textarea') input.type = type; input.value = value; add(box, caption, input); return { box, input, caption };
  }
  function selectField(label, values, value) {
    const box = node('label', undefined, 'form-field'), input = node('select');
    for (const [key, name] of values) { const option = node('option', name); option.value = key; input.append(option); }
    input.value = value; add(box, node('span', label), input); return { box, input };
  }
  function modal(title, help) {
    const dialog = node('dialog', undefined, 'schedule-editor'), form = node('form');
    add(form, node('span', '日程计划 · 北京时间', 'eyebrow'), node('h2', title), node('p', help));
    dialog.append(form); document.body.append(dialog); dialog.addEventListener('close', () => dialog.remove()); return { dialog, form };
  }
  function actions(dialog, form, saveLabel) {
    const submit = node('button', saveLabel, 'primary'); submit.type = 'submit';
    add(form, add(node('div', undefined, 'dialog-actions'), btn('取消', () => dialog.close()), submit)); return submit;
  }
  function editEvent(api, record, resolution = null) {
    const event = record?.event, nextHour = Math.ceil(Date.now() / 3600000) * 3600000;
    let exceptions = structuredClone(event?.exceptions ?? []);
    const { dialog, form } = modal(resolution ? '核对并重建日程' : record ? '编辑活动与关键节点' : '新建活动', resolution ? '确认后，以已查看的服务器版本创建新修改。此前同一活动的未同步命令保留为历史，不再发送；不会强行覆盖核对期间出现的新版本。' : '先保存在本机，手动同步后上传。活动时间可以留空，但至少要有一个带时间的关键节点。');
    const title = field('活动名称', 'text', record?.title ?? ''); title.input.required = true; title.input.maxLength = 500; form.append(title.box);
    const allDay = field('全天活动（主活动提醒时间为当日 09:00）', 'checkbox'); allDay.input.checked = event?.all_day ?? false; form.append(allDay.box);
    const start = field('开始时间', allDay.input.checked ? 'date' : 'datetime-local', local(event ? event.start_at : nextHour, allDay.input.checked));
    const end = field('结束时间（可选；全天活动包含所选结束日期）', allDay.input.checked ? 'date' : 'datetime-local', local(event ? (event.end_at === null ? null : event.end_at - (event.all_day ? DAY : 0)) : nextHour + 3600000, allDay.input.checked));
    add(form, add(node('div', undefined, 'form-grid'), start.box, end.box));
    allDay.input.onchange = () => { for (const item of [start, end]) { const value = item.input.value; item.input.type = allDay.input.checked ? 'date' : 'datetime-local'; item.input.value = value ? allDay.input.checked ? value.slice(0, 10) : value.slice(0, 10) + 'T09:00' : ''; } };
    const location = field('地点（可选）', 'text', event?.location ?? ''), source = field('活动链接（可选）', 'url', event?.source_url ?? '');
    add(form, add(node('div', undefined, 'form-grid'), location.box, source.box));
    const description = field('说明', 'textarea', event?.description ?? ''); description.input.rows = 3; form.append(description.box);
    const reminders = field('提前提醒（分钟，逗号分隔；留空不提醒）', 'text', (event?.reminder_minutes ?? [1440, 60]).join(', ')); form.append(reminders.box);
    const repeat = selectField('重复规则', [['none', '不重复'], ['daily', '每天'], ['weekly', '每周']], event?.recurrence?.frequency ?? 'none');
    const interval = field('每隔几个周期', 'number', String(event?.recurrence?.interval ?? 1)); interval.input.min = 1; interval.input.max = 365;
    const until = field('重复截止（可选，包含该日期）', 'date', local(event?.recurrence?.until, true));
    add(form, add(node('div', undefined, 'form-grid three'), repeat.box, interval.box, until.box));
    const completed = field('整个活动已完成（重复活动会完成整个系列）', 'checkbox'); completed.input.checked = event?.completed ?? false; form.append(completed.box);
    const points = node('div', undefined, 'checkpoint-editor'), pointRows = [];
    function addPoint(point = {}) {
      const row = node('div', undefined, 'checkpoint-card');
      const name = field('节点名称', 'text', point.title ?? ''); name.input.required = true;
      const at = field('节点时间', 'datetime-local', local(point.at)); at.input.required = true;
      const kind = selectField('类型', [['registration_deadline', '报名截止'], ['deadline', '截止时间'], ['milestone', '关键节点']], point.kind ?? 'deadline');
      const lead = field('提前提醒（分钟，逗号分隔）', 'text', (point.reminder_minutes ?? [4320, 1440]).join(', '));
      const done = field('节点已完成（重复活动对整个系列生效）', 'checkbox'); done.input.checked = point.completed ?? false;
      const data = { id: point.id ?? crypto.randomUUID(), row, name, at, kind, lead, done }; pointRows.push(data);
      add(row, add(node('div', undefined, 'form-grid'), name.box, at.box), add(node('div', undefined, 'form-grid'), kind.box, lead.box), done.box,
        btn('移除此节点', () => { pointRows.splice(pointRows.indexOf(data), 1); row.remove(); }, 'danger')); points.append(row);
    }
    add(form, add(node('div', undefined, 'section-head'), node('h2', '活动关键节点'), btn('＋ 添加节点', () => addPoint())), points);
    for (const point of event?.checkpoints ?? []) addPoint(point);
    const exceptionList = node('div', undefined, 'exception-list');
    function showExceptions() {
      exceptionList.replaceChildren();
      if (!exceptions.length) return;
      add(exceptionList, node('h2', '已有单次调整'), node('p', '调整重复规则前，请先核对这些单次变更。恢复原计划后仍需保存。', 'small'));
      for (const item of exceptions) add(exceptionList, add(node('div', undefined, 'setting-row'),
        node('span', `${local(item.occurrence_at).replace('T', ' ')} · ${item.cancelled ? '已取消' : item.completed ? '已完成' : '改期至 ' + local(item.start_at ?? item.occurrence_at).replace('T', ' ')}`),
        btn('恢复原计划', () => { exceptions = exceptions.filter(other => other !== item); showExceptions(); })));
    }
    showExceptions(); form.append(exceptionList);
    const save = actions(dialog, form, '保存日程');
    form.onsubmit = async submit => {
      submit.preventDefault(); save.disabled = true;
      try {
        const data = { start_at: utc(start.input.value, allDay.input.checked), end_at: utc(end.input.value, allDay.input.checked, allDay.input.checked),
          timezone: 'Asia/Shanghai', all_day: allDay.input.checked, description: description.input.value, location: location.input.value, source_url: source.input.value,
          completed: completed.input.checked, reminder_minutes: minuteList(reminders.input.value),
          checkpoints: pointRows.map(point => ({ id: point.id, title: point.name.input.value.trim(), at: utc(point.at.input.value), kind: point.kind.input.value, completed: point.done.input.checked, reminder_minutes: minuteList(point.lead.input.value) })),
          recurrence: repeat.input.value === 'none' ? null : { frequency: repeat.input.value, interval: Number(interval.input.value), until: until.input.value ? utc(until.input.value, true, true) - 1 : null }, exceptions };
        if (await api.act(resolution ? 'resolve' : 'saveEvent', { ...(resolution ? { commandId: resolution.commandId } : record ? { id: record.id } : {}), title: title.input.value.trim(), event: data })) dialog.close();
      } finally { save.disabled = false; }
    };
    dialog.showModal(); title.input.focus();
  }
  function reschedule(api, row, record) {
    const { dialog, form } = modal('仅调整这一次活动', '其他重复日期保持原计划，关键节点会跟随本次活动整体移动。');
    const start = field('新开始时间', row.all_day ? 'date' : 'datetime-local', local(row.start_at, row.all_day)); start.input.required = true;
    const end = field('新结束时间（可选，留空沿用原时长）', row.all_day ? 'date' : 'datetime-local', local(row.end_at === null ? null : row.end_at - (row.all_day ? DAY : 0), row.all_day));
    add(form, start.box, end.box); const save = actions(dialog, form, '保存本次改期');
    form.onsubmit = async event => { event.preventDefault(); save.disabled = true;
      try { if (await api.act('changeEvent', { id: record.id, occurrenceAt: row.occurrence_at, startAt: utc(start.input.value, row.all_day), endAt: utc(end.input.value, row.all_day, row.all_day) })) dialog.close(); }
      finally { save.disabled = false; }
    }; dialog.showModal();
  }
  function render(container, view, api, tab) {
    if (tab === '提醒记录') { renderReminders(container, view, api); return; }
    const top = node('section', undefined, 'card'), heading = node('div', undefined, 'section-head');
    add(heading, add(node('div'), node('h2', tab === '全部活动' ? '活动与关键节点' : '日程时间线'), node('p', '北京时间 · 手动安排 · 本机保存后同步', 'small')), btn('＋ 新建活动', () => editEvent(api), 'primary')); top.append(heading);
    const records = view.records.filter(row => row.event && !row.deleted);
    if (tab === '全部活动') {
      for (const record of records) {
        const row = node('div', undefined, 'record'); add(row, add(node('div', undefined, 'record-body'), node('div', record.title, 'record-title'), node('p', `${record.event.checkpoints.length} 个关键节点 · ${record.event.recurrence ? '重复活动' : '单次活动'} · ${record.event.completed ? '已完成' : '进行中'}`, 'small')),
          btn('编辑活动', () => editEvent(api, record)), btn('资料',()=>window.RelationsUI.open(record.id,view,api)), btn('删除', () => api.ask('删除活动与全部节点？', '同步后可在同步中心请求三天内撤销。重复活动的整个系列都会删除。', () => api.act('deleteRecord', { id: record.id })), 'danger')); top.append(row);
      }
      if (!records.length) top.append(node('p', '还没有活动。创建时间、报名截止或其他关键节点后，会出现在时间线上。', 'empty'));
      container.append(top); return;
    }
    const from = field('从', 'date', local(view.scheduleRange.from, true)), to = field('到', 'date', local(view.scheduleRange.to - 1, true));
    const range = node('div', undefined, 'schedule-range');
    add(range, from.box, to.box, btn('查看', () => api.act('timeline', { from: utc(from.input.value, true), to: utc(to.input.value, true, true) })),
      btn('未来一周', () => { const start = Math.floor((Date.now() + 8 * 3600000) / DAY) * DAY - 8 * 3600000; return api.act('timeline', { from: start, to: start + 7 * DAY }); })); top.append(range);
    const filters=node('div',undefined,'schedule-filters');filters.setAttribute('aria-label','完成状态筛选');
    for(const [value,label] of [['all','全部'],['open','未完成'],['done','已完成']])filters.append(btn(label,()=>{completionFilter=value;container.replaceChildren();render(container,view,api,tab);},completionFilter===value?'active':''));
    const visible=view.timeline.filter(row=>completionFilter==='all'||row.completed===(completionFilter==='done'));
    filters.append(node('span',`${visible.length} 项 · 本机可见范围`,'small'));top.append(filters);
    if (view.timelineError) top.append(node('p', '这个范围内的日程过多，暂时无法展开。请缩小日期范围，或到「全部活动」编辑；已保存内容不受影响。', 'notice'));
    let previousDay;
    for (const row of visible) {
      const record = records.find(item => item.id === row.entity_id); if (!record) continue;
      const day = local(row.at, true); if (day !== previousDay) { top.append(node('h3', new Date(row.at).toLocaleDateString('zh-CN', { timeZone: 'Asia/Shanghai', month: 'long', day: 'numeric', weekday: 'long' }), 'timeline-day')); previousDay = day; }
      const line = node('div', undefined, 'timeline-item' + (row.completed ? ' completed' : '')), check = node('input'); check.type = 'checkbox'; check.checked = row.completed; check.setAttribute('aria-label', `完成 ${row.title}`);
      check.onchange = () => {
        const payload = { id: record.id, completed: check.checked, ...(row.checkpoint_id ? { checkpointId: row.checkpoint_id, checkpointSeries: Boolean(record.event.recurrence) } : { occurrenceAt: row.occurrence_at }) };
        if (row.checkpoint_id && record.event.recurrence) { check.checked = row.completed; api.ask('调整整个重复系列的节点完成状态？', '当前版本的关键节点完成状态作用于整个系列；单个活动实例的完成可直接勾选活动。', () => api.act('changeEvent', payload)); }
        else void api.act('changeEvent', payload);
      };
      const body = node('div', undefined, 'record-body'), meta = node('div', undefined, 'record-meta');
      add(meta, node('span', kindNames[row.kind], 'badge'), node('span', row.all_day ? '全天' : local(row.at).slice(11) + (row.end_at ? ' – ' + local(row.end_at).slice(11) : '')));
      if (record.localState !== 'synced') meta.append(node('span', ['failed', 'conflict'].includes(record.localState) ? '存在冲突 · 请到同步中心核对' : '尚未同步', 'badge warn'));
      if (record.awaitingRefresh) meta.append(node('span', '历史操作已撤销 · 等待同步当前状态，提醒已暂停', 'badge warn'));
      add(body, node('div', row.title, 'record-title'), meta);
      if (row.checkpoint_id) body.append(node('p', row.event_title, 'small'));
      if (row.location) body.append(node('p', row.location, 'small'));
      const controls = node('div', undefined, 'row-actions'); controls.append(btn('编辑活动', () => editEvent(api, record)),btn('资料',()=>window.RelationsUI.open(record.id,view,api)));
      if (row.kind === 'event' && row.occurrence_at !== null) add(controls, btn('仅本次改期', () => reschedule(api, row, record)), btn('取消本次', () => api.ask('取消这一次活动？', '其他重复日期保持原计划，可在活动编辑器中恢复此日期。', () => api.act('changeEvent', { id: record.id, occurrenceAt: row.occurrence_at, cancelled: true }))));
      add(line, check, body, controls); top.append(line);
    }
    if (!visible.length && !view.timelineError) top.append(node('p', completionFilter==='all'?'这个时间范围内还没有日程。试试新建活动或调整日期。':'当前筛选下没有安排，可切换到全部查看。', 'empty'));
    container.append(top);
  }
  function renderReminders(container, view, api) {
    const section = node('section', undefined, 'card'), status = view.reminders ?? { recent: [], backlog: 0 };
    add(section, node('h2', 'Windows 本地提醒'), node('p', '仅在应用运行（包括托盘中）时检查提醒。完全退出、电脑关机或系统阻止通知时，不能保证送达。', 'small'));
    const enabled = field('启用桌面提醒', 'checkbox'); enabled.input.checked = view.settings.notificationsEnabled;
    enabled.input.onchange = () => api.act('settings', { notificationsEnabled: enabled.input.checked }); section.append(enabled.box);
    add(section, node('p', status.supported ? `系统支持通知 · 待处理 ${status.backlog} 条` : '尚未确认系统通知支持，或当前系统不支持通知。', 'small'),
      node('p', '全天活动按 09:00 提醒；关键节点按指定时间。每轮最多三条，剩余排队。退出后超过十分钟的旧提醒不补发；请同时查看日程。Windows 通知开关和免打扰设置仍由系统管理。', 'small'));
    if (status.lastError) section.append(node('p', '本轮提醒检查或系统通知未完成，请核对下方记录与日程；不会把失败标为已送达。', 'notice'));
    for (const item of status.recent) {
      const row = node('div', undefined, 'history-row'), record = view.records.find(record => record.id === item.record_id);
      add(row, node('div', record?.title ?? '历史活动'), node('p', `${local(item.fire_at).replace('T', ' ')} · ${{ pending: '等待提醒', sending: '正在请求系统通知', shown: '系统已确认显示', uncertain: '结果不确定，可能已显示', failed: '系统通知失败', cancelled: '日程已变化，旧提醒取消' }[item.status] ?? '已记录'}`, 'small'));
      if (item.status === 'failed') row.append(btn('重试提醒', () => api.act('retryReminder', { key: item.key })));
      if (item.status === 'uncertain') row.append(btn('明确再次提醒', () => api.ask('再次提醒可能重复', '上次调用可能已显示。确认后将再次请求系统通知。', () => api.act('retryReminder', { key: item.key, allowUncertain: true }))));
      section.append(row);
    }
    container.append(section);
  }
  window.ScheduleUI = { render, editEvent };
})();
