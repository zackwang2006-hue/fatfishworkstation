/** Local draft protocol 1. Pure transitions; persist the returned state before HTTP. */
import { validatePayload, validateRecord, payloadFromRecord, recordType } from './record.mjs';
import { validateEvent } from './event.mjs';

export class DraftError extends Error {
  constructor(code, field) { super(code); this.code = code; this.field = field; }
}
const clone = value => JSON.parse(JSON.stringify(value));
const object = value => value !== null && typeof value === 'object' && !Array.isArray(value);
const own = (value, key) => Object.prototype.hasOwnProperty.call(value, key);
const fail = (code, field) => { throw new DraftError(code, field); };
const integer = value => Number.isSafeInteger(value) && value >= 0;
const nonempty = value => typeof value === 'string' && value.length > 0;
const id = value => typeof value === 'string' && /^[A-Za-z0-9_-]{1,100}$/.test(value);
const sorted = value => Array.isArray(value) ? value.map(sorted) : object(value)
  ? Object.fromEntries(Object.keys(value).sort().map(key => [key, sorted(value[key])])) : value;
const equal = (left, right) => JSON.stringify(sorted(left)) === JSON.stringify(sorted(right));
const fields = (value, keys, code = 'INVALID_DRAFT') => {
  if (!object(value) || keys.some(key => !own(value, key)) || Object.keys(value).some(key => !keys.includes(key))) fail(code);
};
const STATE_FIELDS = ['schema_version', 'entity_id', 'revision', 'ack_revision', 'epoch', 'server_scope', 'base_version', 'base_record', 'payload', 'deleted', 'inflight', 'conflict', 'validation_error', 'updated_at'];
const CONFLICT_KINDS = ['remote_changed', 'branch_changed', 'command_failed', 'command_undone'];

function checkBinding(epoch, scope) {
  if (!((epoch === null && scope === null) || (nonempty(epoch) && nonempty(scope)))) fail('INVALID_DRAFT_BINDING');
}
function localPayload(payload) {
  // Only a temporarily blank title is a valid incomplete draft. Structural corruption,
  // unknown content versions and excessive text remain errors, never truncated data.
  if (object(payload) && typeof payload.title === 'string' && payload.title.length <= 500 && !payload.title.trim()) {
    validatePayload({ ...payload, title: '未命名笔记' });
    return { payload: clone(payload), validation_error: { code: 'INVALID_PAYLOAD', field: 'title' } };
  }
  return { payload: validatePayload(payload), validation_error: null };
}
function sameType(left, right) {
  const a = recordType(left), b = recordType(right);
  if ((['note', 'relation', 'life_node', 'achievement'].includes(a) || ['note', 'relation', 'life_node', 'achievement'].includes(b)) && a !== b) fail('DRAFT_TYPE_CHANGE_FORBIDDEN');
}
function normalizedPayload(payload) {
  return own(payload, 'event') ? { ...payload, event: validateEvent(payload.event) } : payload;
}
function checkedRecord(record, entity) {
  if (record === null) return null;
  const checked = validateRecord(record);
  if (checked.id !== entity) fail('DRAFT_ENTITY_MISMATCH');
  return checked;
}
function checkedCommand(command, draft) {
  fields(command, ['command_id', 'entity_id', 'epoch', 'base_version', 'action', 'payload'], 'INVALID_DRAFT_COMMAND');
  if (!id(command.command_id) || command.entity_id !== draft.entity_id || command.epoch !== draft.epoch || !integer(command.base_version) || command.base_version !== draft.base_version || !['create', 'update', 'delete'].includes(command.action)) fail('INVALID_DRAFT_COMMAND');
  if ((command.action === 'create') !== (command.base_version === 0)) fail('INVALID_DRAFT_COMMAND');
  validatePayload(command.payload, { action: command.action });
  if (command.action !== 'delete') sameType(draft.payload, command.payload);
  return clone(command); // Original historical command bytes/shape are not normalized.
}
function conflict(kind, epoch, server_scope, record, error = null) {
  return { kind, epoch, server_scope, record: clone(record), error };
}
function time(draft, now) {
  if (!integer(now)) fail('INVALID_DRAFT_TIME');
  draft.updated_at = Math.max(draft.updated_at, now);
  return draft;
}
function bump(draft) {
  if (draft.revision === Number.MAX_SAFE_INTEGER) fail('DRAFT_REVISION_OVERFLOW');
  draft.revision++;
}

export function validateDraft(value) {
  fields(value, STATE_FIELDS);
  if (value.schema_version !== 1) fail('DRAFT_VERSION_UNSUPPORTED');
  if (!id(value.entity_id) || !integer(value.revision) || value.revision < 1 || !integer(value.ack_revision) || value.ack_revision > value.revision || !integer(value.base_version) || !integer(value.updated_at) || typeof value.deleted !== 'boolean') fail('INVALID_DRAFT');
  checkBinding(value.epoch, value.server_scope);
  const local = localPayload(value.payload);
  if (!equal(local.validation_error, value.validation_error)) fail('INVALID_DRAFT_VALIDATION');
  const base = checkedRecord(value.base_record, value.entity_id);
  if ((base === null) !== (value.base_version === 0) || (base && (base.version !== value.base_version || value.epoch === null))) fail('INVALID_DRAFT_BASE');
  if (base) sameType(base, value.payload);
  if (value.revision === value.ack_revision && !(base
    ? equal(value.payload, payloadFromRecord(base)) && value.deleted === base.deleted
    : value.deleted)) fail('INVALID_DRAFT_ACK_REVISION');
  if (value.inflight !== null) {
    fields(value.inflight, ['command', 'revision']);
    if (!integer(value.inflight.revision) || value.inflight.revision <= value.ack_revision || value.inflight.revision > value.revision || value.epoch === null) fail('INVALID_DRAFT_INFLIGHT');
    checkedCommand(value.inflight.command, value);
    if (value.inflight.revision === value.revision && (value.inflight.command.action === 'delete' ? !value.deleted : value.deleted || !equal(value.inflight.command.payload, value.payload))) fail('INVALID_DRAFT_INFLIGHT');
  }
  if (value.conflict !== null) {
    fields(value.conflict, ['kind', 'epoch', 'server_scope', 'record', 'error']);
    if (!CONFLICT_KINDS.includes(value.conflict.kind) || !(value.conflict.error === null || nonempty(value.conflict.error))) fail('INVALID_DRAFT_CONFLICT');
    checkBinding(value.conflict.epoch, value.conflict.server_scope);
    if (value.conflict.epoch === null) fail('INVALID_DRAFT_CONFLICT');
    checkedRecord(value.conflict.record, value.entity_id);
  }
  return clone(value);
}

export function isDirty(draft) { return validateDraft(draft).revision > draft.ack_revision; }

export function createDraft({ entity_id, payload, now, epoch = null, server_scope = null, base_record = null }) {
  const base = checkedRecord(base_record, entity_id);
  const local = localPayload(payload ?? (base && payloadFromRecord(base)));
  const clean = base && equal(local.payload, payloadFromRecord(base));
  return validateDraft({ schema_version: 1, entity_id, revision: 1, ack_revision: clean ? 1 : 0,
    epoch, server_scope, base_version: base?.version ?? 0, base_record: base, ...local,
    deleted: base?.deleted ?? false, inflight: null, conflict: null, updated_at: now });
}

export function editDraft(value, { payload, deleted = value.deleted, now }) {
  const draft = validateDraft(value), local = localPayload(payload ?? draft.payload);
  if (typeof deleted !== 'boolean') fail('INVALID_DRAFT');
  sameType(draft.payload, local.payload);
  // A plain editor must call isPlainNote before constructing a replacement. This
  // transition accepts complete rich payloads from future rich editors unchanged.
  bump(draft); Object.assign(draft, local, { deleted });
  return validateDraft(time(draft, now));
}

export function prepareDraft(value, { command_id, epoch, server_scope, now }) {
  const draft = validateDraft(value);
  checkBinding(epoch, server_scope);
  if (epoch === null) fail('DRAFT_UNPAIRED');
  if (draft.epoch === null) { draft.epoch = epoch; draft.server_scope = server_scope; }
  if (draft.epoch !== epoch || draft.server_scope !== server_scope) fail('DRAFT_BRANCH_CHANGED');
  // A remote version may be this command's commit. Resolve its outcome by replay,
  // never by manufacturing a different command while its outcome is uncertain.
  if (draft.inflight) {
    if (draft.conflict?.kind === 'branch_changed') fail('DRAFT_BRANCH_CHANGED');
    return validateDraft(time(draft, now));
  }
  if (draft.conflict) fail('DRAFT_CONFLICT');
  if (draft.ack_revision === draft.revision) return validateDraft(time(draft, now));
  if (draft.deleted && draft.base_version === 0) {
    draft.ack_revision = draft.revision; return validateDraft(time(draft, now));
  }
  if (draft.base_record?.deleted) fail('DRAFT_DELETED_ON_SERVER');
  if (draft.validation_error && !draft.deleted) fail('DRAFT_INVALID_PAYLOAD', draft.validation_error.field);
  const command = { command_id, entity_id: draft.entity_id, epoch: draft.epoch, base_version: draft.base_version,
    action: draft.deleted ? 'delete' : draft.base_version === 0 ? 'create' : 'update', payload: draft.deleted ? {} : clone(draft.payload) };
  draft.inflight = { command: checkedCommand(command, draft), revision: draft.revision };
  return validateDraft(time(draft, now));
}

/** Adopt exactly one existing immutable queue entry; drain older chains first. */
export function adoptInflightDraft(value, { command, revision = value.revision, now }) {
  const draft = validateDraft(value);
  if (draft.inflight && !equal(draft.inflight, { command, revision })) fail('DRAFT_COMMAND_ALREADY_INFLIGHT');
  draft.inflight = { command: checkedCommand(command, draft), revision };
  return validateDraft(time(draft, now));
}

function applyRemote(draft, record) {
  if (record === null) {
    if (draft.base_version > 0) fail('DRAFT_REMOTE_RECORD_MISSING');
    return draft;
  }
  if (record.version < draft.base_version) return draft;
  if (record.version === draft.base_version) {
    if (!equal(record, draft.base_record)) fail('DRAFT_SERVER_VERSION_CONFLICT');
    return draft;
  }
  if (draft.inflight || draft.revision > draft.ack_revision) {
    draft.conflict = conflict('remote_changed', draft.epoch, draft.server_scope, record);
  } else {
    sameType(draft.payload, record);
    bump(draft); draft.ack_revision = draft.revision;
    draft.base_record = clone(record); draft.base_version = record.version;
    Object.assign(draft, localPayload(payloadFromRecord(record)), { deleted: record.deleted, conflict: null });
  }
  return draft;
}

export function reconcileDraft(value, { epoch, server_scope, record, now }) {
  const draft = validateDraft(value), remote = checkedRecord(record, draft.entity_id);
  checkBinding(epoch, server_scope); if (epoch === null) fail('DRAFT_UNPAIRED');
  if (draft.epoch === null) { draft.epoch = epoch; draft.server_scope = server_scope; }
  if (draft.epoch !== epoch || draft.server_scope !== server_scope) {
    draft.conflict = conflict('branch_changed', epoch, server_scope, remote);
    return validateDraft(time(draft, now));
  }
  if(draft.conflict?.error === 'DEVICE_IDENTITY_CHANGED') { draft.conflict = conflict('branch_changed', epoch, server_scope, remote, 'DEVICE_IDENTITY_CHANGED'); return validateDraft(time(draft,now)); }
  // Never replace a newer already observed version with a stale page/response.
  if (draft.conflict?.kind === 'remote_changed' && remote && draft.conflict.record && remote.version < draft.conflict.record.version) return validateDraft(time(draft, now));
  if (draft.conflict?.kind === 'command_undone' && remote && remote.version > draft.base_version) {
    draft.conflict = conflict('remote_changed', epoch, server_scope, remote);
    return validateDraft(time(draft, now));
  }
  return validateDraft(time(applyRemote(draft, remote), now));
}

export function ackDraft(value, { receipt, now }) {
  const draft = validateDraft(value);
  if (!object(receipt) || !nonempty(receipt.command_id) || !['completed', 'conflict', 'failed', 'undone'].includes(receipt.status)) fail('INVALID_DRAFT_RECEIPT');
  for (const record of [receipt.record, receipt.current, receipt.details?.current, ...(Array.isArray(receipt.records) ? receipt.records : [])]) if (record !== undefined && record !== null) validateRecord(record);
  if (!draft.inflight || receipt.command_id !== draft.inflight.command.command_id) return draft;
  const flight = draft.inflight, observed = draft.conflict;
  if (receipt.undone === true || receipt.status === 'undone') {
    draft.inflight = null;
    if (observed?.kind !== 'branch_changed') draft.conflict = conflict('command_undone', draft.epoch, draft.server_scope, null, 'OPERATION_UNDONE');
    return validateDraft(time(draft, now));
  }
  if (receipt.status !== 'completed') {
    let remote = checkedRecord(receipt.details?.current ?? receipt.current ?? null, draft.entity_id);
    if (observed?.kind === 'remote_changed' && observed.record) {
      if (remote && remote.version === observed.record.version && !equal(remote, observed.record)) fail('DRAFT_SERVER_VERSION_CONFLICT');
      if (!remote || remote.version < observed.record.version) remote = observed.record;
    }
    draft.inflight = null;
    if (observed?.kind !== 'branch_changed') draft.conflict = conflict(receipt.status === 'conflict' || remote ? 'remote_changed' : 'command_failed', draft.epoch, draft.server_scope, remote, receipt.error ?? 'COMMAND_FAILED');
    return validateDraft(time(draft, now));
  }
  const committed = checkedRecord(receipt.record, draft.entity_id);
  if (!committed || committed.version !== flight.command.base_version + 1 || committed.deleted !== (flight.command.action === 'delete')) fail('INVALID_DRAFT_RECEIPT');
  const expectedPayload = flight.command.action === 'delete' ? payloadFromRecord(draft.base_record) : flight.command.payload;
  if (!equal(normalizedPayload(payloadFromRecord(committed)), normalizedPayload(expectedPayload))) fail('INVALID_DRAFT_RECEIPT');
  sameType(draft.payload, committed);
  draft.inflight = null; draft.base_version = committed.version; draft.base_record = committed;
  draft.ack_revision = flight.revision;
  if (draft.revision === flight.revision) Object.assign(draft, localPayload(payloadFromRecord(committed)), { deleted: committed.deleted });
  if (observed?.kind !== 'branch_changed') {
    draft.conflict = null;
    if (observed?.record) applyRemote(draft, observed.record);
  }
  return validateDraft(time(draft, now));
}

export function resolveDraft(value, { action, now, archived_command_id = null }) {
  const draft = validateDraft(value), issue = draft.conflict;
  if (!issue || !['keep_local', 'use_remote'].includes(action)) fail('DRAFT_RESOLUTION_REQUIRED');
  if (draft.inflight && issue.kind !== 'branch_changed') fail('DRAFT_COMMAND_UNCERTAIN');
  if (draft.inflight && archived_command_id !== draft.inflight.command.command_id) fail('DRAFT_ARCHIVE_REQUIRED');
  if (issue.kind === 'command_undone') fail('DRAFT_REFRESH_REQUIRED');
  let remote = issue.record;
  if (issue.kind === 'command_failed' && remote === null) remote = draft.base_record;
  if (action === 'keep_local' && remote?.deleted) fail('DRAFT_COPY_REQUIRED');
  if (remote) sameType(draft.payload, remote);
  if (action === 'use_remote' && remote === null) fail('DRAFT_COPY_OR_DISMISS_REQUIRED');
  draft.epoch = issue.epoch; draft.server_scope = issue.server_scope;
  draft.base_record = clone(remote); draft.base_version = remote?.version ?? 0;
  draft.inflight = null; draft.conflict = null;
  bump(draft);
  if (action === 'use_remote') {
    Object.assign(draft, localPayload(payloadFromRecord(remote)), { deleted: remote.deleted });
    draft.ack_revision = draft.revision;
  }
  return validateDraft(time(draft, now));
}

/** Explicit copy leaves the original draft and its uncertain command untouched. */
export function copyDraft(value, { entity_id, now }) {
  const draft = validateDraft(value);
  if (entity_id === draft.entity_id) fail('DRAFT_COPY_ID_REQUIRED');
  return createDraft({ entity_id, payload: draft.payload, now });
}

const PLAIN_MARKS = { bold: false, color: null, font_size: null, href: null };
export function isPlainNote(payload) {
  try {
    const checked = localPayload(payload).payload;
    const block = checked.content?.blocks?.[0];
    return checked.type === 'note' && checked.content.blocks.length === 1 && block.type === 'paragraph'
      && block.runs.length === 1 && equal(block.runs[0].marks, PLAIN_MARKS);
  } catch { return false; }
}
export function plainNotePayload({ title, text, block_id = 'body' }) {
  return localPayload({ title, type: 'note', content_version: 1, content: { blocks: [
    { id: block_id, type: 'paragraph', runs: [{ text, marks: { ...PLAIN_MARKS } }] }
  ] } }).payload;
}
export function plainNoteText(payload) {
  if (!isPlainNote(payload)) fail('DRAFT_RICH_CONTENT_READONLY');
  return payload.content.blocks[0].runs[0].text;
}
