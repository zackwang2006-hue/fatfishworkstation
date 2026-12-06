import { writeFileSync } from 'node:fs';
import * as api from '../contracts/draft.mjs';
import { event } from '../tests/event-support.mjs';

const p = (title, text = title) => api.plainNotePayload({ title, text });
const record = (version, title = '原文', deleted = false) => ({ id: 'note1', version, ...p(title), deleted, updated_at: version * 100 });
const binding = { epoch: 'epoch-a', server_scope: 'https://example.invalid' };
const create = { entity_id: 'note1', payload: p('原文'), now: 1 };
const fromServer = { ...create, ...binding, base_record: record(1) };
const prepare = { ...binding, command_id: 'command1', now: 3 };
const complete = { receipt: { command_id: 'command1', status: 'completed', record: record(1) }, now: 100 };
const cases = [
  { name: 'unpaired-edit-blank-title-persist-then-submit', steps: [
    ['createDraft', create], ['editDraft', { payload: p('', '未完成的标题也要保存'), now: 2 }],
    ['prepareDraft', prepare, 'DRAFT_INVALID_PAYLOAD'], ['editDraft', { payload: p('补好标题', '未完成的标题也要保存'), now: 4 }], ['prepareDraft', { ...prepare, now: 5 }]
  ] },
  { name: 'inflight-ten-new-revisions-old-ack-keeps-latest', steps: [
    ['createDraft', create], ['prepareDraft', prepare],
    ...Array.from({ length: 10 }, (_, i) => ['editDraft', { payload: p(`修订${i + 1}`), now: 4 + i }]),
    ['prepareDraft', { ...prepare, command_id: 'must-not-replace-original', now: 14 }],
    ['ackDraft', complete], ['prepareDraft', { ...prepare, command_id: 'command2', now: 101 }]
  ] },
  { name: 'clean-adopts-remote', steps: [['createDraft', fromServer], ['reconcileDraft', { ...binding, record: record(2, '远端修改'), now: 202 }]] },
  { name: 'dirty-remote-conflict-keep-local', steps: [['createDraft', fromServer], ['editDraft', { payload: p('本地修改'), now: 2 }], ['reconcileDraft', { ...binding, record: record(2, '远端修改'), now: 202 }], ['prepareDraft', prepare, 'DRAFT_CONFLICT'], ['resolveDraft', { action: 'keep_local', now: 203 }], ['prepareDraft', { ...prepare, now: 204 }]] },
  { name: 'dirty-remote-conflict-use-remote', steps: [['createDraft', fromServer], ['editDraft', { payload: p('本地修改'), now: 2 }], ['reconcileDraft', { ...binding, record: record(2, '远端修改'), now: 202 }], ['resolveDraft', { action: 'use_remote', now: 203 }]] },
  { name: 'remote-observed-own-inflight-commit', steps: [['createDraft', create], ['prepareDraft', prepare], ['reconcileDraft', { ...binding, record: record(1), now: 99 }], ['resolveDraft', { action: 'keep_local', now: 99 }, 'DRAFT_COMMAND_UNCERTAIN'], ['ackDraft', complete]] },
  { name: 'restore-same-version-pauses-old-command', steps: [['createDraft', create], ['prepareDraft', prepare], ['reconcileDraft', { ...binding, epoch: 'epoch-b', record: null, now: 101 }], ['prepareDraft', { ...prepare, epoch: 'epoch-b', now: 102 }, 'DRAFT_BRANCH_CHANGED'], ['ackDraft', complete], ['resolveDraft', { action: 'keep_local', now: 103 }], ['prepareDraft', { ...prepare, epoch: 'epoch-b', command_id: 'command2', now: 104 }]] },
  { name: 'different-server-same-epoch-pauses', steps: [['createDraft', fromServer], ['editDraft', { payload: p('草稿'), now: 2 }], ['reconcileDraft', { ...binding, server_scope: 'https://other.invalid', record: null, now: 3 }]] },
  { name: 'undone-receipt-is-not-current-base', steps: [['createDraft', create], ['prepareDraft', prepare], ['ackDraft', { ...complete, receipt: { ...complete.receipt, undone: true } }], ['resolveDraft', { action: 'keep_local', now: 101 }, 'DRAFT_REFRESH_REQUIRED'], ['reconcileDraft', { ...binding, record: record(2, '原文', true), now: 202 }], ['resolveDraft', { action: 'keep_local', now: 203 }, 'DRAFT_COPY_REQUIRED'], ['copyDraft', { entity_id: 'note2', now: 204 }]] },
  { name: 'replayed-old-receipt-does-not-rebase-new-command', steps: [['createDraft', create], ['prepareDraft', prepare], ['ackDraft', complete], ['editDraft', { payload: p('新稿'), now: 101 }], ['prepareDraft', { ...prepare, command_id: 'command2', now: 102 }], ['ackDraft', { ...complete, now: 103 }]] },
  { name: 'local-delete-never-creates-server-record', steps: [['createDraft', create], ['editDraft', { deleted: true, now: 2 }], ['prepareDraft', prepare]] },
  { name: 'server-delete-preserves-body', steps: [['createDraft', fromServer], ['editDraft', { deleted: true, now: 2 }], ['prepareDraft', prepare], ['ackDraft', { receipt: { command_id: 'command1', status: 'completed', record: record(2, '原文', true) }, now: 201 }]] },
  { name: 'rich-payload-remains-complete', steps: [['createDraft', { ...create, payload: { ...p('富文本'), content: { blocks: [{ id: 'q', type: 'quote', runs: [{ text: '引用', marks: { bold: true, color: '#ff0000', font_size: 20, href: 'https://example.invalid/a' } }] }] } } }], ['prepareDraft', prepare]] },
  { name: 'legacy-command-adopted-with-original-shape', steps: [['createDraft', { entity_id: 'note1', payload: { title: 'legacy' }, now: 1, ...binding }], ['adoptInflightDraft', { command: { command_id: 'old-command', entity_id: 'note1', ...{ epoch: binding.epoch }, base_version: 0, action: 'create', payload: { title: 'legacy' } }, now: 2 }], ['editDraft', { payload: { title: 'next' }, now: 3 }], ['prepareDraft', prepare]] },
  { name: 'wrong-body-receipt-does-not-ack', steps: [['createDraft', create], ['prepareDraft', prepare], ['ackDraft', { receipt: { ...complete.receipt, record: record(1, '错误正文') }, now: 100 }, 'INVALID_DRAFT_RECEIPT'], ['ackDraft', complete]] },
  { name: 'branch-resolution-needs-archived-command', steps: [['createDraft', create], ['prepareDraft', prepare], ['reconcileDraft', { ...binding, epoch: 'epoch-b', record: null, now: 101 }], ['resolveDraft', { action: 'keep_local', now: 102 }, 'DRAFT_ARCHIVE_REQUIRED'], ['resolveDraft', { action: 'keep_local', archived_command_id: 'command1', now: 103 }]] },
  { name: 'same-version-observed-different-body-rejects-ack', steps: [['createDraft', create], ['prepareDraft', prepare], ['reconcileDraft', { ...binding, record: record(1, '错误正文'), now: 99 }], ['ackDraft', complete, 'DRAFT_SERVER_VERSION_CONFLICT']] },
  { name: 'event-inflight-continues-editing-with-complete-payload', steps: [
    ['createDraft', { ...create, payload: { title: '活动', event: event({ reminder_minutes: [60, 1440] }) } }], ['prepareDraft', prepare],
    ['editDraft', { payload: { title: '活动改期', event: event({ start_at: 1806631200000, end_at: 1806634800000, reminder_minutes: [30] }) }, now: 4 }],
    ['ackDraft', { receipt: { command_id: 'command1', status: 'completed', record: { id: 'note1', version: 1, title: '活动', event: event({ reminder_minutes: [1440, 60] }), deleted: false, updated_at: 100 } }, now: 100 }]
  ] },
];
const output = cases.map(test => {
  let state;
  return { name: test.name, steps: test.steps.map(([op, args, expectedError]) => {
    try {
      const next = op === 'createDraft' ? api[op](args) : api[op](state, args);
      if (expectedError) throw new Error(`Expected ${expectedError} in ${test.name}`);
      state = next; return { op, args, expected: state };
    } catch (error) {
      if (error.code !== expectedError) throw error;
      return { op, args, error: expectedError, expected: state };
    }
  }) };
});
writeFileSync(new URL('../contracts/draft-fixtures.json', import.meta.url), JSON.stringify({ schema_version: 1, cases: output }, null, 2) + '\n');
console.log(`Wrote ${output.length} draft fixtures`);
