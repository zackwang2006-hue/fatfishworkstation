import { randomUUID } from 'node:crypto';
import { createDraft, editDraft, prepareDraft, adoptInflightDraft, ackDraft, reconcileDraft, resolveDraft, copyDraft, validateDraft, isDirty, isPlainNote, plainNotePayload, plainNoteText, payloadFromRecord } from './shared.mjs';
import { validatePayload } from './shared.mjs';
const isBillPayload = value => { try { validatePayload({ title: value.title || '未命名', type:value.type, content_version:value.content_version, content:value.content }); return ['bill_account','bill_entry'].includes(value.type); } catch { return false; } };
const billText = content => [content.description, content.category, content.institution, content.date].filter(Boolean).join('\n');
import { commandChecksum } from './local-database.mjs';

/** Synchronous SQLite draft transactions are independent of all network promises. */
export class BillDrafts {
  constructor({ database, cache, scope, origin, queue, resolutions }) {
    this.db = database; this.cache = cache; this.scope = scope; this.origin = origin; this.queue = queue; this.resolutions = resolutions;
    for (const row of database.listDrafts()) validateDraft(row.document);
  }
  #write(row, draft) {
    validateDraft(draft);
    if (row && JSON.stringify({ ...row.document, updated_at: 0 }) === JSON.stringify({ ...draft, updated_at: 0 })) return row.document;
    return this.db.writeDraft(draft.entity_id, draft, row?.storageRevision ?? 0).document;
  }
  get(id) { return this.db.getDraft(id)?.document; }
  adoptLegacy() {
    const entries = this.queue.list().filter(row => !this.resolutions().includes(row.command.command_id));
    for (let index = 0; index < entries.length; index++) {
      const first = entries[index], command = first.command;
      if (first.state === 'acked' || this.get(command.entity_id)) continue;
      let base = this.origin(command) === this.scope() ? this.cache.get(command.entity_id) : null;
      if (base?.version !== command.base_version) base = entries.map(row => row.receipt?.record).find(record => record?.id === command.entity_id && record.version === command.base_version);
      if (command.base_version !== 0 && !base) continue;
      const payload = command.action === 'delete' ? base && payloadFromRecord(base) : command.payload;
      if (!payload || !isBillPayload(payload)) continue;
      let draft = createDraft({ entity_id: command.entity_id, payload, base_record: base ?? null, epoch: command.epoch, server_scope: this.origin(command), now: Date.now() });
      if (!isDirty(draft) || command.action === 'delete') draft = editDraft(draft, { deleted: command.action === 'delete', now: Date.now() });
      draft = adoptInflightDraft(draft, { command, now: Date.now() });
      let version = command.base_version + 1;
      for (const next of entries.slice(index + 1).filter(row => row.command.entity_id === command.entity_id)) {
        if (next.command.epoch !== command.epoch || next.command.base_version !== version || next.command.action !== 'delete' && !isBillPayload(next.command.payload)) break;
        draft = editDraft(draft, { payload: next.command.action === 'delete' ? draft.payload : next.command.payload, deleted: next.command.action === 'delete', now: Date.now() }); version++;
      }
      this.#write(null, draft);
    }
  }
  save({ id = randomUUID(), payload, deleted, expected_base_version, base_payload }) {
    const row=this.db.getDraft(id), old=row?.document, record=this.cache.get(id), source=old?.payload??(record?payloadFromRecord(record):null);
    payload=payload??source;
    if(!payload||!isBillPayload(payload)||source&&!isBillPayload(source))throw Error('ENTITY_EDITOR_UNAVAILABLE');
    if(source&&source.type!==payload.type)throw Error('DRAFT_TYPE_CHANGE_FORBIDDEN');
    if(old&&commandChecksum(old.payload)===commandChecksum(payload)&&(deleted===undefined||old.deleted===deleted))return old;
    let draft=old??createDraft({entity_id:id,payload,now:Date.now(),epoch:record?this.cache.epoch:null,server_scope:record?this.scope():null,base_record:record??null});
    if(old||deleted!==undefined&&deleted!==draft.deleted)draft=editDraft(draft,{payload,...(deleted===undefined?{}:{deleted}),now:Date.now()});
    const remote=old?.base_record??record;
    if(expected_base_version!==undefined&&remote&&remote.version>expected_base_version&&base_payload&&commandChecksum(payloadFromRecord(remote))!==commandChecksum(base_payload))draft.conflict={kind:'remote_changed',epoch:this.cache.epoch,server_scope:this.scope(),record:remote,error:'EDITOR_BASE_CHANGED'};
    return this.#write(row,draft);
  }
  acceptRecords(records){const known=new Map(this.db.listDrafts().map(r=>[r.id,r]));for(const record of records){const row=known.get(record.id);if(!row||!isBillPayload(record))continue;this.#write(row,reconcileDraft(row.document,{epoch:this.cache.epoch,server_scope:this.scope(),record,now:Date.now()}));}}

  reconcile() {
    for (const row of this.db.listDrafts()) {
      if (!this.cache.epoch) continue;
      this.#write(row, reconcileDraft(row.document, { epoch: this.cache.epoch, server_scope: this.scope(), record: this.cache.get(row.id) ?? null, now: Date.now() }));
    }
  }
  prepare({ allowed = () => true } = {}) {
    const commands = [];
    if (!this.cache.epoch) return commands;
    for (const row of this.db.listDrafts()) {
      const old = row.document;
      if (!old.inflight && !allowed(old)) continue;
      if (old.conflict?.kind === 'branch_changed' || old.conflict && !old.inflight || old.validation_error && !old.deleted || !isDirty(old) && !old.inflight) continue;
      const draft = prepareDraft(old, { command_id: randomUUID(), epoch: this.cache.epoch, server_scope: this.scope(), now: Date.now() });
      this.#write(row, draft); if (draft.inflight) commands.push(draft.inflight.command);
    }
    return commands;
  }
  owns(command) {
    const draft = this.get(command.entity_id), frozen = draft?.inflight?.command;
    if (frozen && commandChecksum(frozen) === commandChecksum(command)) return true;
    if (!draft || !frozen || command.epoch !== draft.epoch || command.base_version <= frozen.base_version || command.action !== 'delete' && !isBillPayload(command.payload)) return false;
    const chain = this.queue.list().filter(row => row.command.entity_id === command.entity_id && !this.resolutions().includes(row.command.command_id));
    let version = frozen.base_version;
    for (const row of chain.filter(row => row.command.base_version >= version)) {
      if (row.command.epoch !== draft.epoch || row.command.base_version !== version++) return false;
      if (row.command.command_id === command.command_id) return draft.revision >= draft.ack_revision + version - draft.base_version;
    }
    return false;
  }
  previewReceipt(command, receipt, previous) {
    let draft = previous ?? this.get(command.entity_id);
    if (!draft || !this.owns(command)) return null;
    if (!draft.inflight) draft = adoptInflightDraft(draft, { command, revision: draft.ack_revision + 1, now: Date.now() });
    if (draft.inflight.command.command_id !== command.command_id) throw Error('INVALID_DRAFT_RECEIPT');
    return ackDraft(draft, { receipt, now: Date.now() });
  }
  acknowledge(entries) {
    for (const entry of entries) {
      let row = this.db.getDraft(entry.command.entity_id);
      if (!row || this.resolutions().includes(entry.command.command_id)) continue;
      if (!row.document.inflight && !row.document.conflict && row.document.ack_revision < row.document.revision && entry.command.base_version === row.document.base_version && entry.command.epoch === row.document.epoch && (entry.command.action === 'delete' || isBillPayload(entry.command.payload))) {
        this.#write(row, adoptInflightDraft(row.document, { command: entry.command, revision: row.document.ack_revision + 1, now: Date.now() })); row = this.db.getDraft(entry.command.entity_id);
      }
      if (!row.document.inflight || row.document.inflight.command.command_id !== entry.command.command_id || !entry.receipt) continue;
      this.#write(row, ackDraft(row.document, { receipt: entry.receipt, now: Date.now() }));
    }
  }
  resolve({ id, action, archived_command_id }) {
    const row = this.db.getDraft(id); if (!row) throw Error('RECORD_NOT_FOUND');
    if(action==='keep_local'&&row.document.conflict?.record&&!isBillPayload(payloadFromRecord(row.document.conflict.record)))throw Error('ENTITY_EDITOR_UNAVAILABLE');
    return this.#write(row, resolveDraft(row.document, { action, archived_command_id, now: Date.now() }));
  }
  previewResolution(input) { const draft = this.get(input.id); if (!draft) throw Error('RECORD_NOT_FOUND'); if(input.action==='keep_local'&&draft.conflict?.record&&!isBillPayload(payloadFromRecord(draft.conflict.record)))throw Error('ENTITY_EDITOR_UNAVAILABLE');return resolveDraft(draft, { action: input.action, archived_command_id: draft.inflight?.command.command_id, now: Date.now() }); }
  copy({ id }) {
    let draft = this.get(id);
    if (!draft) {
      const record = this.cache.get(id); if (!record || !isBillPayload(payloadFromRecord(record))) throw Error('ENTITY_EDITOR_UNAVAILABLE');
      draft = createDraft({ entity_id: id, payload: payloadFromRecord(record), epoch: this.cache.epoch, server_scope: this.scope(), base_record: record, now: Date.now() });
    }
    return this.#write(null, copyDraft(draft, { entity_id: randomUUID(), now: Date.now() }));
  }
  query({type='bill_entry',deleted=false,kind='',kinds=[],query='',offset=0,limit=200}={}) {
    if(typeof deleted!=='boolean'||!['','expense','income','refund','transfer','fee'].includes(kind)||!['bill_entry','bill_account'].includes(type)||!Array.isArray(kinds)||kinds.some(k=>!['expense','income','refund','transfer','fee'].includes(k))||typeof query!=='string'||query.length>500||!Number.isSafeInteger(offset)||offset<0||!Number.isSafeInteger(limit)||limit<1||limit>200)throw Error('INVALID_BILL_QUERY');
    const drafts=this.db.listDrafts().map(r=>r.document),overrides=new Set(drafts.map(d=>d.entity_id)),search=query.toLowerCase();
    const match=r=>r.type===type&&Boolean(r.deleted)===deleted&&(!kind||r.content.kind===kind)&&(!kinds.length||kinds.includes(r.content.kind))&&(!search||`${r.title} ${billText(r.content)}`.toLowerCase().includes(search));
    const rows=this.cache.queryIds(r=>!overrides.has(r.id)&&match(r));
    for(const d of drafts)if(match({...d.payload,deleted:d.deleted}))rows.push({id:d.entity_id,updated_at:d.updated_at});
    rows.sort((a,b)=>b.updated_at-a.updated_at||a.id.localeCompare(b.id));const total=rows.length,actual=offset>=total?0:offset,ids=new Set(rows.slice(actual,actual+limit).map(r=>r.id));
    return {total,offset:actual,limit,rows:this.list({ids})};
  }
  list({ids}={}) {
    const rows = new Map(this.cache.list({ includeDeleted: true, types: ['bill_account','bill_entry'], ids }).filter(row => ['bill_account','bill_entry'].includes(row.type)).map(record => { const payload = payloadFromRecord(record); return [record.id, {
      id: record.id, type: record.type, content_version: record.content_version, title: record.title, text: billText(payload.content), content: record.content,
      editable: isBillPayload(payload), deleted: record.deleted, version: record.version, server_version: record.version,
      local_revision: 0, synced_revision: 0, status: 'synced', updated_at: record.updated_at
    }]; }));
    for (const { document: draft } of this.db.listDrafts()) {
      if(ids&&!ids.has(draft.entity_id))continue;
      rows.set(draft.entity_id, { id: draft.entity_id, type: draft.payload.type, content_version: draft.payload.content_version, title: draft.payload.title, text: billText(draft.payload.content), content: draft.payload.content,
        editable: isBillPayload(draft.payload), deleted: draft.deleted, version: draft.base_version, server_version: draft.base_version,
        local_revision: draft.revision, synced_revision: draft.ack_revision, updated_at: draft.updated_at,
        status: draft.conflict ? 'conflict' : draft.validation_error ? 'invalid' : draft.inflight ? 'syncing' : isDirty(draft) ? 'pending' : 'synced',
        conflict: draft.conflict, validation_error: draft.validation_error, inflight: draft.inflight?.command.command_id ?? null,
        review_token: commandChecksum({ revision: draft.revision, conflict: draft.conflict }),
        remote_editable: draft.conflict?.record ? isBillPayload(payloadFromRecord(draft.conflict.record)) : true,
        epoch: draft.epoch, server_scope: draft.server_scope });
    }
    return [...rows.values()].sort((a, b) => b.updated_at - a.updated_at || a.id.localeCompare(b.id));
  }
}
