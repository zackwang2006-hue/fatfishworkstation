import { Connection } from './connection.mjs';
import { randomUUID, createHash } from 'node:crypto';
import { OfflineQueue, ServerCache, validateEvent, expandEvents, validatePayload, validateRecord, recordType } from './shared.mjs';
import { validateBaseUrl } from './vault.mjs';
import { LocalDatabase, commandChecksum } from './local-database.mjs';
import { imageIds } from './rich-note.mjs';
import { NoteDrafts } from './note-drafts.mjs';
import { LifeDrafts } from './life-drafts.mjs';
import { billQuery } from './bill-query.mjs';
import { BillDrafts } from './bill-drafts.mjs';
import { BillImports } from './bill-imports.mjs';
import { ChatClient } from './chat-client.mjs';
import { AgentClient } from './agent-client.mjs';
import { MemoryClient } from './memory-client.mjs';
import { VoiceClient } from './voice-client.mjs';
const lifeImages = content => (content?.photos??[]).map(p=>p.attachment_id);

const defaults = { baseUrl: 'http://127.0.0.1:4180', theme: 'ocean', closeToTray: true, notificationsEnabled: false };
const copy = value => structuredClone(value);
const code = error => /^[A-Z][A-Z0-9_]{1,80}$/.test(error?.code ?? error?.message ?? '') ? (error.code ?? error.message) : 'NETWORK_OR_STORAGE_ERROR';
const titleOf = title => { if (typeof title !== 'string' || !title.trim() || title.trim().length > 500) throw Error('INVALID_TITLE'); return title.trim(); };
const editable = value => { try { return ['basic', 'event'].includes(recordType(value)); } catch { return false; } };
const fullySupported = value => { try { validatePayload({...value,title:value.title||'记录'}); return ['basic','event','note','relation','life_node','achievement','bill_account','bill_entry'].includes(recordType(value)); } catch { try { validateRecord(value); return true; } catch { return false; } } };
const requireEditor = value => { if (!editable(value)) throw Error('ENTITY_EDITOR_UNAVAILABLE'); };
function validateReceiptRecords(receipt) {
  if (receipt?.records !== undefined && !Array.isArray(receipt.records)) throw Error('INVALID_RECEIPT');
  if (receipt?.record) validateRecord(receipt.record);
  if (receipt?.current) validateRecord(receipt.current);
  for (const record of receipt?.records ?? []) validateRecord(record);
  if (receipt?.details?.current) validateRecord(receipt.details.current);
}

export class DesktopController {
  #serial = Promise.resolve();
  #metaSerial = Promise.resolve();
  #operationSerial = Promise.resolve();
  #network = null;
  #resolution = null;
  static async open({ dataDir, vault, notify = () => {}, fetcher = fetch }) {
    const self = new DesktopController();
    self.vault = vault; self.notify = notify; self.fetcher = fetcher;
    self.local = await LocalDatabase.open({ directory: dataDir });
    try {
    self.queue = await OfflineQueue.open({ storage: self.local.adapter('queue') });
    self.cache = await ServerCache.open({ storage: self.local.adapter('cache') });
    self.metaStorage = self.local.adapter('meta');
    self.meta = await self.metaStorage.load() ?? { version: 1, settings: defaults, operations: [], resolutions: [], proposals: [], lastSync: null };
    if (self.meta.version !== 1 || !Array.isArray(self.meta.operations) || !Array.isArray(self.meta.resolutions) || !Array.isArray(self.meta.proposals)) throw Error('INVALID_DESKTOP_FILE');
    self.meta.settings = { ...defaults, ...self.meta.settings, baseUrl: validateBaseUrl(self.meta.settings.baseUrl) };
    self.meta.commandScopes ??= {};
    for (const row of self.queue.list()) self.meta.commandScopes[row.command.command_id] ??= self.meta.settings.baseUrl;
    for (const operation of self.meta.operations) operation.server_scope ??= self.meta.settings.baseUrl;
    await self.metaStorage.save(self.meta);
    self.status = { online: false, syncing: false, lastSync: self.meta.lastSync, error: null };
    const today = Math.floor((Date.now() + 8 * 3600000) / 86400000) * 86400000 - 8 * 3600000;
    self.scheduleRange = { from: today, to: today + 31 * 86400000 };
    self.notes = new NoteDrafts({ database: self.local, cache: self.cache, scope: () => self.meta.settings.baseUrl, origin: command => self.meta.commandScopes[command.command_id] ?? self.meta.settings.baseUrl, queue: self.queue, resolutions: () => self.meta.resolutions });
    self.life = new LifeDrafts({ database: self.local.lifeDraftStorage(), cache:self.cache, scope:()=>self.meta.settings.baseUrl, origin:command=>self.meta.commandScopes[command.command_id]??self.meta.settings.baseUrl, queue:self.queue, resolutions:()=>self.meta.resolutions });
    self.bills = new BillDrafts({ database: self.local.billDraftStorage(), cache:self.cache, scope:()=>self.meta.settings.baseUrl, origin:command=>self.meta.commandScopes[command.command_id]??self.meta.settings.baseUrl, queue:self.queue, resolutions:()=>self.meta.resolutions });
    self.billImports = await BillImports.open({ directory:dataDir, context:()=>({epoch:self.cache.epoch,scope:self.meta.settings.baseUrl}), request:(path,body)=>self.#request(path,body), cache:self.cache, drafts:self.bills, notify:()=>self.notify() });
    self.bills.adoptLegacy(); self.bills.acknowledge(self.queue.list());
    self.life.adoptLegacy(); self.life.acknowledge(self.queue.list());
    self.notes.adoptLegacy();
    self.notes.acknowledge(self.queue.list()); self.#replaySyncReceipts();
    for(const operation of self.meta.operations)if(operation.status==='completed'&&operation.server_scope===self.meta.settings.baseUrl&&operation.body?.epoch===self.cache.epoch){ const records=[...(operation.receipt?.record?[operation.receipt.record]:[]),...(operation.receipt?.records??[])];self.notes.acceptRecords(records);self.life.acceptRecords(records);self.bills.acceptRecords(records); }
    self.chat = new ChatClient({database:self.local,context:()=>({scope:self.meta.settings.baseUrl,epoch:self.cache.epoch,configured:self.vault.info(self.meta.settings.baseUrl).configured}),request:(path,body,scope)=>self.#requestFor(scope,path,body),attachments:()=>self.attachments,notify:()=>self.notify()});
    self.agent = new AgentClient({database:self.local,context:()=>{const scope=self.meta.settings.baseUrl,configured=self.vault.info(scope).configured;return{scope,epoch:self.cache.epoch,configured,credential_hash:configured?createHash('sha256').update(self.vault.token(scope)).digest('hex'):null};},request:(path,body,scope)=>self.#requestFor(scope,path,body),notify:()=>self.notify(),syncBusiness:c=>self.refreshAgentBusiness(c),hasLocalChanges:p=>self.#agentLocalPending(p),billGet:input=>self.billImports.action(input),billPage:input=>self.billImports.page(input)});
    self.memory = new MemoryClient({database:self.local,context:()=>{const scope=self.meta.settings.baseUrl,configured=self.vault.info(scope).configured;return{scope,epoch:self.cache.epoch,configured,credential_hash:configured?createHash('sha256').update(self.vault.token(scope)).digest('hex'):null};},request:(path,body,scope)=>self.#requestFor(scope,path,body),notify:()=>self.notify()});
    self.voiceContext=()=>{const scope=self.meta.settings.baseUrl,configured=self.vault.info(scope).configured;return {scope,epoch:self.cache.epoch,configured,credential_hash:configured?createHash('sha256').update(self.vault.token(scope)).digest('hex'):null};};
    self.voice = new VoiceClient({database:self.local,context:self.voiceContext,request:(path,body,binding,options)=>self.#voiceRequest(path,body,binding,options),chat:self.chat,notify:()=>self.notify()});
    return self;
    } catch (error) { self.local.close(); throw error; }
  }
  async close() { await this.voice?.close(); await this.memory?.close(); await this.agent?.close(); await this.chat?.close(); await this.#operationSerial; await this.#resolution?.catch(() => {}); await this.#network?.catch(() => {}); await this.#serial; await this.#metaSerial; await this.billImports?.drain(); this.local.close(); }
  #meta(change) {
    const result = this.#metaSerial.then(async () => { const next = copy(this.meta); change(next); await this.metaStorage.save(next); this.meta = next; });
    this.#metaSerial = result.catch(() => {}); return result;
  }
  #run(action) {
    const result = this.#serial.then(async () => { try { await action(); return this.snapshot(); } finally { this.notify(); this.onLocalChange?.(); } });
    this.#serial = result.catch(() => {}); return result;
  }
  #exclusiveNetwork(action) {
    if (this.#resolution) return this.#resolution.catch(() => {}).then(() => this.#exclusiveNetwork(action));
    this.#resolution = (async () => { await this.#network?.catch(() => {}); return action(); })().finally(() => { this.#resolution = null; });
    return this.#resolution;
  }
  #onlineRun(action) {
    const result = this.#operationSerial.then(() => this.#exclusiveNetwork(async () => { try { await action(); return this.snapshot(); } finally { this.notify(); this.onLocalChange?.(); } }));
    this.#operationSerial = result.catch(() => {}); return result;
  }
  async #enqueue(command) {
    const scope = this.notes?.get(command.entity_id)?.server_scope ?? this.life?.get(command.entity_id)?.server_scope ?? this.bills?.get(command.entity_id)?.server_scope ?? this.meta.settings.baseUrl;
    if (!this.meta.commandScopes[command.command_id]) await this.#meta(meta => { meta.commandScopes[command.command_id] = scope; });
    return this.queue.enqueue(command);
  }
  searchRecords({scope,epoch,query='',offset=0,exclude=null,ids=null}) {
    if(scope!==this.meta.settings.baseUrl||epoch!==this.cache.epoch)throw Error('AGENT_HISTORY_CHANGED');
    if(typeof query!=='string'||query.length>500||!Number.isSafeInteger(offset)||offset<0||ids!==null&&(!Array.isArray(ids)||ids.length>1000||ids.some(id=>typeof id!=='string')))throw Error('INVALID_RECORD_QUERY');
    const drafts=[this.notes,this.life,this.bills].flatMap(domain=>domain.db.listDrafts().map(({document:d})=>({id:d.entity_id,title:d.payload.title,type:d.payload.type,deleted:d.deleted,version:d.base_version,updated_at:d.updated_at}))),overrides=new Map(drafts.map(d=>[d.id,d]));
    for(const row of this.queue.list())if(row.state!=='acked'&&!this.meta.resolutions.includes(row.command.command_id)&&row.command.epoch===epoch&&this.meta.commandScopes[row.command.command_id]===scope){const command=row.command;if(command.payload?.type&&!['event','basic'].includes(command.payload.type)||overrides.has(command.entity_id))continue;const old=this.cache.summaries(null,new Set([command.entity_id]))[0];if(old?.type&&!['event','basic'].includes(old.type))continue;const r={id:command.entity_id,title:command.payload?.title??old?.title??'待删除的记录',type:command.payload?.event?'event':old?.type??'basic',deleted:command.action==='delete',version:command.base_version+1,updated_at:row.created_at??0};drafts.push(r);}
    for(const r of drafts)overrides.set(r.id,r);
    if(ids){const wanted=new Set(ids),rows=new Map(this.cache.summaries(null,wanted).map(r=>[r.id,r]));for(const d of drafts)if(wanted.has(d.id))rows.set(d.id,d);return {rows:[...rows.values()]};}
    const match=r=>!r.deleted&&r.type!=='relation'&&r.id!==exclude&&r.title.toLowerCase().includes(query.toLowerCase());
    const matches=[...this.cache.queryIds(r=>!overrides.has(r.id)&&match(r)),...[...overrides.values()].filter(match)].sort((a,b)=>b.updated_at-a.updated_at||a.id.localeCompare(b.id));
    const actual=offset>=matches.length?0:offset,selected=matches.slice(actual,actual+200),summaries=new Map(this.cache.summaries(null,new Set(selected.map(r=>r.id))).map(r=>[r.id,r]));return {total:matches.length,offset:actual,rows:selected.map(r=>overrides.get(r.id)??summaries.get(r.id))};
  }
  queryBills(input) {return billQuery(this,input);}
  readSummaries({scope,epoch}) {if(scope!==this.meta.settings.baseUrl||epoch!==this.cache.epoch)throw Error("AGENT_HISTORY_CHANGED");return this.cache.summaries(["note","life_node","achievement","bill_account","bill_entry"]);}
  readRecord({id,scope,epoch}) { if(scope!==this.meta.settings.baseUrl||epoch!==this.cache.epoch)throw Error("AGENT_HISTORY_CHANGED");return this.cache.get(id); }
  snapshot({page} = {}) {
    const focused = ["首页","账单","随手记","人生地图","我的成就","新对话","设置","日程计划"].includes(page);
    const types = focused ? ["basic","event","relation"] : undefined;
    const showNotes = !focused || page === "随手记", showBills = !focused, showLife = !focused || ["人生地图","我的成就"].includes(page);
    const awaitingBills=this.billImports.awaitingRecordIds();
    const entries = this.queue.list(), rows = new Map(this.cache.list({ includeDeleted: true, types }).map(row => [row.id, { ...row, localState: 'synced' }]));
    // Acknowledged writes remain visible if the following pull was interrupted.
    for (const row of entries) if (row.state === 'acked' && row.command.epoch === this.cache.epoch && this.meta.commandScopes[row.command.command_id] === this.meta.settings.baseUrl && !row.receipt?.undone) {
      const record = row.receipt?.record, current = record && rows.get(record.id);
      if (record && (!current || record.version > current.version)) rows.set(record.id, { ...record, localState: 'synced' });
    }
    for (const operation of this.meta.operations) if (operation.status === 'completed' && operation.body?.epoch === this.cache.epoch && operation.server_scope === this.meta.settings.baseUrl) {
      for (const record of [...(operation.receipt?.record?[operation.receipt.record]:[]),...(operation.receipt?.records??[])]) {
        const current = rows.get(record.id);
        if (!current || record.version > current.version) rows.set(record.id, { ...record, localState: 'synced' });
      }
    }
    // A retried receipt can acknowledge historical content already undone elsewhere.
    // Keep it readable, but never schedule reminders from a version known to be obsolete.
    for (const row of entries) if (row.command.epoch === this.cache.epoch && this.meta.commandScopes[row.command.command_id] === this.meta.settings.baseUrl && row.receipt?.undone && row.receipt.record) {
      const current = rows.get(row.receipt.record.id);
      if (current && current.version <= row.receipt.record.version) rows.set(current.id, { ...current, awaitingRefresh: true });
    }
    for (const row of entries) if (row.state !== 'acked' && !this.meta.resolutions.includes(row.command.command_id)) {
      const command = row.command, current = rows.get(command.entity_id);
      rows.set(command.entity_id, { ...(current ?? {}), id: command.entity_id,
        title: command.payload.title ?? current?.title ?? '待删除的记录', version: command.base_version + 1,
        ...copy(command.payload),
        deleted: command.action === 'delete', localState: row.state, localCommandId: command.command_id,
        oldEpoch: command.epoch !== this.cache.epoch || this.meta.commandScopes[command.command_id] !== this.meta.settings.baseUrl });
    }
    const records = [...rows.values()].filter(row => !row.deleted || row.localState !== 'synced').map(row => ({ ...row, recordType: recordType(row), editorAvailable: editable(row) }));
    let timeline = [], timelineError = null;
    try { timeline = expandEvents(records, this.scheduleRange); }
    catch (error) { timelineError = code(error); }
    const countRows=new Map(this.cache.summaries(["note","life_node","achievement","bill_account","bill_entry"]).map(r=>[r.id,r]));for(const r of records)countRows.set(r.id,r);
    return { page, recordCount:[...countRows.values()].filter(r=>!r.deleted).length, serverRecordCount:this.cache.count(), settings: copy(this.meta.settings), credentials: this.vault.info(this.meta.settings.baseUrl), status: copy(this.status),
      epoch: this.cache.epoch, cursor: this.cache.cursor, records, chat:this.chat?.snapshot()??null, agent:this.agent?.snapshot()??null, memory:this.memory?.snapshot()??null, voice:this.voice?.snapshot()??null, capabilities: copy(this.capabilities ?? null), serverRecords: [...this.cache.list({ includeDeleted: true, types: focused ? types : undefined }),...(focused ? this.cache.summaries(["note","life_node","achievement"]) : []),...(focused ? (showBills ? this.cache.list({includeDeleted:true,types:["bill_account","bill_entry"]}) : []) : [])].map(r=>awaitingBills.has(r.id)?{...r,awaitingRefresh:true}:r),
      scheduleRange: copy(this.scheduleRange), timeline, timelineError, notes: showNotes ? this.notes.list() : [], life: showLife ? this.life.list() : [], bills: (showBills ? this.bills.list() : []).map(r=>awaitingBills.has(r.id)?{...r,awaitingRefresh:true}:r), billImports:this.billImports.snapshot(),
      queue: entries.map(row => ({ ...row, resolved: this.meta.resolutions.includes(row.command.command_id), editorAvailable: this.#editableMutation(row.command) })),
      proposals: this.meta.proposals.map(row => ({ ...copy(row), editorAvailable: row.mutations?.every(mutation => this.#editableMutation(mutation)) ?? false })), operations: this.meta.operations.map(row => ({ ...copy(row), editorAvailable: this.#editableOperation(row) })), pendingCount: entries.filter(row => row.state !== 'acked' && !this.meta.resolutions.includes(row.command.command_id)).length };
  }
  #editableMutation(mutation) {
    const current = this.cache.get(mutation.entity_id);
    if (mutation.action !== 'delete') return fullySupported(mutation.payload) && (!current || fullySupported(current));
    if (current) return fullySupported(current);
    // A local create/update can precede a delete before either has entered the cache.
    const entries = this.queue.list(), index = entries.findIndex(row => row.command.command_id === mutation.command_id);
    const prior = entries.slice(0, index < 0 ? entries.length : index).filter(row => row.command.entity_id === mutation.entity_id && row.command.epoch === (mutation.epoch ?? this.cache.epoch) && row.command.base_version < mutation.base_version && row.command.action !== 'delete' && !this.meta.resolutions.includes(row.command.command_id)).at(-1);
    return Boolean(prior && fullySupported(prior.command.payload));
  }
  #editableOperation(operation) {
    if(operation.kind==='bill_restore')return Boolean(this.bills.list().find(n=>operation.path===`/v1/records/${encodeURIComponent(n.id)}/restore`&&n.editable));
    if(operation.kind==='life_branch')return operation.body?.expected?.every(r=>typeof r.id==='string'&&Number.isSafeInteger(r.version))??false;
    if(operation.kind==='life_restore')return Boolean(this.life.list().find(n=>operation.path===`/v1/records/${encodeURIComponent(n.id)}/restore`&&n.editable));
    if(operation.kind==='restore')return operation.receipt?.record?fullySupported(operation.receipt.record):Boolean(this.notes.list().find(n=>operation.path===`/v1/records/${encodeURIComponent(n.id)}/restore`&&n.editable));
    if (operation.kind === 'proposal') return operation.body?.mutations?.every(mutation => this.#editableMutation(mutation)) ?? false;
    if (operation.kind === 'decision') {
      const proposal = this.meta.proposals.find(row => operation.path === `/v1/proposals/${row.id}/decision`);
      return proposal?.mutations?.every(mutation => this.#editableMutation(mutation)) ?? false;
    }
    if (operation.kind === 'undo') {
      const target = operation.path?.match(/^\/v1\/commands\/([^/]+)\/undo$/)?.[1];
      const receipt = this.queue.list().find(row => row.command.command_id === target)?.receipt ?? this.meta.operations.find(row => row.receipt?.command_id === target)?.receipt;
      return Boolean(receipt) && [...(receipt.record ? [receipt.record] : []), ...(receipt.records ?? [])].every(fullySupported);
    }
    return false;
  }
  async #request(path, body) { return this.#requestFor(this.meta.settings.baseUrl,path,body); }
  async #voiceRequest(path,body,binding,options={}) {
    const guard=()=>{const now=this.voiceContext();if(!now.configured||['scope','epoch','credential_hash'].some(k=>now[k]!==binding[k]))throw Error('VOICE_IDENTITY_CHANGED');};guard();
    const response=await this.fetcher(binding.scope+path,{method:options.method??(body===undefined?'GET':'POST'),redirect:'error',headers:{Authorization:'Bearer '+this.vault.token(binding.scope),'X-Jingjing-Protocol':'4',...(body===undefined?{}:{'Content-Type':options.audio?'audio/wav':'application/json'})},body:body===undefined?undefined:options.audio?body:JSON.stringify(body),signal:AbortSignal.timeout(20000)});guard();
    const reader=response.body?.getReader();if(!reader)throw Error('INVALID_VOICE_RESPONSE');const chunks=[];let size=0;
    try{for(;;){const part=await reader.read();guard();if(part.done)break;size+=part.value.byteLength;if(size>524288){await reader.cancel();throw Error('INVALID_VOICE_RESPONSE');}chunks.push(Buffer.from(part.value));}}finally{reader.releaseLock();}
    let data;try{data=JSON.parse(Buffer.concat(chunks).toString('utf8'));}catch{throw Error('INVALID_VOICE_RESPONSE');}if(!response.ok)throw Object.assign(Error(data.error??'VOICE_NETWORK_UNAVAILABLE'),{code:data.error??'VOICE_NETWORK_UNAVAILABLE',status:response.status});return data;
  }
  voiceState(){return this.voice.state();}
  voiceBegin(input){return this.voice.begin(input);}
  voiceSubmit(input){return this.voice.submit(input);}
  voiceRefresh(input){return this.voice.refresh(input);}
  voiceContinue(input){return this.voice.continue(input);}
  voiceCancel(input){return this.voice.cancel(input);}
  voiceAbandon(input){return this.voice.abandon(input);}
  voiceEdit(input){return this.voice.edit(input);}
  voiceReview(input){return this.voice.review(input);}
  voiceConsume(input){return this.voice.consume(input);}
  voiceRetained(){return this.voice.retained();}
  async #requestFor(url,path,body) {
    const response = await this.fetcher(url + path, { method: body === undefined ? 'GET' : 'POST', redirect: 'error',
      headers: { Authorization: `Bearer ${this.vault.token(url)}`, 'X-Jingjing-Protocol': '4', ...(body === undefined ? {} : { 'Content-Type': 'application/json' }) },
      body: body === undefined ? undefined : JSON.stringify(body), signal: AbortSignal.timeout(10000) });
    const data = await response.json();
    if (!response.ok) throw Object.assign(new Error(data.error ?? 'SERVER_ERROR'), { code: data.error ?? 'SERVER_ERROR', status: response.status });
    return data;
  }
  async #pull() {
    const result = await this.cache.pull(({ epoch, cursor, limit }) => this.#request('/v1/sync/pull?' + new URLSearchParams({ cursor, limit, ...(epoch ? { epoch } : {}) })), { maxPages: 10000 });
    if (result.has_more) throw Error('SYNC_PAGING_LIMIT');
  }
  async #checkCapabilities() {
    let value;
    try { value = await this.#request('/v1/capabilities'); }
    catch (error) { if ([404, 501].includes(error.status)) throw Error('SERVER_PROTOCOL_UNSUPPORTED'); throw error; }
    if (value?.protocol_version !== 4 || value.min_protocol_version !== 4 || !value.record_types || ['basic', 'event', 'note', 'relation', 'life_node', 'achievement', 'bill_account', 'bill_entry'].some(type => value.record_types[type] !== 1)) throw Error('SERVER_PROTOCOL_UNSUPPORTED');
    this.capabilities = copy(value);
  }
  async #refresh() {
    await this.#pull();
    const proposals = [], seen = new Set(), epoch = this.cache.epoch; let cursor = 0;
    for (let pageIndex = 0; ; pageIndex++) {
      if (pageIndex >= 10000) throw Error('PROPOSAL_PAGING_LIMIT');
      const page = await this.#request('/v1/proposals?' + new URLSearchParams({ cursor, limit: 100, epoch }));
      if (typeof page?.epoch !== 'string' || !page.epoch) throw Error('INVALID_PROPOSAL_PAGE');
      if (page.epoch !== epoch || this.cache.epoch !== epoch) throw Error('SYNC_RESET_REQUIRED');
      if (!Number.isSafeInteger(page.cursor) || page.cursor < cursor || typeof page.has_more !== 'boolean' || !Array.isArray(page.proposals) || page.proposals.length > 100 ||
        (page.proposals.length ? page.cursor <= cursor : page.cursor !== cursor || page.has_more)) throw Error('INVALID_PROPOSAL_PAGE');
      for (const proposal of page.proposals) {
        if (!proposal || typeof proposal.id !== 'string' || !proposal.id || seen.has(proposal.id) || !Array.isArray(proposal.mutations) || !proposal.mutations.length ||
          !['pending', 'completed', 'cancelled', 'expired', 'undone'].includes(proposal.status) || !Number.isSafeInteger(proposal.expires_at) || proposal.expires_at < 0 || !Object.hasOwn(proposal, 'result') || Object.keys(proposal).some(key => !['id', 'status', 'mutations', 'expires_at', 'result'].includes(key))) throw Error('INVALID_PROPOSAL_PAGE');
        for (const mutation of proposal.mutations) {
          if (!mutation || typeof mutation.entity_id !== 'string' || !mutation.entity_id || !Number.isSafeInteger(mutation.base_version) || mutation.base_version < 0 || !['create', 'update', 'delete'].includes(mutation.action) || Object.keys(mutation).some(key => !['entity_id', 'base_version', 'action', 'payload'].includes(key))) throw Error('INVALID_PROPOSAL_PAGE');
          validatePayload(mutation.payload, { action: mutation.action });
        }
        validateReceiptRecords(proposal.result); seen.add(proposal.id); proposals.push(copy(proposal));
      }
      cursor = page.cursor; if (!page.has_more) break;
    }
    await this.#meta(meta => { meta.proposals = proposals; meta.lastSync = new Date().toISOString(); });
    this.status.online = true; this.status.error = null; this.status.lastSync = this.meta.lastSync;
  }
  #replaySyncReceipts() {
    if(this.meta.syncReceipts!==undefined&&!Array.isArray(this.meta.syncReceipts))throw Error('INVALID_RECEIPT_JOURNAL');
    const entries=[];for(const saved of this.meta.syncReceipts??[]){const entry=this.queue.list().find(e=>e.command.command_id===saved.command_id);if(!entry||saved.checksum!==commandChecksum(entry.command)||!['conflict','failed'].includes(saved.receipt?.status)||saved.receipt.command_id!==saved.command_id||saved.epoch!==entry.command.epoch||saved.server_scope!==this.meta.commandScopes[saved.command_id])throw Error('INVALID_RECEIPT_JOURNAL');validateReceiptRecords(saved.receipt);if(saved.epoch===this.cache.epoch&&saved.server_scope===this.meta.settings.baseUrl)entries.push({...entry,receipt:saved.receipt});}
    this.notes.acknowledge(entries);this.life.acknowledge(entries);this.bills.acknowledge(entries);
  }
  async #pushInOrder({ commands }) {
    this.notes.acknowledge(this.queue.list()); this.life.acknowledge(this.queue.list()); this.bills.acknowledge(this.queue.list());
    const results = [], outcomes = new Map(), entries = this.queue.list(), draftReceipts = new Map();
    const relationEntities=new Set([...this.cache.list({includeDeleted:true}).filter(r=>r.type==='relation').map(r=>r.id),...entries.filter(e=>e.command.payload.type==='relation').map(e=>e.command.entity_id)]);
    const lifeRows=new Map(this.life.list().map(r=>[r.id,r]));
    const depth=id=>{let d=0,r=lifeRows.get(id),seen=new Set();while(r?.type==='life_node'&&r.content.parent_id&&!seen.has(r.id)){seen.add(r.id);d++;r=lifeRows.get(r.content.parent_id);}return d;};
    const rank=c=>relationEntities.has(c.entity_id)?10002:c.action==='delete'?10003:c.payload.type==='life_node'?depth(c.entity_id):10001;
    for (const command of [...commands].sort((a,b)=>rank(a)-rank(b))) {
      if ((this.meta.quarantined??[]).includes(command.command_id) || this.meta.commandScopes[command.command_id] !== this.meta.settings.baseUrl) {
        results.push({ command_id: command.command_id, status: 'failed', error: 'SYNC_RESET_REQUIRED' }); outcomes.set(command.command_id, 'failed'); continue;
      }
      if (this.meta.resolutions.includes(command.command_id)) {
        const receipt = { command_id: command.command_id, status: 'failed', error: 'SUPERSEDED_BY_REVIEW' };
        results.push(receipt); outcomes.set(command.command_id, receipt.status); continue;
      }
      const known=(this.meta.syncReceipts??[]).find(r=>r.command_id===command.command_id&&r.server_scope===this.meta.settings.baseUrl&&r.epoch===command.epoch);if(known){if(known.checksum!==commandChecksum(command))throw Error('INVALID_RECEIPT_JOURNAL');results.push(copy(known.receipt));outcomes.set(command.command_id,known.receipt.status);continue;}
      if (!this.#editableMutation(command) && !this.notes.owns(command) && !this.life.owns(command) && !this.bills.owns(command)) {
        const receipt = { command_id: command.command_id, status: 'failed', error: 'ENTITY_EDITOR_UNAVAILABLE' };
        results.push(receipt); outcomes.set(command.command_id, receipt.status); continue;
      }
      const position = entries.findIndex(row => row.command.command_id === command.command_id);
      const blocked = entries.slice(0, position).some(row => row.command.entity_id === command.entity_id &&
        !this.meta.resolutions.includes(row.command.command_id) && row.state !== 'acked' && outcomes.get(row.command.command_id) !== 'completed');
      if (blocked) {
        const receipt = { command_id: command.command_id, status: 'failed', error: 'DEPENDENCY_BLOCKED' };
        results.push(receipt); outcomes.set(command.command_id, receipt.status); continue;
      }
      // Chained offline versions are valid only after the preceding local write succeeds.
      // Sending each result in order prevents a later command matching an unrelated version after a conflict.
      if(command.payload.type==='life_node'&&command.action!=='delete'&&command.payload.content.parent_id){const id=command.payload.content.parent_id,record=results.findLast(r=>r.status==='completed'&&r.record?.id===id)?.record??this.cache.get(id);if(!record||record.deleted||record.type!=='life_node')throw Error('LIFE_PARENT_DEPENDENCY_PENDING');}
      if(command.payload.type==='bill_entry'&&command.action!=='delete'){const content=command.payload.content;for(const id of [content.account_id,content.counter_account_id,content.related_entry_id].filter(Boolean)){const record=results.findLast(r=>r.status==='completed'&&r.record?.id===id)?.record??this.cache.get(id);if(!record||record.deleted)throw Error('BILL_DEPENDENCY_PENDING');}}
      if(command.payload.type==='relation'&&command.action!=='delete'){const content=command.payload.content;const known=id=>this.cache.get(id)&&!this.cache.get(id).deleted||results.some(r=>r.status==='completed'&&r.record?.id===id&&!r.record.deleted);if(!known(content.source_id)||content.target.kind==='record'&&!known(content.target.id)||content.target.kind==='attachment'&&!this.attachments?.ready(content.target.id))throw Error('ATTACHMENT_OR_RECORD_DEPENDENCY_PENDING');}
      const response = await this.#request('/v1/sync/push', { commands: [command] });
      const receipt = response?.results?.[0];
      if (response?.results?.length !== 1 || receipt?.command_id !== command.command_id || !['completed', 'conflict', 'failed'].includes(receipt.status)) throw Error('INVALID_PUSH_RESPONSE');
      validateReceiptRecords(receipt);
      try { const draft = (this.bills.get(command.entity_id)?this.bills:this.life.get(command.entity_id)?this.life:this.notes).previewReceipt(command, receipt, draftReceipts.get(command.entity_id)); if (draft) draftReceipts.set(command.entity_id, draft); }
      catch { throw Error('INVALID_PUSH_RESPONSE'); }
      if(receipt.status==='completed')await this.queue.ack(receipt);
      else{await this.#meta(meta=>{meta.syncReceipts??=[];const prior=meta.syncReceipts.find(r=>r.command_id===command.command_id);if(prior){if(prior.checksum!==commandChecksum(command)||commandChecksum(prior.receipt)!==commandChecksum(receipt))throw Error('INVALID_RECEIPT_JOURNAL');}else meta.syncReceipts.push({command_id:command.command_id,checksum:commandChecksum(command),server_scope:meta.commandScopes[command.command_id],epoch:command.epoch,receipt:copy(receipt)});});this.#replaySyncReceipts();}
      results.push(receipt); outcomes.set(command.command_id, receipt.status);
    }
    return { results };
  }
  sync() {
    if (this.#resolution) return this.#resolution.then(() => this.sync());
    if (this.#network) return this.#network;
    this.#network = (async () => {
      this.status.syncing = true; this.notify();
      try {
        await this.#checkCapabilities();
        const unbound = this.queue.list().filter(row => !this.meta.commandScopes[row.command.command_id]);
        if (unbound.length) await this.#meta(meta => { for (const row of unbound) meta.commandScopes[row.command.command_id] = meta.settings.baseUrl; });
        await this.billImports.prepareSync();
        await this.#pull();
        this.notes.adoptLegacy(); this.notes.acknowledge(this.queue.list()); this.notes.reconcile();
        this.bills.adoptLegacy(); this.life.adoptLegacy(); this.life.acknowledge(this.queue.list()); this.bills.acknowledge(this.queue.list()); this.life.reconcile(); this.bills.reconcile();this.#replaySyncReceipts();
        for(const operation of this.meta.operations.filter(o=>['restore','life_restore','life_branch','bill_restore'].includes(o.kind)&&['pending','uncertain'].includes(o.status)&&o.server_scope===this.meta.settings.baseUrl&&o.body.epoch===this.cache.epoch))await this.#executeOperation(operation);
        const attachmentFailures=this.attachments?await this.attachments.uploadPending():[];if(this.attachments)await this.attachments.refresh();
        for (const command of this.notes.prepare({allowed:draft=>draft.deleted||imageIds(draft.payload.content).every(id=>this.attachments?.ready(id))})) await this.#enqueue(command);
        for(let dependencyRound=0;dependencyRound<1001;dependencyRound++){
        const lifeRecords=new Map(this.life.list().map(r=>[r.id,r])); const lifeDepth=c=>{let r=lifeRecords.get(c.entity_id),d=0,seen=new Set();while(r?.type==='life_node'&&r.content.parent_id&&!seen.has(r.id)){seen.add(r.id);d++;r=lifeRecords.get(r.content.parent_id);}return c.payload.type==='life_node'?d:10001;};
        const parentCanExist=(id,seen=new Set())=>{if(!id)return true;const known=this.cache.get(id);if(!known||known.deleted||known.type!=='life_node')return false;if(seen.has(id))return false;seen.add(id);const parent=lifeRecords.get(id);if(!parent||parent.deleted||parent.type!=='life_node'||parent.conflict)return false;try{validatePayload({title:parent.title,type:parent.type,content_version:parent.content_version,content:parent.content});}catch{return false;}return parentCanExist(parent.content.parent_id,seen);};
        const preparedLife=this.life.prepare({allowed:draft=>draft.deleted||(lifeImages(draft.payload.content).every(id=>this.attachments?.ready(id))&&(draft.payload.type!=='life_node'||parentCanExist(draft.payload.content.parent_id)))}).sort((a,b)=>lifeDepth(a)-lifeDepth(b));for(const command of preparedLife)await this.#enqueue(command);
        const preparedBills=this.bills.prepare({allowed:draft=>draft.deleted||draft.payload.type==='bill_account'||[draft.payload.content.account_id,draft.payload.content.counter_account_id,draft.payload.content.related_entry_id].filter(Boolean).every(id=>{const r=this.cache.get(id),local=this.bills.get(id);return r&&!r.deleted&&(!local||!local.deleted&&!local.conflict&&!local.validation_error);})});for(const command of preparedBills)await this.#enqueue(command);
        let transportError;
        const summary = await this.queue.flush(async body => {
          try { return await this.#pushInOrder(body); }
          catch (error) { transportError = error; throw error; }
        });
        this.notes.acknowledge(this.queue.list()); this.life.acknowledge(this.queue.list()); this.bills.acknowledge(this.queue.list());
        if (summary.retry_pending) throw transportError ?? Error('SYNC_RETRY_PENDING');
        await this.#refresh();
        this.notes.reconcile(); this.life.reconcile(); this.bills.reconcile();
        if(!preparedLife.length&&!preparedBills.length)break;
        }
        if(this.attachments){const cacheFailures=await this.attachments.cacheReferences(this.notes.list().filter(n=>!n.deleted&&(!n.server_scope||(n.server_scope===this.meta.settings.baseUrl&&n.epoch===this.cache.epoch))).flatMap(n=>imageIds(n.content)).concat(this.life.list().filter(n=>!n.deleted&&(!n.server_scope||(n.server_scope===this.meta.settings.baseUrl&&n.epoch===this.cache.epoch))).flatMap(n=>lifeImages(n.content))));if(attachmentFailures?.length||cacheFailures?.length)throw Error('ATTACHMENT_DEPENDENCY_PENDING');}
      } catch (error) { this.status.online = false; this.status.error = code(error); throw error; }
      finally { this.status.syncing = false; this.notify(); }
      return this.snapshot();
    })().finally(() => { this.#network = null; });
    return this.#network;
  }
  saveChatDraft(input) {return this.chat.saveDraft(input);}
  sendChat(input) {const result=this.chat.send(input);this.onChatChange?.();return result;}
  chatAction(input) {const result=this.chat.action(input);this.onChatChange?.();return result;}
  retryChatRequest(input) {this.chat.retryRequest(input);this.onChatChange?.();return this.chat.snapshot();}
  resetChatHistory() {this.chat.resetHistory();this.onChatChange?.();return this.chat.snapshot();}
  retainedChatDrafts(input) {return this.chat.retainedDrafts(input);}
  syncChat() {return this.chat.sync();}
  probeChatProvider(input) {return this.chat.probe(input);}
  retainedAgent(){return this.agent.retained();}
  syncAgent(){return this.agent.sync();}
  prepareAgentReview(input){return this.agent.review(input);}
  agentReviewPage(input){return this.agent.reviewPage(input);}
  agentResults(input){return this.agent.results(input);}
  agentAction(input){const result=this.agent.action(input);this.onAgentChange?.();return result;}
  retryAgentRequest(input){this.agent.retry(input);this.onAgentChange?.();return this.agent.snapshot();}
  resetAgentHistory(){this.agent.resetHistory();this.onAgentChange?.();return this.agent.snapshot();}
  syncMemory(){return this.memory.sync();}
  memoryDetail(input){return this.memory.detail(input);}
  prepareMemoryChange(input){return this.memory.prepare(input);}
  confirmMemoryChange(input){const result=this.memory.confirm(input);this.onMemoryChange?.();return result;}
  retryMemoryRequest(input){this.memory.retryRequest(input);this.onMemoryChange?.();return this.memory.snapshot();}
  resetMemoryHistory(){this.memory.resetHistory();this.onMemoryChange?.();return this.memory.snapshot();}
  retainedMemory(input){return this.memory.retained(input);}
  #agentLocalPending(proposal){const ids=new Set(proposal.kind==='records'?proposal.plan.mutations.map(m=>m.entity_id):proposal.kind==='branch'?proposal.plan.records.map(r=>r.id):proposal.kind==='restore_record'?[proposal.plan.before.id]:[proposal.plan.account_id,proposal.plan.after?.entry_id,proposal.plan.after?.payload?.content?.related_entry_id,proposal.plan.after?.payload?.content?.counter_account_id]);const c={scope:this.meta.settings.baseUrl,epoch:this.cache.epoch};if([...this.notes.list(),...this.life.list(),...this.bills.list()].some(r=>(ids.has(r.id)||['bill_import','bill_decision'].includes(proposal.kind)&&['bill_account','bill_entry'].includes(r.type))&&['pending','syncing','conflict','failed'].includes(r.status)))return true;return this.queue.list().some(r=>r.state!=='acked'&&!this.meta.resolutions.includes(r.command.command_id)&&r.command.epoch===c.epoch&&this.meta.commandScopes[r.command.command_id]===c.scope&&(ids.has(r.command.entity_id)||['bill_import','bill_decision'].includes(proposal.kind)&&['bill_account','bill_entry'].includes(r.command.payload.type)));}
  refreshAgentBusiness(binding){const c=binding??{scope:this.meta.settings.baseUrl,epoch:this.cache.epoch},guard=()=>{if(c.scope!==this.meta.settings.baseUrl||c.epoch!==this.cache.epoch||c.credential_hash&&(!this.vault.info(c.scope).configured||createHash('sha256').update(this.vault.token(c.scope)).digest('hex')!==c.credential_hash))throw Error('AGENT_HISTORY_CHANGED');};return this.#exclusiveNetwork(async()=>{guard();const result=await this.cache.pull(async({cursor,epoch,limit})=>{guard();const page=await this.#requestFor(c.scope,'/v1/sync/pull?'+new URLSearchParams({cursor,epoch,limit}));guard();return page;},{maxPages:10000});if(result.has_more)throw Error('SYNC_PAGING_LIMIT');guard();this.notes.reconcile();this.life.reconcile();this.bills.reconcile();this.notify();return this.snapshot();});}
  saveNote(input) { const draft = this.notes.save(input); this.notify(); this.onLocalChange?.(); return { id: draft.entity_id, revision: draft.revision, saved_at: Date.now() }; }
  restoreNote({id,base_version}) {
    const draft=this.notes.get(id),view=this.notes.list().find(n=>n.id===id);if(!view?.deleted)throw Error('RECORD_NOT_FOUND');
    if(draft?.inflight)throw Error('DRAFT_COMMAND_UNCERTAIN');
    if(draft?.deleted&&!draft.base_record?.deleted)return this.saveNote({id,deleted:false});
    const base=base_version??view.server_version,epoch=this.cache.epoch;
    return this.#onlineRun(async()=>{if(epoch!==this.cache.epoch)throw Error('SYNC_RESET_REQUIRED');const key=`restore:${id}:${base}`,previous=this.meta.operations.find(o=>o.key===key&&['pending','uncertain'].includes(o.status));await this.#onlineOperation('restore',key,`/v1/records/${encodeURIComponent(id)}/restore`,previous?.body??{epoch,command_id:randomUUID(),base_version:base});});
  }
  deleteNote({ id }) { return this.saveNote({ id, deleted: true }); }
  copyNote(input) { const draft = this.notes.copy(input); this.notify(); this.onLocalChange?.(); return { id: draft.entity_id, revision: draft.revision }; }
  resolveNote(input) {
    if (this.#resolution) return Promise.reject(Error('DRAFT_RESOLUTION_IN_PROGRESS'));
    this.#resolution = (async () => {
      await this.#network?.catch(() => {});
      if (!input.review_token || input.review_token !== this.notes.list().find(row => row.id === input.id)?.review_token) throw Error('DRAFT_REVIEW_CHANGED');
      this.notes.previewResolution(input);
      const command = this.notes.get(input.id)?.inflight?.command;
      if (command) await this.#enqueue(command);
      const previous = command?.command_id;
      const replaced = this.queue.list().filter(row => row.command.entity_id === input.id && row.state !== 'acked').map(row => row.command.command_id);
      if (previous) replaced.push(previous);
      // Publish archival first. A crash here leaves the original conflict visible and
      // resumable, never a rebased draft behind an unarchived predecessor.
      await this.#meta(meta => { meta.resolutions = [...new Set([...meta.resolutions, ...replaced])]; });
      if (input.review_token !== this.notes.list().find(row => row.id === input.id)?.review_token) throw Error('DRAFT_REVIEW_CHANGED');
      const draft = this.notes.resolve({ ...input, archived_command_id: previous });
      this.notify(); this.onLocalChange?.(); return { id: draft.entity_id, revision: draft.revision };
    })().finally(() => { this.#resolution = null; });
    return this.#resolution;
  }
  saveBillRecord({id,payload,deleted,expected_base_version,base_payload}) {
    const draft=this.bills.save({id,payload,deleted,expected_base_version,base_payload});this.notify();this.onLocalChange?.();return {id:draft.entity_id,revision:draft.revision,saved_at:Date.now()};
  }
  deleteBillRecord({id}) {return this.saveBillRecord({id,deleted:true});}
  restoreBillRecord({id,base_version}) {
    const draft=this.bills.get(id),view=this.bills.list().find(n=>n.id===id);if(!view?.deleted)throw Error('RECORD_NOT_FOUND');
    if(draft?.inflight)throw Error('DRAFT_COMMAND_UNCERTAIN');
    if(draft?.deleted&&!draft.base_record?.deleted)return this.saveBillRecord({id,deleted:false});
    const base=base_version??view.server_version,epoch=this.cache.epoch;
    return this.#onlineRun(async()=>{if(epoch!==this.cache.epoch)throw Error('SYNC_RESET_REQUIRED');const key=`bill_restore:${id}:${base}`,previous=this.meta.operations.find(o=>o.key===key&&['pending','uncertain'].includes(o.status));await this.#onlineOperation('bill_restore',key,`/v1/records/${encodeURIComponent(id)}/restore`,previous?.body??{epoch,command_id:randomUUID(),base_version:base});});
  }
  resolveBillRecord(input) {
    if (this.#resolution) return Promise.reject(Error('DRAFT_RESOLUTION_IN_PROGRESS'));
    this.#resolution = (async () => {
      await this.#network?.catch(() => {});
      if (!input.review_token || input.review_token !== this.bills.list().find(row => row.id === input.id)?.review_token) throw Error('DRAFT_REVIEW_CHANGED');
      this.bills.previewResolution(input);
      const command = this.bills.get(input.id)?.inflight?.command;
      if (command) await this.#enqueue(command);
      const previous = command?.command_id;
      const replaced = this.queue.list().filter(row => row.command.entity_id === input.id && row.state !== 'acked').map(row => row.command.command_id);
      if (previous) replaced.push(previous);
      // Publish archival first. A crash here leaves the original conflict visible and
      // resumable, never a rebased draft behind an unarchived predecessor.
      await this.#meta(meta => { meta.resolutions = [...new Set([...meta.resolutions, ...replaced])]; });
      if (input.review_token !== this.bills.list().find(row => row.id === input.id)?.review_token) throw Error('DRAFT_REVIEW_CHANGED');
      const draft = this.bills.resolve({ ...input, archived_command_id: previous });
      this.notify(); this.onLocalChange?.(); return { id: draft.entity_id, revision: draft.revision };
    })().finally(() => { this.#resolution = null; });
    return this.#resolution;
  }
  billImportAction(input) {return this.#exclusiveNetwork(async()=>{try{return await this.billImports.action(input);}finally{this.notify();}});}
  billImportPage(input) {return this.billImports.page(input);}
  billReport(input) {return this.billImports.report(input);}
  billSources(input) {return this.billImports.sources(input);}

  saveLifeRecord({id,payload,deleted,expected_base_version,base_payload}) {
    const old=id&&this.life.list().find(r=>r.id===id);
    if(deleted&&old?.type==='life_node'){
      if(old.content.parent_id===null)throw Error('LIFE_ROOT_PROTECTED');
      if(this.life.list().some(r=>r.type==='life_node'&&!r.deleted&&r.content.parent_id===id))throw Error('LIFE_BRANCH_CONFIRM_REQUIRED');
    }
    const draft=this.life.save({id,payload,deleted,expected_base_version,base_payload});this.notify();this.onLocalChange?.();return {id:draft.entity_id,revision:draft.revision,saved_at:Date.now()};
  }
  deleteLifeRecord({id}) { return this.saveLifeRecord({id,deleted:true}); }
  copyLifeRecord(input) {const draft=this.life.copy(input);this.notify();this.onLocalChange?.();return {id:draft.entity_id,revision:draft.revision};}
  restoreLifeRecord({id,base_version}) {
    const draft=this.life.get(id),view=this.life.list().find(n=>n.id===id);if(!view?.deleted)throw Error('RECORD_NOT_FOUND');
    if(draft?.inflight)throw Error('DRAFT_COMMAND_UNCERTAIN');
    if(draft?.deleted&&!draft.base_record?.deleted)return this.saveLifeRecord({id,deleted:false});
    const base=base_version??view.server_version,epoch=this.cache.epoch;
    return this.#onlineRun(async()=>{if(epoch!==this.cache.epoch)throw Error('SYNC_RESET_REQUIRED');const key=`life_restore:${id}:${base}`,previous=this.meta.operations.find(o=>o.key===key&&['pending','uncertain'].includes(o.status));await this.#onlineOperation('life_restore',key,`/v1/records/${encodeURIComponent(id)}/restore`,previous?.body??{epoch,command_id:randomUUID(),base_version:base});});
  }
  async previewLifeBranch({id,action}) {
    if(!['archive','restore'].includes(action))throw Error('INVALID_BRANCH_ACTION');
    return this.#exclusiveNetwork(async()=>{
      const scope=this.meta.settings.baseUrl,epoch=this.cache.epoch;
      const preview=await this.#request(`/v1/life-nodes/${encodeURIComponent(id)}/branch?`+new URLSearchParams({action}));
      if(preview.epoch!==epoch||preview.root_id!==id||preview.action!==action||!Array.isArray(preview.records)||!preview.records.length)throw Error('INVALID_BRANCH_PREVIEW');
      preview.records.forEach(validateRecord);
      return {...preview,server_scope:scope,review_token:commandChecksum({...preview,server_scope:scope})};
    });
  }
  applyLifeBranch({preview}) {
    const {review_token,...checked}=preview??{};
    if(!review_token||review_token!==commandChecksum(checked)||checked.server_scope!==this.meta.settings.baseUrl||checked.epoch!==this.cache.epoch||!['archive','restore'].includes(checked.action))throw Error('DRAFT_REVIEW_CHANGED');
    const assertLocalBranchClean=()=>{const records=new Map(this.life.list().map(r=>[r.id,r])),included=new Set(checked.records.map(r=>r.id));for(const row of records.values()){let id=row.id,seen=new Set(),inside=false;while(id&&!seen.has(id)){if(id===checked.root_id){inside=true;break;}seen.add(id);id=records.get(id)?.content.parent_id;}if(included.has(row.id)||inside){const draft=this.life.get(row.id);if(draft&&(draft.inflight||draft.revision>draft.ack_revision||draft.conflict))throw Error('LIFE_PENDING_EDIT');}}};assertLocalBranchClean();
    const expected=checked.records.map(r=>({id:r.id,version:r.version})),epoch=checked.epoch,scope=checked.server_scope;
    return this.#onlineRun(async()=>{
      if(epoch!==this.cache.epoch||scope!==this.meta.settings.baseUrl)throw Error('SYNC_RESET_REQUIRED');
      assertLocalBranchClean();
      const key=`life_branch:${checked.action}:${checked.root_id}:${review_token}`,previous=this.meta.operations.find(o=>o.key===key&&['pending','uncertain'].includes(o.status));
      await this.#onlineOperation('life_branch',key,`/v1/life-nodes/${encodeURIComponent(checked.root_id)}/${checked.action==='archive'?'archive':'restore-branch'}`,previous?.body??{epoch,command_id:randomUUID(),expected,...(checked.action==='restore'?{archive_command_id:checked.archive_command_id}:{})});
    });
  }
  resolveLifeRecord(input) {
    if (this.#resolution) return Promise.reject(Error('DRAFT_RESOLUTION_IN_PROGRESS'));
    this.#resolution = (async () => {
      await this.#network?.catch(() => {});
      if (!input.review_token || input.review_token !== this.life.list().find(row => row.id === input.id)?.review_token) throw Error('DRAFT_REVIEW_CHANGED');
      this.life.previewResolution(input);
      const command = this.life.get(input.id)?.inflight?.command;
      if (command) await this.#enqueue(command);
      const previous = command?.command_id;
      const replaced = this.queue.list().filter(row => row.command.entity_id === input.id && row.state !== 'acked').map(row => row.command.command_id);
      if (previous) replaced.push(previous);
      // Publish archival first. A crash here leaves the original conflict visible and
      // resumable, never a rebased draft behind an unarchived predecessor.
      await this.#meta(meta => { meta.resolutions = [...new Set([...meta.resolutions, ...replaced])]; });
      if (input.review_token !== this.life.list().find(row => row.id === input.id)?.review_token) throw Error('DRAFT_REVIEW_CHANGED');
      const draft = this.life.resolve({ ...input, archived_command_id: previous });
      this.notify(); this.onLocalChange?.(); return { id: draft.entity_id, revision: draft.revision };
    })().finally(() => { this.#resolution = null; });
    return this.#resolution;
  }
  saveRelation({source_id,target}) { return this.#run(async()=>{
    if(!this.cache.epoch)throw Error('INITIAL_SYNC_REQUIRED');
    const records=this.snapshot().records,source=records.find(r=>r.id===source_id&&!r.deleted&&r.type!=='relation')??this.notes.list().find(r=>r.id===source_id&&!r.deleted)??this.life.list().find(r=>r.id===source_id&&!r.deleted);
    if(!source)throw Error('RECORD_NOT_FOUND');
    const payload={title:'资料关联',type:'relation',content_version:1,content:{source_id,target,relation:'reference'}};validatePayload(payload);
    if(records.some(r=>r.type==='relation'&&!r.deleted&&JSON.stringify(r.content)===JSON.stringify(payload.content)))throw Error('RELATION_DUPLICATE');
    await this.#enqueue({command_id:randomUUID(),epoch:this.cache.epoch,entity_id:randomUUID(),base_version:0,action:'create',payload});
  }); }
  deleteRelation({id}) { return this.#run(()=>this.#exclusiveNetwork(async()=>{
    const row=this.snapshot().records.find(r=>r.id===id&&r.type==='relation'&&!r.deleted);if(!row)throw Error('RECORD_NOT_FOUND');if(row.oldEpoch||['failed','conflict'].includes(row.localState))throw Error('RESOLVE_CONFLICT_FIRST');
    const pending=this.queue.list().filter(e=>e.command.entity_id===id&&!this.meta.resolutions.includes(e.command.command_id));
    if(!this.cache.get(id)&&pending.length&&pending.every(e=>e.state==='pending'&&e.attempts===0)){
      await this.#meta(meta=>{meta.resolutions=[...new Set([...meta.resolutions,...pending.map(e=>e.command.command_id)])];});return;
    }
    await this.#enqueue({command_id:randomUUID(),epoch:this.cache.epoch,entity_id:id,base_version:row.version,action:'delete',payload:{}});
  })); }

  saveRecord({ id, title, event }) {
    return this.#run(async () => {
      title = titleOf(title); if (!this.cache.epoch) throw Error('INITIAL_SYNC_REQUIRED');
      const row = id ? this.snapshot().records.find(item => item.id === id) : null;
      if (id && (!row || row.deleted)) throw Error('RECORD_NOT_FOUND');
      if (row) requireEditor(row);
      if (row && (['conflict', 'failed'].includes(row.localState) || row.oldEpoch)) throw Error('RESOLVE_CONFLICT_FIRST');
      const eventValue = event === undefined ? row?.event : validateEvent(event);
      await this.#enqueue({ command_id: randomUUID(), epoch: this.cache.epoch, entity_id: id ?? randomUUID(),
        base_version: row?.version ?? 0, action: id ? 'update' : 'create', payload: { title, ...(eventValue ? { event: copy(eventValue) } : {}) } });
    });
  }
  saveEvent(input) { return this.saveRecord({ ...input, event: validateEvent(input.event) }); }
  timeline({ from, to }) { return this.#run(() => { expandEvents([], { from, to }); this.scheduleRange = { from, to }; }); }
  changeEvent({ id, completed, checkpointId, occurrenceAt, startAt, endAt, cancelled, checkpointSeries = false }) {
    return this.#run(async () => {
      const row = this.snapshot().records.find(item => item.id === id);
      if (!row?.event || row.deleted) throw Error('EVENT_NOT_FOUND');
      requireEditor(row);
      if (['conflict', 'failed'].includes(row.localState) || row.oldEpoch) throw Error('RESOLVE_CONFLICT_FIRST');
      const event = copy(row.event);
      if (checkpointId) {
        const checkpoint = event.checkpoints.find(item => item.id === checkpointId);
        if (!checkpoint || typeof completed !== 'boolean') throw Error('CHECKPOINT_NOT_FOUND');
        if (event.recurrence && !checkpointSeries) throw Error('CHECKPOINT_SERIES_CONFIRM_REQUIRED');
        checkpoint.completed = completed;
      } else if (event.recurrence && occurrenceAt !== undefined && occurrenceAt !== null) {
        const existing = event.exceptions.find(item => item.occurrence_at === occurrenceAt);
        const exception = { occurrence_at: occurrenceAt, cancelled: false, completed: false, start_at: null, end_at: null, ...existing,
          ...(completed === undefined ? {} : { completed }), ...(cancelled === undefined ? {} : { cancelled }),
          ...(startAt === undefined ? {} : { start_at: startAt }), ...(endAt === undefined ? {} : { end_at: endAt }) };
        event.exceptions = [...event.exceptions.filter(item => item.occurrence_at !== occurrenceAt), exception];
      } else {
        if (typeof completed !== 'boolean') throw Error('INVALID_EVENT_CHANGE'); event.completed = completed;
      }
      await this.#enqueue({ command_id: randomUUID(), epoch: this.cache.epoch, entity_id: id, base_version: row.version, action: 'update', payload: { title: row.title, event: validateEvent(event) } });
    });
  }
  deleteRecord({ id }) {
    return this.#run(async () => {
      const row = this.snapshot().records.find(item => item.id === id);
      if (!row || row.deleted) throw Error('RECORD_NOT_FOUND');
      requireEditor(row);
      if (['conflict', 'failed'].includes(row.localState) || row.oldEpoch) throw Error('RESOLVE_CONFLICT_FIRST');
      await this.#enqueue({ command_id: randomUUID(), epoch: this.cache.epoch, entity_id: id,
        base_version: row.version, action: 'delete', payload: {} });
    });
  }
  retry({ commandId }) { return this.#run(() => {
    const row = this.queue.list().find(item => item.command.command_id === commandId);
    if (row && !this.#editableMutation(row.command)) throw Error('ENTITY_EDITOR_UNAVAILABLE');
    if (row?.last_error === 'DEPENDENCY_BLOCKED') throw Error('RESOLVE_CONFLICT_FIRST');
    return this.queue.retry(commandId);
  }); }
  resolve({ commandId, title, event }) {
    return this.#onlineRun(async () => {
      title = titleOf(title);
      const original = this.queue.list().find(row => row.command.command_id === commandId);
      if (!original || !['conflict', 'failed'].includes(original.state) || this.meta.resolutions.includes(commandId)) throw Error('INVALID_RESOLUTION');
      if (!this.#editableMutation(original.command)) throw Error('ENTITY_EDITOR_UNAVAILABLE');
      const viewed = this.cache.get(original.command.entity_id), viewedEpoch = this.cache.epoch;
      if (original.command.action !== 'delete') requireEditor(original.command.payload);
      if (viewed) requireEditor(viewed);
      await this.#pull();
      const latest = this.cache.get(original.command.entity_id);
      if (latest) requireEditor(latest);
      if (viewedEpoch !== this.cache.epoch || viewed?.version !== latest?.version || viewed?.deleted !== latest?.deleted) throw Error('VERSION_CONFLICT');
      const replaced = this.queue.list().filter(row => row.command.entity_id === original.command.entity_id && row.state !== 'acked').map(row => row.command.command_id);
      const current = this.cache.get(original.command.entity_id), id = current && !current.deleted ? current.id : randomUUID();
      const eventValue = event === undefined ? original.command.payload.event ?? current?.event : validateEvent(event);
      await this.#enqueue({ command_id: randomUUID(), epoch: this.cache.epoch, entity_id: id,
        base_version: current && !current.deleted ? current.version : 0, action: current && !current.deleted ? 'update' : 'create', payload: { title, ...(eventValue ? { event: copy(eventValue) } : {}) } });
      await this.#meta(meta => { meta.resolutions = [...new Set([...meta.resolutions, ...replaced])]; });
    });
  }
  async quarantineIdentity(base,token,epoch){
        if(this.vault.info(base).configured&&this.vault.token(base)!==token){
          await this.#meta(meta=>{meta.quarantined=[...new Set([...(meta.quarantined??[]),...this.queue.list().filter(r=>r.state!=='acked').map(r=>r.command.command_id)])];for(const op of meta.operations)if(['pending','uncertain'].includes(op.status))op.identity_blocked=true;meta.proposals=[];});
          for(const owner of [this.notes,this.life,this.bills])for(const row of owner.db.listDrafts()){
            const d=copy(row.document);if(d.revision===d.ack_revision&&!d.inflight&&!d.conflict)continue;
            d.conflict={kind:'branch_changed',epoch:epoch,server_scope:base,record:this.cache.get(d.entity_id)??null,error:'DEVICE_IDENTITY_CHANGED'};
            owner.db.writeDraft(d.entity_id,d,row.storageRevision);
          }

        }
  }
  importCredentialsFile(path){return this.#onlineRun(async()=>{const base=this.meta.settings.baseUrl;await this.vault.importFile(path,base,value=>this.quarantineIdentity(base,value.token,this.cache.epoch||'unpaired'));});}
  connectionAction(input) {
    return this.#onlineRun(async()=>{
      const connection=new Connection(this.vault,this.fetcher),base=this.meta.settings.baseUrl;
      if(input.action==='pair'&&!input.quarantine&&this.vault.info(base).configured&&(this.snapshot().pendingCount||[...this.notes.list(),...this.life.list(),...this.bills.list()].some(r=>['pending','syncing','conflict','failed'].includes(r.status))||this.meta.operations.some(o=>['pending','uncertain'].includes(o.status))))throw Error('PAIR_PENDING_WORK');
      if(input.action==='pair')await connection.pair(base,input.code,(result,token)=>this.quarantineIdentity(base,token,result.epoch));
      else if(['refresh','renew'].includes(input.action))await connection.device(base,input.action==='renew');
      else throw Error('INVALID_CONNECTION_ACTION');
      this.status.error=null;
    });
  }
  retainedSnapshots(){return copy(this.meta.retainedSnapshots??[]);}
  async archiveCache(){if(this.cache.epoch)await this.#meta(meta=>{meta.retainedSnapshots??=[];meta.retainedSnapshots.push({id:randomUUID(),at:Date.now(),scope:meta.settings.baseUrl,epoch:this.cache.epoch,records:this.cache.list({includeDeleted:true})});});}
  settings(value) {
    return this.#onlineRun(async () => {
      const next = { ...this.meta.settings };
      if ('baseUrl' in value) next.baseUrl = validateBaseUrl(value.baseUrl);
      if ('theme' in value) { if (!['ocean', 'mist'].includes(value.theme)) throw Error('INVALID_THEME'); next.theme = value.theme; }
      if ('closeToTray' in value) { if (typeof value.closeToTray !== 'boolean') throw Error('INVALID_SETTINGS'); next.closeToTray = value.closeToTray; }
      if ('notificationsEnabled' in value) { if (typeof value.notificationsEnabled !== 'boolean') throw Error('INVALID_SETTINGS'); next.notificationsEnabled = value.notificationsEnabled; }
      if (next.baseUrl !== this.meta.settings.baseUrl) { await this.archiveCache();await this.cache.reset(); this.status = { ...this.status, online: false, error: 'SERVER_CHANGED_IMPORT_AND_SYNC' }; }
      await this.#meta(meta => { meta.settings = next; });
    });
  }
  resetCache() { return this.#onlineRun(async () => { await this.archiveCache();await this.cache.reset(); this.status.online = false; this.status.error = 'CACHE_RESET_SYNC_REQUIRED'; }); }
  async #onlineOperation(kind, key, path, body) {
    let operation = this.meta.operations.find(item => item.key === key && ['pending', 'uncertain'].includes(item.status));
    if (operation && JSON.stringify(operation.body) !== JSON.stringify(body)) throw Error('UNRESOLVED_ONLINE_OPERATION');
    if (!operation) {
      operation = { id: randomUUID(), key, kind, path, body, server_scope: this.meta.settings.baseUrl, status: 'pending', created_at: Date.now() };
      await this.#meta(meta => { meta.operations.push(operation); });
    }
    await this.#executeOperation(operation);
  }
  async #executeOperation(operation) {
    if (operation.identity_blocked) throw Error('AGENT_HISTORY_CHANGED');
    if (operation.server_scope !== this.meta.settings.baseUrl) throw Error('SYNC_RESET_REQUIRED');
    try {
      const receipt = await this.#request(operation.path, operation.body);
      validateReceiptRecords(receipt);
      await this.#meta(meta => { const row = meta.operations.find(item => item.id === operation.id); row.status = 'completed'; row.receipt = receipt; row.error = null; });
      const accepted=[...(receipt.record?[receipt.record]:[]),...(receipt.records??[])]; this.notes.acceptRecords(accepted);this.life.acceptRecords(accepted);this.bills.acceptRecords(accepted);
      await this.#refresh();
    } catch (error) {
      // A lost response keeps the original command/request ID, so retry is idempotent.
      await this.#meta(meta => { const row = meta.operations.find(item => item.id === operation.id); if (row.status !== 'completed') { row.status = error.status >= 400 && error.status < 500 ? 'failed' : 'uncertain'; row.error = code(error); } });
      this.status.error = code(error); this.status.online = false; throw error;
    }
  }
  createProposal({ title }) {
    return this.#onlineRun(async () => {
      if (!this.cache.epoch) throw Error('INITIAL_SYNC_REQUIRED');
      const id = randomUUID();
      await this.#onlineOperation('proposal', id, '/v1/proposals', { epoch: this.cache.epoch, request_id: id,
        mutations: [{ entity_id: randomUUID(), base_version: 0, action: 'create', payload: { title: titleOf(title) } }] });
    });
  }
  decide({ proposalId, decision }) {
    return this.#onlineRun(async () => {
      if(this.agent?.snapshot().proposals.some(p=>p.kind==='records'&&p.plan.proposal_id===proposalId))throw Error('AGENT_REVIEW_REQUIRED');
      if (!['confirm', 'cancel'].includes(decision) || !this.meta.proposals.some(row => row.id === proposalId)) throw Error('INVALID_DECISION');
      if (!this.meta.proposals.find(row => row.id === proposalId).mutations.every(mutation => this.#editableMutation(mutation))) throw Error('ENTITY_EDITOR_UNAVAILABLE');
      const key = `decision:${proposalId}`, previous = this.meta.operations.find(row => row.key === key && ['pending', 'uncertain'].includes(row.status));
      const body = previous?.body ?? { epoch: this.cache.epoch, command_id: randomUUID(), decision };
      if (body.decision !== decision) throw Error('UNRESOLVED_ONLINE_OPERATION');
      await this.#onlineOperation('decision', key, `/v1/proposals/${proposalId}/decision`, body);
    });
  }
  undo({ commandId }) {
    return this.#onlineRun(async () => {
      const source = this.queue.list().find(row => row.command.command_id === commandId), operation = this.meta.operations.find(row => row.receipt?.command_id === commandId);
      const receipt = source?.receipt ?? operation?.receipt;
      if (!receipt || receipt.undone || Date.now() > receipt.undo_until || !receipt.undo_until) throw Error('UNDO_UNAVAILABLE');
      if ((source && !this.#editableMutation(source.command)) || (operation && !this.#editableOperation(operation))) throw Error('ENTITY_EDITOR_UNAVAILABLE');
      for (const record of [...(receipt.record ? [receipt.record] : []), ...(receipt.records ?? [])]) if(!fullySupported(record))throw Error('ENTITY_EDITOR_UNAVAILABLE');
      const key = `undo:${commandId}`, previous = this.meta.operations.find(row => row.key === key && row.status !== 'failed');
      if (previous?.status === 'completed') throw Error('ALREADY_UNDONE');
      await this.#onlineOperation('undo', key, `/v1/commands/${commandId}/undo`, previous?.body ?? { epoch: this.cache.epoch, command_id: randomUUID() });
    });
  }
  retryOperation({ id }) { return this.#onlineRun(async () => {
    const operation = this.meta.operations.find(row => row.id === id && ['pending', 'uncertain'].includes(row.status));
    if (!operation) throw Error('OPERATION_NOT_FOUND');
    if (!this.#editableOperation(operation)) throw Error('ENTITY_EDITOR_UNAVAILABLE');
    await this.#executeOperation(operation);
  }); }
}

export { code as errorCode };

