import test from 'node:test';
import assert from 'node:assert/strict';
import { DatabaseSync } from 'node:sqlite';
import { mkdtempSync, rmSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join, resolve, basename, sep } from 'node:path';
import { once } from 'node:events';
import { Store } from '../store.mjs';
import { createServer } from '../server.mjs';
import { OfflineQueue, AtomicJsonStorage } from '../client/offline-queue.mjs';
import { ServerCache } from '../client/server-cache.mjs';
import { validateEvent, DAY_MS } from '../contracts/event.mjs';
import { backup, restore } from '../backup.mjs';
import { event, point, time } from './event-support.mjs';

const command = (store, id, data, base_version = 0, action = 'create', entity_id = 'activity') => ({
  epoch: store.epoch, command_id: id, entity_id, base_version, action,
  payload: action === 'delete' ? {} : { title: '活动', ...(data === undefined ? {} : { event: data }) }
});
function memory(t) {
  const store = new Store(':memory:'); t.after(() => store.close());
  const actor = store.authenticate(store.issueDevice('owner').token);
  return { store, actor };
}
function temporary(t) {
  const root = mkdtempSync(join(tmpdir(), 'jingjing-events-'));
  t.after(() => {
    const target = resolve(root), base = resolve(tmpdir());
    assert.ok(target.startsWith(base + sep) && basename(target).startsWith('jingjing-events-'));
    rmSync(target, { recursive: true, force: true });
  });
  return root;
}
function legacyDatabase(path) {
  const store = new Store(path, { clock: () => 0 }), device = store.issueDevice('legacy');
  let result;
  try {
    const actor = store.authenticate(device.token), input = command(store, 'legacy-create', undefined);
    const receipt = store.manual(actor, input);
    const proposal = store.propose(actor, { epoch: store.epoch, request_id: 'legacy-proposal', mutations: [
      { entity_id: 'pending', base_version: 0, action: 'create', payload: { title: '旧草案' } }
    ] });
    store.db.exec("CREATE TABLE extension_data(value TEXT); INSERT INTO extension_data VALUES('retained')");
    result = { device, epoch: store.epoch, input, receipt, proposal };
  } finally { store.close(); }
  // Exact v1 records shape, with real legacy receipts, epoch and pending proposal.
  const database = new DatabaseSync(path);
  try { database.exec('ALTER TABLE records DROP COLUMN payload_json; ALTER TABLE records DROP COLUMN event_json; PRAGMA user_version=1'); }
  finally { database.close(); }
  return result;
}

test('v1 to current migration preserves epoch, records, receipts, pending proposals and extension tables', t => {
  const root = temporary(t), path = join(root, 'legacy.sqlite'), old = legacyDatabase(path);
  const store = new Store(path, { clock: () => 0 });
  try {
    const actor = store.authenticate(old.device.token);
    assert.equal(store.db.prepare('PRAGMA user_version').get().user_version, 10);
    assert.equal(store.epoch, old.epoch);
    assert.deepEqual(store.manual(actor, old.input), old.receipt);
    assert.equal(store.record('activity').event, undefined);
    assert.equal(store.proposals(actor)[0].id, old.proposal.id);
    assert.equal(store.proposals(actor)[0].status, 'pending');
    assert.equal(store.pull(actor).cursor, 1);
    assert.equal(store.db.prepare('SELECT value FROM extension_data').get().value, 'retained');
    const updated = store.manual(actor, command(store, 'upgrade-to-event', event(), 1, 'update'));
    assert.deepEqual(updated.record.event, validateEvent(event()));
  } finally { store.close(); }
});

test('migration failure rolls back schema, user_version and data and can be retried after reopening', t => {
  const root = temporary(t), path = join(root, 'legacy.sqlite'), old = legacyDatabase(path);
  assert.throws(() => new Store(path, { clock: () => 0, beforeMigrationCommit: ({ from, to }) => {
    assert.equal(from, 1); assert.equal(to, 10); throw Error('migration interrupted');
  } }), /migration interrupted/);
  const database = new DatabaseSync(path);
  try {
    assert.equal(database.prepare('PRAGMA user_version').get().user_version, 1);
    assert.equal(database.prepare('PRAGMA table_info(records)').all().some(row => row.name === 'event_json'), false);
    assert.equal(database.prepare("SELECT value FROM metadata WHERE key='epoch'").get().value, old.epoch);
    assert.equal(database.prepare('SELECT COUNT(*) AS n FROM commands').get().n, 1);
  } finally { database.close(); }
  const retried = new Store(path, { clock: () => 0 });
  try { assert.deepEqual(retried.record('activity'), old.receipt.record); }
  finally { retried.close(); }
});

test('event CRUD, checkpoint completion and rescheduling retain all fields through delete and undo', t => {
  const { store, actor } = memory(t);
  const original = event({ checkpoints: [point()] });
  store.manual(actor, command(store, 'create', original));
  const edited = event({ description: '修改说明', location: '新地点', start_at: original.start_at + DAY_MS,
    end_at: original.end_at + DAY_MS, checkpoints: [point({ completed: true, at: point().at + DAY_MS })] });
  store.manual(actor, command(store, 'edit', edited, 1, 'update'));
  assert.deepEqual(store.record('activity').event, edited);
  store.undo(actor, 'edit', { epoch: store.epoch, command_id: 'undo-edit' });
  assert.deepEqual(store.record('activity').event, original);
  store.manual(actor, command(store, 'delete', undefined, 3, 'delete'));
  assert.equal(store.record('activity').deleted, true);
  assert.deepEqual(store.record('activity').event, original);
  store.undo(actor, 'delete', { epoch: store.epoch, command_id: 'undo-delete' });
  assert.equal(store.record('activity').version, 5);
  assert.deepEqual(store.record('activity').event, original);
  assert(store.pull(actor).changes.every(change => change.record.event && !('event_json' in change.record)));
});

test('title-only clients cannot erase existing events, while legacy title records remain fully compatible', t => {
  const { store, actor } = memory(t);
  store.manual(actor, command(store, 'create', event()));
  assert.throws(() => store.manual(actor, command(store, 'old-client', undefined, 1, 'update')), { code: 'EVENT_PAYLOAD_REQUIRED' });
  assert.equal(store.record('activity').version, 1);
  assert.deepEqual(store.record('activity').event, event());
  store.manual(actor, command(store, 'old-create', undefined, 0, 'create', 'legacy'));
  store.manual(actor, command(store, 'old-edit', undefined, 1, 'update', 'legacy'));
  assert.equal(store.record('legacy').version, 2); assert.equal(store.record('legacy').event, undefined);
});

test('undoing a legacy record conversion restores no event; undoing event creation retains its tombstone details', t => {
  const { store, actor } = memory(t);
  store.manual(actor, command(store, 'legacy', undefined));
  store.manual(actor, command(store, 'convert', event(), 1, 'update'));
  store.undo(actor, 'convert', { epoch: store.epoch, command_id: 'undo-convert' });
  assert.equal(store.record('activity').event, undefined);
  store.manual(actor, command(store, 'new', event({ checkpoints: [point()] }), 0, 'create', 'new-event'));
  store.undo(actor, 'new', { epoch: store.epoch, command_id: 'undo-new' });
  assert.equal(store.record('new-event').deleted, true);
  assert.deepEqual(store.record('new-event').event, event({ checkpoints: [point()] }));
});

test('AI event batches require owner confirmation and batch undo conflicts roll back every event', t => {
  const { store, actor } = memory(t), agent = store.authenticate(store.issueDevice('agent', 'agent').token);
  const proposal = store.propose(agent, { epoch: store.epoch, request_id: 'events', mutations: ['a', 'b'].map(entity_id => ({
    entity_id, base_version: 0, action: 'create', payload: { title: entity_id, event: event({ checkpoints: [point()] }) }
  })) });
  assert.equal(store.list(actor).length, 0);
  assert.throws(() => store.decide(agent, proposal.id, { epoch: store.epoch, command_id: 'agent-confirm', decision: 'confirm' }), { code: 'FORBIDDEN' });
  store.decide(actor, proposal.id, { epoch: store.epoch, command_id: 'confirm', decision: 'confirm' });
  store.manual(actor, command(store, 'later-b', event({ completed: true }), 1, 'update', 'b'));
  assert.equal(store.undo(actor, 'confirm', { epoch: store.epoch, command_id: 'undo-batch' }).status, 'conflict');
  assert.equal(store.record('a').version, 1); assert.equal(store.record('a').deleted, false);
  assert.equal(store.record('b').event.completed, true);
});

test('event conflicts preserve the complete remote event and immutable command payload', t => {
  const { store, actor } = memory(t);
  store.manual(actor, command(store, 'create', event()));
  store.manual(actor, command(store, 'winner', event({ location: '服务端地点' }), 1, 'update'));
  const losing = command(store, 'loser', event({ location: '离线地点', checkpoints: [point()] }), 1, 'update');
  const conflict = store.manual(actor, losing);
  assert.equal(conflict.status, 'conflict'); assert.equal(conflict.details.current.event.location, '服务端地点');
  assert.deepEqual(store.conflicts(actor)[0].mutation.payload.event, losing.payload.event);
  assert.throws(() => store.manual(actor, { ...losing, base_version: 2 }), { code: 'IDEMPOTENCY_CONFLICT' });
});

test('event payload and reminder state survive queue, pull cache and process-style reopening', async t => {
  const root = temporary(t), store = new Store(':memory:');
  try {
    const actor = store.authenticate(store.issueDevice('client').token), payload = event({ checkpoints: [point()] });
    const queuePath = join(root, 'outbox.json'), cachePath = join(root, 'cache.json');
    let queue = await OfflineQueue.open({ storage: new AtomicJsonStorage(queuePath) });
    await queue.enqueue(command(store, 'queued', payload));
    queue = await OfflineQueue.open({ storage: new AtomicJsonStorage(queuePath) });
    assert.deepEqual(queue.list()[0].command.payload.event, payload);
    await queue.flush(async ({ commands }) => store.push(actor, commands));
    let cache = await ServerCache.open({ storage: new AtomicJsonStorage(cachePath) });
    await cache.pull(async ({ cursor, limit, epoch }) => store.pull(actor, cursor, limit, epoch));
    cache = await ServerCache.open({ storage: new AtomicJsonStorage(cachePath) });
    assert.deepEqual(cache.get('activity').event, payload);
    assert.deepEqual(queue.list()[0].receipt.record.event, payload);
    const page = { epoch: store.epoch, cursor: 2, has_more: false, changes: [{ cursor: 2, command_id: 'bad', record: { ...cache.get('activity'), event: event({ location: 'contradictory' }) } }] };
    await assert.rejects(cache.applyPage(page), { code: 'SERVER_VERSION_CONFLICT' });
    assert.equal(cache.cursor, 1);
  } finally { store.close(); }
});

test('repeated event exceptions persist through backup restore and regenerate reminder plans', t => {
  const root = temporary(t), store = new Store(join(root, 'live.sqlite'));
  try {
    const actor = store.authenticate(store.issueDevice('owner').token), start = event().start_at;
    const payload = event({ recurrence: { frequency: 'daily', interval: 1, until: start + 2 * DAY_MS }, exceptions: [
      { occurrence_at: start + DAY_MS, cancelled: true, completed: false, start_at: null, end_at: null }
    ] });
    store.manual(actor, command(store, 'repeat', payload));
    const range = { from: start - DAY_MS, to: start + 4 * DAY_MS };
    const before = store.reminderPlan(actor, range);
    assert.equal(before.length, 4);
    const snapshot = join(root, 'backup.sqlite'), target = join(root, 'restored.sqlite');
    backup(store, actor, snapshot); restore(snapshot, target);
    const restored = new Store(target);
    try {
      const owner = restored.authenticate(restored.issueDevice('restored').token);
      assert.deepEqual(restored.record('activity').event, payload);
      const after = restored.reminderPlan(owner, range);
      assert.deepEqual(after.map(row => row.fire_at), before.map(row => row.fire_at));
      assert(after.every(row => !before.some(previous => row.id === previous.id)));
    } finally { restored.close(); }
  } finally { store.close(); }
});

test('real HTTP exposes current timelines and replaces reminder plans after completion, reschedule and delete', async t => {
  const { store, actor } = memory(t), device = store.issueDevice('http'), server = createServer(store, { logger() {} });
  server.listen(0, '127.0.0.1'); await once(server, 'listening');
  const origin = `http://127.0.0.1:${server.address().port}`;
  try {
    const health = await (await fetch(origin + '/health')).json();
    assert.deepEqual(health, { status: 'ok', service: 'jingjing', schema: 10, version: '0.7.0-alpha.1', protocol_version: 4, min_protocol_version: 4 });
    const get = path => fetch(origin + path, { headers: { 'X-Jingjing-Protocol': '4', Authorization: `Bearer ${device.token}` } });
    store.manual(actor, command(store, 'create', event({ checkpoints: [point()] })));
    const query = new URLSearchParams({ from: time('2026-12-01T00:00:00'), to: time('2026-12-20T00:00:00') });
    const timeline = await (await get('/v1/events?' + query)).json(); assert.equal(timeline.occurrences.length, 2);
    assert.equal((await get('/v1/events')).status, 400);
    const initial = await (await get('/v1/reminders/plan?' + query)).json(); assert.equal(initial.reminders.length, 4);
    store.manual(actor, command(store, 'finish', event({ completed: true, checkpoints: [point()] }), 1, 'update'));
    assert.deepEqual((await (await get('/v1/reminders/plan?' + query)).json()).reminders, []);
    store.undo(actor, 'finish', { epoch: store.epoch, command_id: 'undo-finish' });
    assert.equal((await (await get('/v1/reminders/plan?' + query)).json()).reminders.length, 4);
    store.manual(actor, command(store, 'move', event({ start_at: event().start_at + DAY_MS, end_at: event().end_at + DAY_MS, reminder_minutes: [30] }), 3, 'update'));
    const moved = (await (await get('/v1/reminders/plan?' + query)).json()).reminders;
    assert.equal(moved.length, 1); assert.equal(moved[0].minutes, 30);
    assert.equal(initial.reminders.some(old => old.id === moved[0].id), false);
    store.manual(actor, command(store, 'delete', undefined, 4, 'delete'));
    assert.deepEqual((await (await get('/v1/reminders/plan?' + query)).json()).reminders, []);
  } finally { await new Promise(resolve => server.close(resolve)); }
});
