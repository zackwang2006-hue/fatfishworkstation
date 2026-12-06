/** Protocol 4 record contract. Pure JS; validation preserves supplied JSON exactly. */
import { validateEvent } from './event.mjs';
import { validateBillContent } from './bill.mjs';

export class ContractError extends Error {
  constructor(code, field, cause) { super(code, cause ? { cause } : undefined); this.code = code; this.field = field; }
}
const own = (value, key) => Object.prototype.hasOwnProperty.call(value, key);
const fail = (field, code = 'INVALID_PAYLOAD') => { throw new ContractError(code, field); };
const object = value => value !== null && typeof value === 'object' && !Array.isArray(value);
const clone = value => JSON.parse(JSON.stringify(value));
const ID = /^[A-Za-z0-9_-]{1,100}$/;
const SHA = /^[0-9a-f]{64}$/;
function fields(value, required, optional, field) {
  if (!object(value) || required.some(key => !own(value, key)) || Object.keys(value).some(key => !required.includes(key) && !optional.includes(key))) fail(field);
}
function string(value, limit, field, required = false) {
  if (typeof value !== 'string' || value.length > limit || (required && !value.trim())) fail(field);
}
function safeLink(value) {
  if (value === null) return;
  string(value, 2000, 'marks.href', true);
  if (!/^https?:\/\//i.test(value) || /[\s\\\u0000-\u001f\u007f]/u.test(value)) fail('marks.href');
  let url; try { url = new URL(value); } catch { fail('marks.href'); }
  if (!['https:', 'http:'].includes(url.protocol) || !url.hostname || url.username || url.password) fail('marks.href');
}

/** Rich text is structured data, never HTML. Every formatting field is explicit. */
export function validateNoteContent(content) {
  fields(content, ['blocks'], [], 'content');
  if (!Array.isArray(content.blocks) || content.blocks.length > 1000) fail('blocks');
  const ids = new Set(); let runCount = 0, textLength = 0;
  for (const block of content.blocks) {
    if (!object(block) || typeof block.id !== 'string' || !ID.test(block.id) || ids.has(block.id)) fail('block.id');
    ids.add(block.id);
    if (block.type === 'image') {
      fields(block, ['id', 'type', 'attachment_id', 'alt'], [], 'image');
      if (typeof block.attachment_id !== 'string' || !SHA.test(block.attachment_id)) fail('image.attachment_id');
      string(block.alt, 1000, 'image.alt'); textLength += block.alt.length;
    } else {
      const extra = block.type === 'heading' ? ['level'] : block.type === 'list_item' ? ['style', 'indent'] : [];
      if (!['paragraph', 'quote', 'heading', 'list_item'].includes(block.type)) fail('block.type');
      fields(block, ['id', 'type', 'runs', ...extra], [], 'block');
      if (block.type === 'heading' && ![1, 2, 3].includes(block.level)) fail('heading.level');
      if (block.type === 'list_item' && (!['bullet', 'ordered'].includes(block.style) || !Number.isInteger(block.indent) || block.indent < 0 || block.indent > 6)) fail('list_item');
      if (!Array.isArray(block.runs)) fail('runs');
      runCount += block.runs.length; if (runCount > 10000) fail('runs.limit');
      for (const run of block.runs) {
        fields(run, ['text', 'marks'], [], 'run'); string(run.text, 200000, 'run.text'); textLength += run.text.length;
        fields(run.marks, ['bold', 'color', 'font_size', 'href'], [], 'marks');
        if (typeof run.marks.bold !== 'boolean' || (run.marks.color !== null && (typeof run.marks.color !== 'string' || !/^#[0-9a-f]{6}$/i.test(run.marks.color))) || ![null, 12, 14, 16, 18, 20, 24, 32].includes(run.marks.font_size)) fail('marks');
        safeLink(run.marks.href);
      }
    }
    if (textLength > 200000) fail('text.limit');
  }
  if (new TextEncoder().encode(JSON.stringify(content)).length > 512 * 1024) fail('content.bytes');
  return clone(content);
}

export function validateRelationContent(content) {
  fields(content, ['source_id', 'target', 'relation'], [], 'content');
  if (typeof content.source_id !== 'string' || !ID.test(content.source_id) || content.relation !== 'reference') fail('relation');
  fields(content.target, ['kind', 'id'], [], 'target');
  if (!['record', 'attachment'].includes(content.target.kind) || typeof content.target.id !== 'string' || !(content.target.kind === 'attachment' ? SHA : ID).test(content.target.id)) fail('target');
  return clone(content);
}

export function validateLifeNodeContent(content) {
  fields(content, ['parent_id', 'description', 'order', 'attention', 'knowledge'], [], 'life_node');
  if (content.parent_id !== null && (typeof content.parent_id !== 'string' || !ID.test(content.parent_id))) fail('parent_id');
  string(content.description, 20000, 'description');
  if (!Number.isSafeInteger(content.order) || content.order < 0 || content.order > 1000000) fail('order');
  if (content.attention !== null && (!Number.isInteger(content.attention) || content.attention < 0 || content.attention > 100)) fail('attention');
  if (!Array.isArray(content.knowledge) || content.knowledge.length > 1000) fail('knowledge');
  const ids = new Set();
  for (const item of content.knowledge) {
    fields(item, ['id', 'title', 'completed'], [], 'knowledge.item');
    if (typeof item.id !== 'string' || !ID.test(item.id) || ids.has(item.id)) fail('knowledge.id');
    ids.add(item.id); string(item.title, 500, 'knowledge.title', true);
    if (typeof item.completed !== 'boolean') fail('knowledge.completed');
  }
  if (new TextEncoder().encode(JSON.stringify(content)).length > 512 * 1024) fail('content.bytes');
  return clone(content);
}

function calendarDate(value) {
  if (typeof value !== 'string' || !/^\d{4}-\d{2}-\d{2}$/.test(value) || value < '0001-01-01') return false;
  const time = Date.parse(value + 'T00:00:00Z');
  return Number.isFinite(time) && new Date(time).toISOString().slice(0, 10) === value;
}
export function validateAchievementContent(content) {
  fields(content, ['kind', 'description', 'date', 'achieved', 'photos'], [], 'achievement');
  if (!['record', 'goal'].includes(content.kind) || typeof content.achieved !== 'boolean') fail('achievement.kind');
  string(content.description, 20000, 'description');
  if (content.kind === 'record' && !content.achieved) fail('achievement.achieved');
  if (content.achieved ? !calendarDate(content.date) : content.date !== null) fail('achievement.date');
  if (!Array.isArray(content.photos) || content.photos.length > 20) fail('achievement.photos');
  const ids = new Set();
  for (const photo of content.photos) {
    fields(photo, ['attachment_id', 'alt'], [], 'photo');
    if (typeof photo.attachment_id !== 'string' || !SHA.test(photo.attachment_id) || ids.has(photo.attachment_id)) fail('photo.attachment_id');
    ids.add(photo.attachment_id); string(photo.alt, 1000, 'photo.alt');
  }
  return clone(content);
}

function validateTyped(payload) {
  if (!['note', 'relation', 'life_node', 'achievement', 'bill_account', 'bill_entry'].includes(payload.type)) fail('type', 'RECORD_TYPE_UNSUPPORTED');
  if (payload.content_version !== 1) fail('content_version', 'CONTENT_VERSION_UNSUPPORTED');
  fields(payload, ['title', 'type', 'content_version', 'content'], [], 'payload');
  string(payload.title, 500, 'title', true);
  if (payload.type === 'note') validateNoteContent(payload.content);
  else if (payload.type === 'relation') validateRelationContent(payload.content);
  else if (payload.type === 'life_node') validateLifeNodeContent(payload.content);
  else if (payload.type === 'achievement') validateAchievementContent(payload.content);
  else validateBillContent(payload.content, payload.type, fail);
}
function hasTypedFields(value) { return ['type', 'content_version', 'content'].some(key => own(value, key)); }

/** Deletes return {}, while callers retain the ORIGINAL queued command for idempotency. */
export function validatePayload(payload, { action = 'create' } = {}) {
  if (!['create', 'update', 'delete'].includes(action) || !object(payload)) fail('payload');
  if (action === 'delete') {
    // Historical deletes could carry valid legacy title/event; never rewrite persisted commands.
    fields(payload, [], ['title', 'event'], 'payload');
    if (own(payload, 'title')) string(payload.title, 500, 'title');
    if (own(payload, 'event')) validateEvent(payload.event);
    return {};
  }
  if (hasTypedFields(payload)) validateTyped(payload);
  else {
    fields(payload, ['title'], ['event'], 'payload'); string(payload.title, 500, 'title', true);
    if (own(payload, 'event')) validateEvent(payload.event);
  }
  return clone(payload);
}

export function validateRecord(record) {
  try {
    if (!object(record)) fail('record');
    fields(record, ['id', 'version', 'title', 'deleted', 'updated_at'], ['event', 'type', 'content_version', 'content'], 'record');
    if (typeof record.id !== 'string' || !record.id || record.id.length > 100 || !Number.isSafeInteger(record.version) || record.version < 1 || typeof record.deleted !== 'boolean' || !Number.isSafeInteger(record.updated_at) || record.updated_at < 0) fail('record.metadata');
    const payload = { title: record.title };
    if (own(record, 'event')) payload.event = record.event;
    for (const key of ['type', 'content_version', 'content']) if (own(record, key)) payload[key] = record[key];
    if (hasTypedFields(record)) validateTyped(payload);
    else {
      // Older cache contracts accepted an empty legacy title. Do not invent a replacement.
      string(record.title, 500, 'title'); if (own(record, 'event')) validateEvent(record.event);
    }
    return clone(record);
  } catch (error) {
    if (error.code === 'RECORD_TYPE_UNSUPPORTED' || error.code === 'CONTENT_VERSION_UNSUPPORTED') throw error;
    throw new ContractError('INVALID_SERVER_RECORD', error.field ?? 'record', error);
  }
}

export function recordType(record) {
  if (!object(record)) fail('record', 'INVALID_SERVER_RECORD');
  if (hasTypedFields(record)) {
    if (!['note', 'relation', 'life_node', 'achievement', 'bill_account', 'bill_entry'].includes(record.type)) fail('type', 'RECORD_TYPE_UNSUPPORTED');
    if (record.content_version !== 1) fail('content_version', 'CONTENT_VERSION_UNSUPPORTED');
    return record.type;
  }
  return own(record, 'event') ? 'event' : 'basic';
}

export function payloadFromRecord(record) {
  const checked = validateRecord(record), payload = { title: checked.title };
  for (const key of ['event', 'type', 'content_version', 'content']) if (own(checked, key)) payload[key] = checked[key];
  return payload;
}
