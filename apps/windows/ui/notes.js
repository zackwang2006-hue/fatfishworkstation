(() => {
  const make = (tag, text, cls) => { const n = document.createElement(tag); if (text !== undefined) n.textContent = text; if (cls) n.className = cls; return n; };
  const button = (text, fn, cls) => { const n = make('button', text, cls); n.onclick = fn; return n; };
  const names = { pending: '已存本机 · 等待同步', syncing: '已存本机 · 正在同步', synced: '已同步', conflict: '本机内容保留 · 需要核对', invalid: '已存本机 · 填写标题后同步' };
  let listCount, deletedToggle, host, list, editor, titleInput, bodyInput, saveLabel, details, controls, selected, current, api, view, timer, saving, sequence = 0, saved = 0, error = null, showDeleted = false, richEditor, query = '', searchInput, localHistory=[], historyPosition=-1;
  const listRows=new Map();
  const pending = () => sequence !== saved;
  async function invoke(action, payload) { const result = await window.whale.invoke(action, payload); if (!result.ok) throw Error(result.error); return result.data; }
  function status() { if (saveLabel) saveLabel.textContent = error ? '本机保存失败，文字仍保留在编辑器中，请重试。' : pending() ? '正在保存到本机…' : names[current?.status] ?? '尚未选择笔记'; }
  async function flush() {
    clearTimeout(timer);
    if (saving) { await saving; if (pending()) return flush(); return; }
    if (!selected || !pending() || !titleInput || !current?.editable) return;
    const id = selected, token = sequence, title = titleInput.value, content = richEditor.read();
    saving = (async () => {
      try {
        await invoke('saveNote', { id, title, content, expected_base_version: current.server_version, base_title: current.title, base_content: current.content });
        saved = token; error = null;
        if (selected === id) current = { ...current, title, content, text:window.RichUI.text(content), status: title.trim() ? 'pending' : 'invalid' };
      } catch (e) { error = e.message; api?.notify(e.message); throw e; }
      finally { saving = null; status(); }
    })();
    await saving;
    if (pending()) return flush();
  }
  function input() { if(richEditor&&titleInput){const value={title:titleInput.value,content:richEditor.read()};if(JSON.stringify(value)!==JSON.stringify(localHistory[historyPosition])){localHistory=localHistory.slice(0,historyPosition+1);localHistory.push(value);if(localHistory.length>100)localHistory.shift();historyPosition=localHistory.length-1;}}sequence++; error = null; clearTimeout(timer); timer = setTimeout(() => void flush().catch(() => {}), 500); status(); }
  async function select(id) {
    try { const needsRefresh=pending()||Boolean(saving); await flush(); selected = id; current = null; if(needsRefresh)await api.refresh();else render(host.parentElement,view,api); }
    catch { status(); }
  }
  async function create() {
    try { await flush(); const row = await invoke('saveNote', { title: '', text: '' }); selected = row.id; current = null; await api.refresh(); titleInput?.focus(); }
    catch (e) { api.notify(e.message); }
  }
  async function change(action, payload) {
    await flush(); const result = await invoke(action, payload); if (action === 'copyNote') { selected = result.id; showDeleted = false; current = null; } await api.refresh();
  }
  function build(parent) {
    current = null; titleInput = bodyInput = null;
    richEditor=null;
    host = make('div', undefined, 'notes-workspace');
    const sidebar = make('section', undefined, 'card notes-sidebar'), header = make('div', undefined, 'section-head');
    header.append(make('h2', '随手记'), button('＋ 新建', create, 'primary')); sidebar.append(header, make('p', '不连接服务器也能写。停笔后自动保存在这台电脑。', 'small'));
    deletedToggle=button('已删除笔记', async () => { await flush(); showDeleted = !showDeleted; selected = null; current = null; render(parent, view, api); });sidebar.append(deletedToggle);listCount=make('p','','small');sidebar.append(listCount);
    searchInput=make('input');searchInput.placeholder='搜索本机标题、正文、图片说明';searchInput.setAttribute('aria-label','搜索随手记');searchInput.value=query;searchInput.oninput=()=>{query=searchInput.value;render(parent,view,api);};sidebar.append(searchInput,make('p','检索本机已保存内容，离线时不包含尚未同步的远端笔记。','small'));
    listRows.clear();list = make('div', undefined, 'notes-list'); sidebar.append(list);
    editor = make('section', undefined, 'card note-editor'); host.append(sidebar, editor); parent.replaceChildren(host);
  }
  function render(parent, snapshot, context) {
    api = context; view = snapshot;
    if (!host || !parent.contains(host)) build(parent);
    const rows = snapshot.notes ?? [], visible = rows.filter(row => Boolean(row.deleted) === showDeleted && (!query||((row.title+'\n'+window.RichUI.text(row.content)).toLocaleLowerCase().includes(query.toLocaleLowerCase()))));
    if (!selected || !rows.some(row => row.id === selected)) { selected = visible[0]?.id; current = null; }
    listCount.textContent=`${visible.length} 篇 · ${showDeleted?"已删除":"本机笔记"}`;deletedToggle.textContent=showDeleted?"返回正常笔记":"查看已删除笔记";const visibleIds=new Set(visible.map(r=>r.id));for(const [id,item]of listRows)if(!visibleIds.has(id)){item.element.remove();listRows.delete(id);}
    let position=0;
    for(const row of visible){
      const caption=row.editable?names[row.status]:'未知格式 · 完整保留 · 只读',excerpt=window.RichUI.text(row.content).replace(/\s+/g,' ').slice(0,100)||'还没有正文',signature=JSON.stringify([row.title,caption,excerpt]);
      let item=listRows.get(row.id);if(!item){item={element:button('',()=>select(row.id)),signature:null};listRows.set(row.id,item);}
      const n=item.element;if(item.signature!==signature){n.replaceChildren(make('strong',row.title||'未命名笔记'),make('span',caption,'small'),make('span',excerpt,'note-excerpt'));item.signature=signature;}
      n.className=row.id===selected?'note-selected':'';n.setAttribute('aria-current',String(row.id===selected));if(list.children[position]!==n)list.insertBefore(n,list.children[position]??null);position++;
    }
    for(const n of [...list.children].slice(position))n.remove();
    if(!visible.length)list.append(make('p',showDeleted?'暂无已删除笔记。':'新建一条灵感，文字会留在本机。','small'));
    const row = rows.find(item => item.id === selected);
    if (!row) { editor.replaceChildren(make('p', '选择或新建一条笔记。', 'small')); titleInput = bodyInput = null; return; }
    const changed = !current || current.id !== row.id || current.editable !== row.editable || current.deleted !== row.deleted;
    if (changed && !pending()) {
      editor.replaceChildren(); titleInput = bodyInput = null; sequence = saved = 0; error = null;
      saveLabel = make('p', '', 'note-save-state');saveLabel.setAttribute('role','status'); editor.append(saveLabel);
      if (row.editable && !row.deleted) {
        titleInput = make('input'); titleInput.type = 'text'; titleInput.id = 'note-title'; titleInput.maxLength = 500; titleInput.placeholder = '给这条灵感起个标题'; titleInput.setAttribute('aria-label', '笔记标题');
        richEditor=window.RichUI.editor(row.content,input);titleInput.oninput=input;titleInput.onblur=()=>void flush().catch(()=>{});
        editor.append(titleInput,richEditor.root);bodyInput=richEditor.root.querySelector('#note-body');
        localHistory=[{title:row.title,content:structuredClone(row.content)}];historyPosition=0;
        const localUndo=step=>{const pos=historyPosition+step;if(pos<0||pos>=localHistory.length)return;historyPosition=pos;const value=localHistory[pos];titleInput.value=value.title;richEditor.setContent(value.content);sequence++;clearTimeout(timer);timer=setTimeout(()=>void flush().catch(()=>{}),500);status();};
        editor.append(button('撤销本机编辑',()=>localUndo(-1)),button('重做本机编辑',()=>localUndo(1)),button('查看排版',()=>{const dialog=make('dialog');dialog.append(window.RichUI.preview(richEditor.read(),api),button('关闭预览',()=>dialog.close()));document.body.append(dialog);dialog.onclose=()=>dialog.remove();dialog.showModal();}));

      } else {
        richEditor=null;editor.append(make('h2',row.title||'未命名笔记'),window.RichUI.preview(row.content,api));
      }
      details = make('div', undefined, 'note-conflict'); controls = make('div', undefined, 'row-actions'); editor.append(details, controls);
    }
    if (!pending()) { current=row;if(titleInput&&richEditor){if(titleInput.value!==row.title)titleInput.value=row.title;if(JSON.stringify(richEditor.read())!==JSON.stringify(row.content)){richEditor.setContent(row.content);localHistory=[{title:row.title,content:structuredClone(row.content)}];historyPosition=0;}} }
    status(); details.replaceChildren(); controls.replaceChildren();
    if (row.conflict) {
      details.append(make('h3', '两份内容都保留了，请核对后选择'), make('p', row.conflict.kind === 'branch_changed' ? '服务器历史发生变化，旧修改尚未重新发送。' : '另一台设备或之前的操作改变了此笔记。', 'small'));
      const remote = row.conflict.record;
      if (remote) details.append(make('strong', '服务器版本：' + remote.title + (remote.deleted ? '（已删除）' : '')), window.RichUI.preview(remote.content,api));
      if ((!row.inflight || row.conflict.kind === 'branch_changed') && row.editable && row.remote_editable !== false && !remote?.deleted) controls.append(button('核对后保留本机内容', () => api.ask('保留这份本机内容？', '将以已展示的服务器版本为基准提交新修改。原命令和回执仍保留。', () => change('resolveNote', { id: row.id, action: 'keep_local', review_token: row.review_token }).catch(e => api.notify(e.message)))));
      if(row.remote_editable===false)details.append(make('p','服务器版本已有格式，本机文字可另存副本，不能用纯文本覆盖其格式。','small'));
      if ((!row.inflight || row.conflict.kind === 'branch_changed') && remote) controls.append(button('采用服务器内容', () => api.ask('采用服务器内容？', '当前本机修改会结束待同步状态；之前的命令历史保留。你也可以先保存一份副本。', () => change('resolveNote', { id: row.id, action: 'use_remote', review_token: row.review_token }).catch(e => api.notify(e.message)))));
    }
    if(row.deleted&&row.editable)controls.append(button('恢复这篇笔记',()=>api.ask('恢复原笔记？','恢复保留原标识和资料引用；将在线恢复已展示的墓碑版本，保留原标识和资料引用；服务器有更新时拒绝覆盖。',()=>change('restoreNote',{id:row.id,base_version:row.server_version}).catch(e=>api.notify(e.message)))));
    if (row.editable) controls.append(button(row.deleted ? '恢复为新副本' : '另存副本', () => change('copyNote', { id: row.id }).catch(e => api.notify(e.message))));
    if (row.editable && !row.deleted) controls.append(button('删除', () => api.ask('删除这条笔记？', '笔记将保留在已删除列表，可恢复原记录或另存副本。删除会自动同步，不删除图片和资料。', () => change('deleteNote', { id: row.id }).catch(e => api.notify(e.message))), 'danger'));
    if(!row.deleted)controls.append(button('关联资料',()=>window.RelationsUI.open(row.id,view,{...api,act:async(action,payload)=>{try{await change(action,payload);return true;}catch(e){api.notify(e.message);return false;}}})));
    const receipts=view.queue.filter(q=>q.state==='acked'&&q.command.entity_id===row.id&&q.receipt?.undo_until>Date.now()&&!q.receipt.undone);const undone=new Set(view.operations.filter(o=>o.kind==='undo'&&o.status==='completed').map(o=>o.key.slice(5)));const last=receipts.filter(q=>!undone.has(q.command.command_id)).at(-1);if(last)controls.append(button('撤销最近服务器操作（72小时）',()=>api.ask('撤销已提交版本？','这是撤销服务器业务操作；已有新版本时不会覆盖。当前输入会先保存。',()=>change('undo',{commandId:last.command.command_id}).catch(e=>api.notify(e.message)))));
    controls.append(button('立即保存到本机', () => flush().then(() => api.refresh()).catch(() => {})));
  }
  window.NotesUI = { render, flush, select, hasPending: pending, visible:()=>({id:selected,title:titleInput?.value??current?.title,text:richEditor?window.RichUI.text(richEditor.read()):current?.text,content:richEditor?.read()??current?.content}), testFill(title,content){titleInput.value=title;titleInput.dispatchEvent(new Event('input'));richEditor.testFill(content);} };
  window.addEventListener('blur', () => void flush().catch(() => {}));
  
})();

