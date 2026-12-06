/** Shared display/edit semantics for note content version 1. No HTML is accepted. */
import { validateNoteContent, validatePayload, recordType } from './record.mjs';

export function richNotePayload(title, content) {
  const payload = { title, type: 'note', content_version: 1, content: validateNoteContent(content) };
  // An empty title is valid local input, but never a valid server command.
  validatePayload(typeof title === 'string' && title.length <= 500 && !title.trim() ? { ...payload, title: '未命名笔记' } : payload);
  return payload;
}

/** Runs concatenate without invented spaces; blocks form separate text lines. */
export function noteSearchText(content) {
  return validateNoteContent(content).blocks.map(block => block.type === 'image'
    ? block.alt : block.runs.map(run => run.text).join('')).join('\n');
}

export function imageDependencies(content) {
  return [...new Set(validateNoteContent(content).blocks.filter(block => block.type === 'image').map(block => block.attachment_id))];
}

/** A missing local binary does not hide an existing attachment relation. */
export function relationIsVisible(relation, records) {
  if (!relation || relation.deleted || recordType(relation) !== 'relation') return false;
  const rows = records instanceof Map ? records : new Map(records.map(record => [record.id, record]));
  const active = id => { const record = rows.get(id); return !!record && !record.deleted && recordType(record) !== 'relation'; };
  const { source_id, target } = relation.content;
  return active(source_id) && (target.kind === 'attachment' || active(target.id));
}
