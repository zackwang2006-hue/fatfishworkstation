import test from 'node:test';
import assert from 'node:assert/strict';
import { mkdtemp, mkdir, rm, readFile } from 'node:fs/promises';
import { join, resolve, sep } from 'node:path';
import { fileURLToPath } from 'node:url';
import { once } from 'node:events';
import { randomBytes, createCipheriv, createDecipheriv } from 'node:crypto';
import { Store } from '../../../foundation/store.mjs';
import { createServer } from '../../../foundation/server.mjs';
import { DesktopController } from '../controller.mjs';
import { CredentialVault, validateBaseUrl } from '../vault.mjs';
import { planReminders } from '../shared.mjs';
import { LocalReminders } from '../reminders.mjs';
import { LocalDatabase as LegacyDatabase } from './fixtures/sqlite-v1.mjs';
import { OfflineQueue, ServerCache } from '../shared.mjs';
import { commandChecksum } from '../local-database.mjs';

const testRoot = fileURLToPath(new URL('../.test-data/', import.meta.url));
async function fixture(t, initialize) {
  await mkdir(testRoot, { recursive: true }); const root = await mkdtemp(join(testRoot, 'controller-'));
  const store = new Store(join(root, 'server.sqlite')), device = store.issueDevice('Windows test');
  const server = createServer(store, { logger() {} });
  for (;;) { server.listen(0, '127.0.0.1'); await once(server, 'listening'); try { await fetch(`http://127.0.0.1:${server.address().port}/health`); break; } catch (error) { if (error.cause?.message !== 'bad port') throw error; await new Promise(done => server.close(done)); } }
  const controllers = [];
  t.after(async () => { for (const item of controllers) await item.close(); await new Promise(done => server.close(done)); store.close(); assert.ok(resolve(root).startsWith(resolve(testRoot) + sep)); await rm(root, { recursive: true, force: true }); });
  const key = randomBytes(32), crypto = {
    async isAvailable() { return true; },
    async encrypt(value) { const iv = randomBytes(12), cipher = createCipheriv('aes-256-gcm', key, iv); return Buffer.concat([iv, cipher.update(value), cipher.final(), cipher.getAuthTag()]); },
    async decrypt(value) { const decipher = createDecipheriv('aes-256-gcm', key, value.subarray(0, 12)); decipher.setAuthTag(value.subarray(-16)); return Buffer.concat([decipher.update(value.subarray(12, -16)), decipher.final()]).toString(); }
  };
  const baseUrl = `http://127.0.0.1:${server.address().port}`, vaultPath = join(root, 'credentials.json');
  const vault = await new CredentialVault(vaultPath, crypto).open(); await vault.save(device, baseUrl);
  await initialize?.({ root, store, baseUrl, actor: store.authenticate(device.token) });
  const controller = await DesktopController.open({ dataDir: root, vault }); await controller.settings({ baseUrl });
  controllers.push(controller);
  async function reopen() { for (const item of controllers) await item.close(); const next = await DesktopController.open({ dataDir: root, vault }); controllers.push(next); return next; }
  return { root, store, device, server, baseUrl, vault, vaultPath, crypto, controller, reopen, actor: store.authenticate(device.token) };
}

test('desktop overlay and persistent queue retain chained offline edits and later synchronize', async t => {
  const f = await fixture(t); let controller = f.controller;
  await assert.rejects(controller.saveRecord({ title: 'Too early' }), /INITIAL_SYNC_REQUIRED/);
  await controller.sync();
  controller.fetcher = async () => { throw Error('offline'); };
  await controller.saveRecord({ title: 'Offline title' }); const id = controller.snapshot().records[0].id;
  await controller.saveRecord({ id, title: 'Edited offline' });
  assert.equal(controller.snapshot().records[0].title, 'Edited offline'); assert.equal(controller.snapshot().pendingCount, 2);
  await assert.rejects(controller.sync()); assert.equal(controller.snapshot().pendingCount, 2);
  controller = await f.reopen();
  assert.equal(controller.snapshot().records[0].title, 'Edited offline');
  await controller.sync(); assert.equal(f.store.record(id).title, 'Edited offline'); assert.equal(f.store.record(id).version, 2);
  assert.equal(controller.snapshot().pendingCount, 0); assert.equal(controller.snapshot().records[0].localState, 'synced');
  assert.equal(JSON.stringify(controller.snapshot()).includes(f.device.token), false);
});

test('desktop exposes conflicts, preserves original content and resolves with a new confirmed command', async t => {
  const f = await fixture(t), c = f.controller; await c.sync(); await c.saveRecord({ title: 'Original' }); await c.sync();
  const id = c.snapshot().records[0].id; await c.saveRecord({ id, title: 'Offline changed' });
  f.store.manual(f.actor, { epoch: f.store.epoch, command_id: 'other-device', entity_id: id, base_version: 1, action: 'update', payload: { title: 'Other device wins' } });
  await c.sync(); const conflict = c.snapshot().queue.find(row => row.state === 'conflict');
  assert.equal(conflict.command.payload.title, 'Offline changed'); assert.equal(c.snapshot().records[0].title, 'Offline changed');
  await c.resolve({ commandId: conflict.command.command_id, title: 'Reviewed merge' }); await c.sync();
  assert.equal(f.store.record(id).title, 'Reviewed merge');
  assert.equal(c.snapshot().queue.find(row => row.command.command_id === conflict.command.command_id).resolved, true);
  assert.equal(c.snapshot().records[0].title, 'Reviewed merge');
});

test('desktop deletion, online undo and proposal confirm/cancel use actual server transactions', async t => {
  const f = await fixture(t), c = f.controller; await c.sync(); await c.saveRecord({ title: 'Keep me' }); await c.sync();
  const id = c.snapshot().records[0].id; await c.deleteRecord({ id });
  assert.equal(c.snapshot().records[0].deleted, true); await c.sync(); assert.equal(c.snapshot().records.length, 0);
  const deleted = c.snapshot().queue.find(row => row.command.action === 'delete');
  await c.undo({ commandId: deleted.command.command_id }); assert.equal(c.snapshot().records[0].title, 'Keep me');
  await c.createProposal({ title: 'Confirmed proposal' }); const first = c.snapshot().proposals.find(row => row.status === 'pending');
  assert.equal(f.store.list(f.actor).length, 1); await c.decide({ proposalId: first.id, decision: 'confirm' });
  assert.equal(f.store.list(f.actor).length, 2);
  await c.createProposal({ title: 'Cancelled proposal' }); const second = c.snapshot().proposals.find(row => row.status === 'pending');
  await c.decide({ proposalId: second.id, decision: 'cancel' }); assert.equal(f.store.list(f.actor).length, 2);
  assert.equal(c.snapshot().proposals.find(row => row.id === second.id).status, 'cancelled');
});

test('lost online confirmation response reuses the persisted command ID after reopening', async t => {
  const f = await fixture(t); let c = f.controller; await c.sync(); await c.createProposal({ title: 'Only once' });
  const proposal = c.snapshot().proposals[0];
  c.fetcher = async (...args) => { const result = await fetch(...args); if (String(args[0]).endsWith('/decision')) { await result.json(); throw Error('lost response'); } return result; };
  await assert.rejects(c.decide({ proposalId: proposal.id, decision: 'confirm' }));
  const unresolved = c.snapshot().operations.find(row => row.kind === 'decision'); assert.equal(unresolved.status, 'uncertain');
  c = await f.reopen();
  await c.retryOperation({ id: unresolved.id });
  assert.equal(f.store.list(f.actor).length, 1); assert.equal(f.store.pull(f.actor).changes.length, 1);
  assert.equal(c.snapshot().operations.find(row => row.id === unresolved.id).body.command_id, unresolved.body.command_id);
});

test('vault persists encrypted data, binds credentials to one service and rejects unsafe base URLs', async t => {
  const f = await fixture(t), text = await readFile(f.vaultPath, 'utf8');
  assert.equal(text.includes(f.device.token), false); assert.equal(text.includes('Windows test'), false);
  const reopened = await new CredentialVault(f.vaultPath, f.crypto).open(); assert.equal(reopened.token(f.baseUrl), f.device.token);
  assert.throws(() => reopened.token('https://another.example'), /IMPORT_CREDENTIALS/);
  for (const url of ['http://external.example', 'file:///tmp', 'https://user:secret@example.com', 'https://example.com/path', 'https://example.com/?token=x']) assert.throws(() => validateBaseUrl(url), /INVALID_SERVER_URL/);
  await f.controller.settings({ baseUrl: 'https://another.example' }); assert.equal(f.controller.snapshot().credentials.configured, false);
});

test('restored server epoch keeps offline commands bound to old history until explicitly rebuilt', async t => {
  const f = await fixture(t), c = f.controller; await c.sync(); await c.saveRecord({ title: 'Unsynced before restore' });
  const old = c.snapshot().queue[0].command;
  f.store.invalidateAllDevices(); await f.vault.save(f.store.issueDevice('Repaired'), f.baseUrl);
  await assert.rejects(c.sync(), /SYNC_RESET_REQUIRED/); assert.equal(c.snapshot().queue[0].command.epoch, old.epoch);
  await c.resetCache(); await c.sync();
  assert.equal(c.snapshot().queue[0].state, 'failed'); assert.equal(c.snapshot().queue[0].command.epoch, old.epoch);
  await assert.rejects(c.retry({ commandId: old.command_id }), /EPOCH_REQUIRES_NEW_COMMAND/);
  await c.resolve({ commandId: old.command_id, title: 'Reviewed after restore' }); await c.sync();
  assert.equal(c.snapshot().records[0].title, 'Reviewed after restore');
});

test('a conflicted offline predecessor blocks later local versions from accidentally matching another device', async t => {
  const f = await fixture(t), c = f.controller; await c.sync(); await c.saveRecord({ title: 'Original' }); await c.sync();
  const id = c.snapshot().records[0].id;
  await c.saveRecord({ id, title: 'First offline edit' }); await c.saveRecord({ id, title: 'Second offline edit' });
  f.store.manual(f.actor, { epoch: f.store.epoch, command_id: 'external-update', entity_id: id, base_version: 1, action: 'update', payload: { title: 'External version two' } });
  await c.sync();
  assert.equal(f.store.record(id).title, 'External version two'); assert.equal(f.store.record(id).version, 2);
  const [first, second] = c.snapshot().queue.slice(1);
  assert.equal(first.state, 'conflict'); assert.equal(second.state, 'failed'); assert.equal(second.last_error, 'DEPENDENCY_BLOCKED');
  await assert.rejects(c.retry({ commandId: second.command.command_id }), /RESOLVE_CONFLICT_FIRST/);
  assert.equal(c.snapshot().records[0].title, 'Second offline edit');
  await c.resolve({ commandId: second.command.command_id, title: 'Reviewed final local content' }); await c.sync();
  assert.equal(f.store.record(id).title, 'Reviewed final local content'); assert.equal(f.store.record(id).version, 3);
  assert.equal(c.snapshot().pendingCount, 0);
  assert.ok(c.snapshot().queue.filter(row => [first.command.command_id, second.command.command_id].includes(row.command.command_id)).every(row => row.resolved));
});

test('same-entity dependency guards persist across 100-command batches and controller restart', async t => {
  const f = await fixture(t); let c = f.controller; await c.sync(); await c.saveRecord({ title: 'Original' }); await c.sync();
  const id = c.snapshot().records[0].id;
  for (let i = 0; i < 101; i++) await c.saveRecord({ id, title: `Offline ${i}` });
  f.store.manual(f.actor, { epoch: f.store.epoch, command_id: 'other-branch', entity_id: id, base_version: 1, action: 'update', payload: { title: 'Remote winner' } });
  c = await f.reopen(); await c.sync();
  assert.equal(f.store.record(id).version, 2); assert.equal(f.store.record(id).title, 'Remote winner');
  assert.equal(c.snapshot().queue.at(-1).last_error, 'DEPENDENCY_BLOCKED');
  assert.equal(c.snapshot().queue.filter(row => row.last_error === 'DEPENDENCY_BLOCKED').length, 100);
  await c.queue.enqueue({ epoch: f.store.epoch, command_id: 'later-pending-after-crash', entity_id: id, base_version: 2, action: 'update', payload: { title: 'Must not bypass persisted conflict' } });
  c = await f.reopen(); await c.sync();
  assert.equal(c.snapshot().queue.at(-1).last_error, 'DEPENDENCY_BLOCKED'); assert.equal(f.store.record(id).title, 'Remote winner');
});

test('explicit proposal version conflict is a known failure and can be followed by cancellation', async t => {
  const f = await fixture(t), c = f.controller; await c.sync(); await c.createProposal({ title: 'Will conflict' });
  const proposal = c.snapshot().proposals.find(row => row.status === 'pending');
  f.store.manual(f.actor, { epoch: f.store.epoch, command_id: 'competing-create', ...proposal.mutations[0] });
  await assert.rejects(c.decide({ proposalId: proposal.id, decision: 'confirm' }), /VERSION_CONFLICT/);
  assert.equal(c.snapshot().operations.find(row => row.kind === 'decision').status, 'failed');
  await c.decide({ proposalId: proposal.id, decision: 'cancel' });
  assert.equal(c.snapshot().proposals.find(row => row.id === proposal.id).status, 'cancelled');
  assert.equal(f.store.list(f.actor).length, 1);
});

test('resolution refuses to silently rebase onto newer server content the user has not seen', async t => {
  const f = await fixture(t), c = f.controller; await c.sync(); await c.saveRecord({ title: 'Original' }); await c.sync();
  const id = c.snapshot().records[0].id; await c.saveRecord({ id, title: 'Local intent' });
  f.store.manual(f.actor, { epoch: f.store.epoch, command_id: 'remote-two', entity_id: id, base_version: 1, action: 'update', payload: { title: 'Visible server version' } });
  await c.sync(); const conflict = c.snapshot().queue.find(row => row.state === 'conflict');
  f.store.manual(f.actor, { epoch: f.store.epoch, command_id: 'remote-three', entity_id: id, base_version: 2, action: 'update', payload: { title: 'Unseen newer server version' } });
  await assert.rejects(c.resolve({ commandId: conflict.command.command_id, title: 'Must review again' }), /VERSION_CONFLICT/);
  assert.equal(f.store.record(id).title, 'Unseen newer server version'); assert.equal(c.snapshot().queue.length, 2);
  assert.equal(c.snapshot().serverRecords[0].version, 3);
});

const day = 86400000;
function schedule(start = Date.parse('2026-12-01T10:00:00+08:00')) {
  return { start_at: start, end_at: start + 3600000, timezone: 'Asia/Shanghai', all_day: false, description: '真实日程测试', location: '图书馆', source_url: 'https://example.org/event', completed: false, reminder_minutes: [60],
    checkpoints: [{ id: 'registration', title: '报名截止', at: start - day, kind: 'registration_deadline', completed: false, reminder_minutes: [60] }],
    recurrence: { frequency: 'daily', interval: 1, until: start + 3 * day }, exceptions: [] };
}

test('full schedule survives SQLite restart, instance reschedule/completion and delete/72-hour undo', async t => {
  const f = await fixture(t); let c = f.controller; await c.sync(); const event = schedule();
  await c.saveEvent({ title: '研究活动', event }); const id = c.snapshot().records[0].id;
  c = await f.reopen(); assert.deepEqual(c.snapshot().records[0].event, event);
  await c.sync(); await c.timeline({ from: event.start_at - day, to: event.start_at + 5 * day });
  await c.changeEvent({ id, occurrenceAt: event.start_at + day, startAt: event.start_at + day + 7200000, endAt: null });
  await c.changeEvent({ id, occurrenceAt: event.start_at + 2 * day, completed: true });
  await assert.rejects(c.changeEvent({ id, checkpointId: 'registration', completed: true }), /CHECKPOINT_SERIES_CONFIRM_REQUIRED/);
  await c.changeEvent({ id, checkpointId: 'registration', checkpointSeries: true, completed: true }); await c.sync();
  assert.equal(f.store.record(id).event.exceptions.length, 2);
  assert.equal(c.snapshot().timeline.find(row => row.kind === 'event' && row.occurrence_at === event.start_at + day).at, event.start_at + day + 7200000);
  assert.ok(c.snapshot().timeline.filter(row => row.checkpoint_id).every(row => row.completed));
  await c.deleteRecord({ id }); await c.sync(); assert.equal(c.snapshot().records.length, 0);
  const deletion = c.snapshot().queue.at(-1); assert.ok(deletion.receipt.undo_until - deletion.receipt.completed_at <= 72 * 3600000 || deletion.receipt.undo_until > Date.now());
  await c.undo({ commandId: deletion.command.command_id }); assert.deepEqual(c.snapshot().records[0].event, f.store.record(id).event);
});

test('event conflict reconstruction retains complete reviewed event payload and dependent history', async t => {
  const f = await fixture(t), c = f.controller; await c.sync(); const event = schedule();
  await c.saveEvent({ title: '原活动', event }); await c.sync(); const id = c.snapshot().records[0].id;
  await c.saveEvent({ id, title: '本机改期', event: { ...event, location: '本机地点' } });
  await c.changeEvent({ id, completed: true });
  f.store.manual(f.actor, { epoch: f.store.epoch, command_id: 'remote-event', entity_id: id, base_version: 1, action: 'update', payload: { title: '远程活动', event: { ...event, location: '远程地点' } } });
  await c.sync(); const blocked = c.snapshot().queue.at(-1);
  await c.resolve({ commandId: blocked.command.command_id, title: '核对结果', event: { ...event, location: '核对后的地点' } }); await c.sync();
  assert.equal(f.store.record(id).event.location, '核对后的地点'); assert.equal(c.snapshot().pendingCount, 0);
});

test('expansion limit preserves saved records and operable snapshot until a smaller range is selected', async t => {
  const f = await fixture(t), c = f.controller; await c.sync(); const start = c.scheduleRange.from + 3600000, event = schedule(start);
  event.recurrence.until = start + 31 * day;
  event.checkpoints = Array.from({ length: 100 }, (_, i) => ({ id: `point-${i}`, title: `节点${i}`, at: start + i * 1000, kind: 'milestone', completed: false, reminder_minutes: [] }));
  const result = await c.saveEvent({ title: '密集但合法日程', event });
  assert.equal(result.timelineError, 'EVENT_EXPANSION_LIMIT'); assert.equal(result.pendingCount, 1); assert.equal(c.snapshot().records.length, 1);
  await c.timeline({ from: start, to: start + day }); assert.equal(c.snapshot().timelineError, null); assert.equal(c.snapshot().timeline.length, 101);
});

test('successful undo receipt restores schedule offline even when subsequent pull fails', async t => {
  const f = await fixture(t), c = f.controller; await c.sync(); const event = schedule();
  await c.saveEvent({ title: '应恢复的活动', event }); await c.sync(); const id = c.snapshot().records[0].id;
  await c.changeEvent({ id, completed: true }); await c.sync(); const completion = c.snapshot().queue.at(-1);
  c.fetcher = async (...args) => { if (String(args[0]).includes('/sync/pull')) throw Error('offline after receipt'); return fetch(...args); };
  await assert.rejects(c.undo({ commandId: completion.command.command_id }));
  assert.equal(c.snapshot().records[0].event.completed, false); assert.equal(c.snapshot().records[0].version, 3);
  assert.equal(c.snapshot().operations.at(-1).status, 'completed');
  assert.ok(planReminders(c.snapshot().records, { from: event.start_at - 3600000, to: event.start_at, epoch: f.store.epoch }).length > 0);
});

test('historically undone receipt keeps stale cache readable but pauses reminders until refresh', async t => {
  const f = await fixture(t), c = f.controller; await c.sync(); const event = schedule(); event.recurrence = null; event.checkpoints = [];
  await c.saveEvent({ title: '已撤销的历史创建', event }); const command = c.snapshot().queue[0].command;
  f.store.manual(f.actor, command); let pushed = false;
  c.fetcher = async (...args) => {
    const url = String(args[0]);
    if (url.endsWith('/sync/push')) { f.store.undo(f.actor, command.command_id, { epoch: f.store.epoch, command_id: 'remote-undo' }); pushed = true; }
    if (pushed && url.includes('/sync/pull')) throw Error('pull interrupted');
    return fetch(...args);
  };
  await assert.rejects(c.sync()); assert.equal(c.snapshot().records[0].awaitingRefresh, true);
  let count = 0; c.meta.settings.notificationsEnabled = true;
  const reminders = new LocalReminders({ database: c.local, snapshot: () => c.snapshot(), clock: () => event.start_at - 3600000, deliver: async () => { count++; return true; } });
  await reminders.tick(); assert.equal(count, 0);
  c.fetcher = fetch; await c.sync(); assert.equal(c.snapshot().records.length, 0);
});

const notePayload = { title: '完整富文本只读记录', type: 'note', content_version: 1, content: { blocks: [{ id: 'paragraph-1', type: 'paragraph', runs: [{ text: '彩色内容不会丢失', marks: { bold: true, color: '#2277bb', font_size: 18, href: 'https://example.org/reference' } }] }] } };

test('typed note and relation are cached in full, reopen offline, reject legacy editing but permit fully supported typed confirmation', async t => {
  const f = await fixture(t), c = f.controller;
  const create = (id, payload) => f.store.manual(f.actor, { epoch: f.store.epoch, command_id: `cmd-${id}`, entity_id: id, base_version: 0, action: 'create', payload });
  create('note', notePayload); create('target', { title: '被引用记录' });
  const relation = { title: '资料关联', type: 'relation', content_version: 1, content: { source_id: 'note', target: { kind: 'record', id: 'target' }, relation: 'reference' } }; create('relation', relation);
  await c.sync(); assert.equal(c.snapshot().capabilities.protocol_version, 4);
  assert.deepEqual(c.cache.get('note').content, notePayload.content); assert.deepEqual(c.cache.get('relation').content, relation.content);
  const note = c.snapshot().records.find(row => row.id === 'note'); assert.equal(note.editorAvailable, false); assert.equal(note.recordType, 'note');
  await assert.rejects(c.saveRecord({ id: 'note', title: 'must not replace' }), /ENTITY_EDITOR_UNAVAILABLE/);
  await assert.rejects(c.saveEvent({ id: 'note', title: 'must not convert', event: schedule() }), /ENTITY_EDITOR_UNAVAILABLE/);
  await assert.rejects(c.deleteRecord({ id: 'relation' }), /ENTITY_EDITOR_UNAVAILABLE/);
  f.store.propose(f.actor, { epoch: f.store.epoch, request_id: 'readonly-proposal', mutations: [{ entity_id: 'proposed-note', base_version: 0, action: 'create', payload: notePayload }] });
  await c.sync(); const proposal = c.snapshot().proposals.find(row => row.status === 'pending'); assert.equal(proposal.editorAvailable, true);
  await c.decide({proposalId:proposal.id,decision:'confirm'});assert.deepEqual(f.store.record('proposed-note').content,notePayload.content);
  const reopened = await f.reopen(); reopened.fetcher = async () => { throw Error('offline'); };
  assert.deepEqual(reopened.cache.get('note').content, notePayload.content); assert.equal(f.store.record('note').version, 1);
  const stored = JSON.parse(reopened.local.db.prepare("SELECT record_json FROM cache_records WHERE id='relation'").get().record_json); assert.deepEqual(stored.content, relation.content);
});

test('typed queued commands retain full JSON and cannot be rewritten through a legacy conflict editor', async t => {
  const f = await fixture(t), c = f.controller; await c.sync();
  await c.queue.enqueue({ command_id: 'typed-pending', epoch: f.store.epoch, entity_id: 'new-note', base_version: 0, action: 'create', payload: notePayload });
  await c.sync(); const row = c.snapshot().queue[0]; assert.equal(row.state, 'acked');assert.deepEqual(row.receipt.record.content,notePayload.content);
  await assert.rejects(c.resolve({ commandId: 'typed-pending', title: 'strip content' }), /INVALID_RESOLUTION/);
  await c.queue.enqueue({ command_id: 'typed-delete', epoch: f.store.epoch, entity_id: 'new-note', base_version: 1, action: 'delete', payload: {} }); await c.sync();
  await assert.rejects(c.resolve({ commandId: 'typed-delete', title: 'do not recreate a basic record' }), /INVALID_RESOLUTION/);
  const reopened = await f.reopen(); assert.deepEqual(reopened.snapshot().queue[0].command.payload, notePayload);
});

test('unsupported incoming record and receipt versions never advance cursor or acknowledge commands', async t => {
  const f = await fixture(t), c = f.controller; await c.sync(); await c.saveRecord({ title: 'Keep pending' });
  const command = c.snapshot().queue[0].command, cursor = c.cache.cursor;
  const unsupported = { id: command.entity_id, version: 1, deleted: false, updated_at: 1, ...notePayload, content_version: 99 };
  c.fetcher = async (...args) => String(args[0]).includes('/sync/pull') ? new Response(JSON.stringify({ epoch: f.store.epoch, cursor: 1, has_more: false, changes: [{ cursor: 1, command_id: 'future', record: unsupported }] }), { status: 200 }) : fetch(...args);
  await assert.rejects(c.sync(), /CONTENT_VERSION_UNSUPPORTED/); assert.equal(c.cache.cursor, cursor); assert.equal(c.queue.list()[0].state, 'pending');
  c.fetcher = async (...args) => String(args[0]).endsWith('/sync/push') ? new Response(JSON.stringify({ results: [{ command_id: command.command_id, status: 'completed', record: unsupported }] }), { status: 200 }) : fetch(...args);
  await assert.rejects(c.sync(), /CONTENT_VERSION_UNSUPPORTED/); assert.equal(c.queue.list()[0].state, 'pending'); assert.equal(c.cache.cursor, cursor);
});

test('schema-one pending command replay keeps its original server fingerprint after an acknowledgement was lost', async t => {
  let original;
  const f = await fixture(t, async ({ root, store, actor, baseUrl }) => {
    const database = await LegacyDatabase.open({ directory: root });
    try {
      const metaStorage = database.adapter('meta'), meta = await metaStorage.load(); meta.settings.baseUrl = baseUrl; await metaStorage.save(meta);
      const queue = await OfflineQueue.open({ storage: database.adapter('queue') }), cache = await ServerCache.open({ storage: database.adapter('cache') });
      original = { command_id: 'lost-before-upgrade', epoch: store.epoch, entity_id: 'already-written', base_version: 0, action: 'create', payload: { title: '升级前成功但回执丢失' } };
      await queue.enqueue(original); store.manual(actor, original); await cache.applyPage(store.pull(actor));
    } finally { database.close(); }
  });
  await f.controller.sync(); const row = f.controller.queue.list()[0];
  assert.equal(row.state, 'acked'); assert.deepEqual(row.command, original); assert.equal(f.store.record('already-written').version, 1); assert.equal(f.store.pull(f.actor).changes.length, 1);
  assert.equal(f.controller.local.db.prepare('SELECT command_hash FROM outbox').get().command_hash, commandChecksum(original));
});

test('unsupported server capabilities stop before pull or push and preserve offline work', async t => {
  const f = await fixture(t), c = f.controller; await c.sync(); await c.saveRecord({ title: 'Remain local' });
  const before = c.queue.list(), cursor = c.cache.cursor;
  for (const response of [new Response(JSON.stringify({ error: 'NOT_FOUND' }), { status: 404 }), new Response(JSON.stringify({ protocol_version: 4, min_protocol_version: 4, record_types: {} }), { status: 200 })]) {
    let requests = 0; c.fetcher = async (url, options) => { requests++; assert.equal(options.headers['X-Jingjing-Protocol'], '4'); assert.ok(String(url).endsWith('/v1/capabilities')); return response; };
    await assert.rejects(c.sync(), /SERVER_PROTOCOL_UNSUPPORTED/); assert.equal(requests, 1); assert.deepEqual(c.queue.list(), before); assert.equal(c.cache.cursor, cursor);
  }
});

test('offline create-update-delete chains retain their known type across restart before first push', async t => {
  const f = await fixture(t), c = f.controller; await c.sync();
  for (const event of [undefined, schedule()]) {
    await c.saveRecord({ title: event ? '离线活动' : '离线基础记录', ...(event ? { event } : {}) });
    const id = c.snapshot().queue.at(-1).command.entity_id;
    await c.saveRecord({ id, title: '仍未联网时修改' }); await c.deleteRecord({ id });
  }
  const next = await f.reopen(); assert.equal(next.snapshot().queue.length, 6); await next.sync();
  assert.ok(next.queue.list().every(row => row.state === 'acked')); assert.equal(next.snapshot().records.length, 0);
  assert.equal(f.store.list(f.actor).length, 0); assert.ok(f.store.pull(f.actor).changes.filter(row => row.record.version === 3).every(row => row.record.deleted));
  assert.equal(planReminders(next.snapshot().records, { from: Date.parse('2026-12-01T00:00:00+08:00'), to: Date.parse('2026-12-02T00:00:00+08:00') }).length, 0);
});

test('proposal refresh publishes all pages atomically and retains the previous list on a later network failure', async t => {
  const f = await fixture(t), c = f.controller;
  const create = index => f.store.propose(f.actor, { epoch: f.store.epoch, request_id: `paged-request-${index}`, mutations: [{ entity_id: `paged-entity-${index}`, base_version: 0, action: 'create', payload: { title: `Proposal ${index}` } }] });
  create(0); await c.sync(); for (let i = 1; i <= 105; i++) create(i);
  let pages = 0;
  c.fetcher = async (...args) => {
    const url = new URL(args[0]); if (url.pathname === '/v1/proposals') { pages++; assert.equal(url.searchParams.get('epoch'), f.store.epoch); if (Number(url.searchParams.get('cursor')) > 0) assert.equal(c.meta.proposals.length, 1); }
    return fetch(...args);
  };
  await c.sync(); assert.equal(pages, 2); assert.equal(c.snapshot().proposals.length, 106);
  const before = structuredClone(c.meta.proposals), lastSync = c.meta.lastSync; create(106);
  c.fetcher = async (...args) => { const url = new URL(args[0]); if (url.pathname === '/v1/proposals' && Number(url.searchParams.get('cursor')) > 0) throw Error('page two offline'); return fetch(...args); };
  await assert.rejects(c.sync()); assert.deepEqual(c.meta.proposals, before); assert.equal(c.meta.lastSync, lastSync);
});

test('duplicate IDs, epoch changes and unsupported result records on later proposal pages cannot replace the saved list', async t => {
  const f = await fixture(t), c = f.controller;
  for (let i = 0; i < 101; i++) f.store.propose(f.actor, { epoch: f.store.epoch, request_id: `invalid-page-request-${i}`, mutations: [{ entity_id: `invalid-page-${i}`, base_version: 0, action: 'create', payload: { title: String(i) } }] });
  await c.sync(); const before = structuredClone(c.meta.proposals);
  for (const mode of ['duplicate', 'epoch', 'content']) {
    let firstId;
    c.fetcher = async (...args) => {
      const response = await fetch(...args), url = new URL(args[0]); if (url.pathname !== '/v1/proposals') return response;
      const page = await response.json(); if (url.searchParams.get('cursor') === '0') firstId = page.proposals[0].id;
      else if (mode === 'duplicate') page.proposals[0].id = firstId;
      else if (mode === 'epoch') page.epoch = 'different-history';
      else page.proposals[0].result = { current: { id: 'future', version: 1, deleted: false, updated_at: 1, ...notePayload, content_version: 99 } };
      return new Response(JSON.stringify(page), { status: 200 });
    };
    await assert.rejects(c.sync(), new RegExp(mode === 'duplicate' ? 'INVALID_PROPOSAL_PAGE' : mode === 'epoch' ? 'SYNC_RESET_REQUIRED' : 'CONTENT_VERSION_UNSUPPORTED'));
    assert.deepEqual(c.meta.proposals, before);
  }
});

test('large notes and a full completed proposal over one MiB remain complete across byte-budgeted pages', async t => {
  const f = await fixture(t), c = f.controller, text = '鲸'.repeat(150000), payload = structuredClone(notePayload); payload.content.blocks[0].runs[0].text = text;
  for (let i = 0; i < 5; i++) f.store.manual(f.actor, { epoch: f.store.epoch, command_id: `large-note-${i}`, entity_id: `large-note-${i}`, base_version: 0, action: 'create', payload });
  let pages = 0; c.fetcher = async (...args) => { if (new URL(args[0]).pathname === '/v1/sync/pull') pages++; return fetch(...args); };
  await c.sync(); assert.ok(pages >= 3); assert.equal(c.cache.list().length, 5);
  assert.ok(c.cache.list().every(record => record.content.blocks[0].runs[0].text === text));
  const proposal = f.store.propose(f.actor, { epoch: f.store.epoch, request_id: 'large-completed-proposal', mutations: [0, 1].map(index => ({ entity_id: `large-proposed-${index}`, base_version: 0, action: 'create', payload })) });
  f.store.decide(f.actor, proposal.id, { epoch: f.store.epoch, command_id: 'large-proposal-confirmed', decision: 'confirm' });
  await c.sync(); const full = c.meta.proposals.find(row => row.id === proposal.id);
  assert.ok(Buffer.byteLength(JSON.stringify(full)) > 1024 * 1024); assert.equal(full.result.records.length, 2);
  assert.ok(full.mutations.every(row => row.payload.content.blocks[0].runs[0].text === text)); assert.ok(full.result.records.every(row => row.content.blocks[0].runs[0].text === text));
});


test('page snapshots preserve selected domain drafts and complete referenced records without copying the ledger', async t => {
 const f=await fixture(t),c=f.controller;await c.sync();
 const bill=JSON.parse(await readFile(new URL('../../../foundation/contracts/bill-fixtures.json',import.meta.url),'utf8')).valid[0];
 const life=JSON.parse(await readFile(new URL('../../../foundation/contracts/life-fixtures.json',import.meta.url),'utf8')).valid[0].record;
 await c.cache.applyRecords([bill,life],{epoch:c.cache.epoch});
 c.saveNote({id:'focused-note',title:'完整笔记',text:'保留完整正文'});
 const full=c.snapshot(),note=c.snapshot({page:'随手记'}),map=c.snapshot({page:'人生地图'});
 assert.deepEqual(c.snapshot({page:"首页"}).notes,[]);assert.deepEqual(c.snapshot({page:"首页"}).bills,[]);assert.equal(c.snapshot({page:"首页"}).recordCount,full.records.filter(r=>!r.deleted).length);assert.deepEqual(c.snapshot({page:"账单"}).bills,[]);assert(!c.snapshot({page:"账单"}).records.some(r=>r.type==="bill_entry"));
 assert.deepEqual(note.notes,full.notes);assert.deepEqual(map.life,full.life);assert.deepEqual(note.bills,[]);assert.deepEqual(map.notes,[]);
 assert(!note.serverRecords.some(r=>r.id===bill.id));assert.equal(c.readSummaries({scope:c.meta.settings.baseUrl,epoch:c.cache.epoch}).find(r=>r.id===bill.id).title,bill.title);assert.throws(()=>c.readSummaries({scope:c.meta.settings.baseUrl,epoch:"old"}),/AGENT_HISTORY_CHANGED/);assert.deepEqual(c.cache.get(bill.id),bill);assert.deepEqual(c.readRecord({id:bill.id,scope:c.meta.settings.baseUrl,epoch:c.cache.epoch}),bill);assert.throws(()=>c.readRecord({id:bill.id,scope:'https://other.invalid',epoch:c.cache.epoch}),/AGENT_HISTORY_CHANGED/);assert.throws(()=>c.readRecord({id:bill.id,scope:c.meta.settings.baseUrl,epoch:'old-epoch'}),/AGENT_HISTORY_CHANGED/);
 assert.deepEqual(note.queue,full.queue);assert.equal(note.epoch,full.epoch);
 const filtered=c.cache.list({types:['bill_account'],includeDeleted:true});assert.equal(filtered.length,1);filtered[0].content.description='external';assert.notEqual(c.cache.get(bill.id).content.description,'external');
 c.saveNote({id:'focused-note',title:'更新后的笔记',text:'较新完整正文'});assert.equal(c.snapshot({page:'随手记'}).notes[0].title,'更新后的笔记');
 await c.cache.reset();assert.equal(c.snapshot({page:'人生地图'}).life.length,0);assert(c.snapshot({page:'随手记'}).notes.some(r=>r.id==='focused-note'));
});
