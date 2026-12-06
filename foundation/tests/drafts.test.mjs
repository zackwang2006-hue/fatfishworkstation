import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync, writeFileSync, mkdtempSync, rmSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join, resolve, sep } from 'node:path';
import { once } from 'node:events';
import * as draft from '../contracts/draft.mjs';
import { Store } from '../store.mjs';
import { createServer } from '../server.mjs';
import { event } from './event-support.mjs';
import { validateEvent } from '../contracts/event.mjs';

const clone = structuredClone;
const binding = { epoch: 'epoch-a', server_scope: 'https://example.invalid' };
const note = (title = '标题', text = title) => draft.plainNotePayload({ title, text });
const record = (version, payload = note(), deleted = false) => ({ id: 'n', version, ...payload, deleted, updated_at: version * 100 });
const fresh = (payload = note()) => draft.createDraft({ entity_id: 'n', payload, now: 1 });
const paired = () => draft.createDraft({ entity_id: 'n', payload: note(), base_record: record(1), ...binding, now: 1 });
const prepare = value => draft.prepareDraft(value, { ...binding, command_id: 'cmd', now: 2 });
const receipt = (r = record(1), command_id = 'cmd') => ({ command_id, status: 'completed', record: r });
const code = expected => error => error.code === expected;

const fixtures = JSON.parse(readFileSync(new URL('../contracts/draft-fixtures.json', import.meta.url), 'utf8'));
for (const fixture of fixtures.cases) test(`shared draft fixture: ${fixture.name}`, () => {
  let state;
  for (const step of fixture.steps) {
    const input = clone(state);
    const call = () => step.op === 'createDraft' ? draft[step.op](step.args) : draft[step.op](state, step.args);
    if (step.error) assert.throws(call, code(step.error)); else state = call();
    assert.deepEqual(state, step.expected);
    if (input) assert.deepEqual(draft.validateDraft(input), input);
  }
});

test('revisions, unknown versions/types and extra state fields fail without truncating original data', () => {
  const valid = fresh();
  for (const [key, value, expected] of [
    ['schema_version', 2, 'DRAFT_VERSION_UNSUPPORTED'], ['revision', 0, 'INVALID_DRAFT'],
    ['revision', Number.MAX_SAFE_INTEGER + 1, 'INVALID_DRAFT'], ['ack_revision', 2, 'INVALID_DRAFT'],
    ['ack_revision', 1, 'INVALID_DRAFT_ACK_REVISION'], ['unknown', true, 'INVALID_DRAFT']
  ]) assert.throws(() => draft.validateDraft({ ...valid, [key]: value }), code(expected));
  assert.throws(() => fresh({ ...note(), content_version: 9 }), code('CONTENT_VERSION_UNSUPPORTED'));
  assert.throws(() => fresh({ ...note(), type: 'future' }), code('RECORD_TYPE_UNSUPPORTED'));
  assert.throws(() => fresh({ ...note(), content: { blocks: [{ future: true }] } }), code('INVALID_PAYLOAD'));
  assert.equal(valid.payload.content.blocks[0].runs[0].text, '标题');
});

test('blank title is durable raw input, never silently filled; unknown fields still rejected', () => {
  const d = draft.editDraft(fresh(), { payload: note('  ', '输入中'), now: 2 });
  assert.equal(d.payload.title, '  '); assert.equal(draft.plainNoteText(d.payload), '输入中');
  assert.deepEqual(d.validation_error, { code: 'INVALID_PAYLOAD', field: 'title' });
  assert.throws(() => prepare(d), code('DRAFT_INVALID_PAYLOAD'));
  assert.deepEqual(draft.validateDraft(JSON.parse(JSON.stringify(d))), d);
  assert.throws(() => fresh({ ...note(''), extra: true }), code('INVALID_PAYLOAD'));
});

test('plain helpers reject rich content and preserve exact characters and existing block id', () => {
  const p = draft.plainNotePayload({ title: '文本', text: '首行\n第二行🦈', block_id: 'old-body' });
  assert.equal(draft.isPlainNote(p), true); assert.equal(draft.plainNoteText(p), '首行\n第二行🦈');
  assert.equal(p.content.blocks[0].id, 'old-body');
  const rich = clone(p); rich.content.blocks[0].runs[0].marks.bold = true;
  assert.equal(draft.isPlainNote(rich), false);
  assert.throws(() => draft.plainNoteText(rich), code('DRAFT_RICH_CONTENT_READONLY'));
  const state = fresh(rich); assert.deepEqual(prepare(state).inflight.command.payload, rich);
});

test('wrong-body receipt rejected atomically for typed and basic, including delete', () => {
  for (const payload of [note(), { title: '标题' }]) {
    const d = prepare(fresh(payload)), before = clone(d);
    assert.throws(() => draft.ackDraft(d, { receipt: receipt(record(1, { ...payload, title: '别人正文' })), now: 3 }), code('INVALID_DRAFT_RECEIPT'));
    assert.deepEqual(d, before);
  }
  let d = draft.editDraft(paired(), { deleted: true, now: 2 }); d = prepare(d);
  assert.throws(() => draft.ackDraft(d, { receipt: receipt(record(2, note('篡改'), true)), now: 3 }), code('INVALID_DRAFT_RECEIPT'));
});

test('legacy event normalized receipt accepted while queued payload is unchanged', () => {
  const payload = { title: '日程', event: event({ reminder_minutes: [60, 1440] }) };
  const d = prepare(fresh(payload));
  const accepted = draft.ackDraft(d, { receipt: receipt(record(1, { title: payload.title, event: validateEvent(payload.event) })), now: 3 });
  assert.deepEqual(d.inflight.command.payload.event.reminder_minutes, [60, 1440]);
  assert.deepEqual(accepted.payload.event.reminder_minutes, [1440, 60]);
  assert.equal(accepted.ack_revision, accepted.revision);
});

test('same-version observed remote with different body rejects ack and preserves original inflight', () => {
  const d = draft.reconcileDraft(prepare(fresh()), { ...binding, record: record(1, note('另一正文')), now: 3 });
  assert.throws(() => draft.ackDraft(d, { receipt: receipt(), now: 4 }), code('DRAFT_SERVER_VERSION_CONFLICT'));
  assert.equal(d.inflight.command.command_id, 'cmd');
});

test('newer observed remote plus late ack keeps later local revision in conflict', () => {
  let d = prepare(fresh());
  d = draft.editDraft(d, { payload: note('最新本地'), now: 3 });
  d = draft.reconcileDraft(d, { ...binding, record: record(2, note('远端新正文')), now: 4 });
  d = draft.ackDraft(d, { receipt: receipt(), now: 5 });
  assert.equal(d.ack_revision, 1); assert.equal(d.revision, 2);
  assert.equal(d.payload.title, '最新本地'); assert.equal(d.base_version, 1);
  assert.equal(d.conflict.record.version, 2); assert.equal(d.inflight, null);
});

test('clean late ack adopts a newer observed record and cannot roll it back', () => {
  let d = draft.reconcileDraft(prepare(fresh()), { ...binding, record: record(2, note('远端新正文')), now: 3 });
  d = draft.ackDraft(d, { receipt: receipt(), now: 4 });
  assert.equal(d.payload.title, '远端新正文'); assert.equal(d.base_version, 2);
  assert.equal(d.ack_revision, d.revision);
  assert.deepEqual(draft.ackDraft(d, { receipt: receipt(), now: 5 }), d);
});

test('branch resolution of uncertain command requires durable archive acknowledgement', () => {
  const d = draft.reconcileDraft(prepare(fresh()), { ...binding, epoch: 'new-epoch', record: null, now: 3 });
  assert.throws(() => draft.resolveDraft(d, { action: 'keep_local', now: 4 }), code('DRAFT_ARCHIVE_REQUIRED'));
  const next = draft.resolveDraft(d, { action: 'keep_local', archived_command_id: 'cmd', now: 4 });
  assert.equal(next.epoch, 'new-epoch'); assert.equal(next.inflight, null); assert.equal(next.payload.title, '标题');
  assert.equal(d.inflight.command.command_id, 'cmd');
});

test('unknown typed receipt cannot acknowledge an inflight command', () => {
  const d = prepare(fresh());
  assert.throws(() => draft.ackDraft(d, { receipt: receipt({ ...record(1), content_version: 2 }), now: 3 }), code('CONTENT_VERSION_UNSUPPORTED'));
  assert.equal(d.ack_revision, 0); assert.equal(d.inflight.command.command_id, 'cmd');
});

test('record disappearance is not mistaken for permission to recreate an existing record', () => {
  assert.throws(() => draft.reconcileDraft(paired(), { ...binding, record: null, now: 2 }), code('DRAFT_REMOTE_RECORD_MISSING'));
  assert.throws(() => draft.editDraft(paired(), { payload: { title: '丢正文' }, now: 2 }), code('DRAFT_TYPE_CHANGE_FORBIDDEN'));
});

test('HTTP durable prepare/crash/ack/re-edit uses one immutable command and full typed payload', async t => {
  const directory = mkdtempSync(join(tmpdir(), 'jingjing-draft-http-'));
  const store = new Store(join(directory, 'store.sqlite')), device = store.issueDevice('draft-test');
  const server = createServer(store, { logger: () => {} }); server.listen(0, '127.0.0.1'); await once(server, 'listening');
  t.after(async () => { await new Promise(resolve => server.close(resolve)); store.close(); assert.ok(resolve(directory).startsWith(resolve(tmpdir()) + sep)); rmSync(directory, { recursive: true, force: true }); });
  const origin = `http://127.0.0.1:${server.address().port}`, path = join(directory, 'draft.json');
  const pair = { epoch: store.epoch, server_scope: origin };
  const send = async command => {
    const response = await fetch(origin + '/v1/records', { method: 'POST', headers: { Authorization: `Bearer ${device.token}`, 'X-Jingjing-Protocol': '4', 'Content-Type': 'application/json' }, body: JSON.stringify(command) });
    assert.equal(response.status, 200); return response.json();
  };
  let d = fresh();
  for (let round = 0; round < 20; round++) {
    if (round) d = draft.editDraft(d, { payload: note(`第${round}轮`), now: 100 + round });
    d = draft.prepareDraft(d, { ...pair, command_id: `draft-${round}`, now: 200 + round });
    writeFileSync(path, JSON.stringify(d));
    const immutable = clone(d.inflight.command);
    const committed = await send(immutable); // The HTTP response is deliberately lost.
    d = draft.validateDraft(JSON.parse(readFileSync(path, 'utf8'))); // Process restart.
    d = draft.editDraft(d, { payload: note(`第${round}轮发送期间的新输入`), now: 300 + round });
    writeFileSync(path, JSON.stringify(d));
    d = draft.prepareDraft(d, { ...pair, command_id: 'must-not-use', now: 400 + round });
    assert.deepEqual(d.inflight.command, immutable);
    const replayed = await send(d.inflight.command); assert.deepEqual(replayed, committed);
    d = draft.ackDraft(d, { receipt: replayed, now: 500 + round });
    assert.equal(d.base_version, round + 1); assert.equal(d.payload.title, `第${round}轮发送期间的新输入`);
    assert.equal(d.ack_revision, d.revision - 1);
  }
  assert.equal(store.db.prepare('SELECT count(*) AS n FROM commands').get().n, 20);
  assert.equal(store.record('n').version, 20);
});
