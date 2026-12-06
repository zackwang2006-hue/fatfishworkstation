import test from 'node:test';
import assert from 'node:assert/strict';
import { DatabaseSync } from 'node:sqlite';
import { mkdtempSync, rmSync, readFileSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join, resolve, sep, basename } from 'node:path';
import { createHash } from 'node:crypto';
import { once } from 'node:events';
import { Readable } from 'node:stream';
import { Store } from '../store.mjs';
import { Attachments } from '../attachments.mjs';
import { createServer } from '../server.mjs';
import { backupBundle, restoreBundle } from '../bundle.mjs';
import { OfflineQueue, AtomicJsonStorage } from '../client/offline-queue.mjs';
import { ServerCache } from '../client/server-cache.mjs';
import { event } from './event-support.mjs';

const note = (title = '笔记', blocks = []) => ({ title, type: 'note', content_version: 1, content: { blocks } });
const relation = (source, target, kind = 'record') => ({ title: '关联', type: 'relation', content_version: 1,
  content: { source_id: source, target: { kind, id: target }, relation: 'reference' } });
const command = (store, id, payload, entity_id = id, base_version = 0, action = 'create') => ({
  epoch: store.epoch, command_id: id, entity_id, base_version, action, payload: payload ?? {}
});
const clone = value => structuredClone(value);
function memoryStorage(value = null) { return { value: clone(value), async load() { return clone(this.value); }, async save(next) { this.value = clone(next); } }; }
function fixture(t) {
  const root = mkdtempSync(join(tmpdir(), 'jingjing-records-'));
  const f = { root, path: join(root, 'store.sqlite'), servers: [] };
  f.store = new Store(f.path); f.device = f.store.issueDevice('owner'); f.actor = f.store.authenticate(f.device.token);
  t.after(async () => {
    for (const server of f.servers) await new Promise(resolve => server.close(resolve));
    f.store?.close();
    assert.ok(resolve(root).startsWith(resolve(tmpdir()) + sep) && basename(root).startsWith('jingjing-records-'));
    rmSync(root, { recursive: true, force: true });
  });
  return f;
}
async function httpFixture(t) {
  const f = fixture(t); f.files = new Attachments(f.store, { directory: join(f.root, 'attachments') });
  const server = createServer(f.store, { attachments: f.files, logger: () => {} }); f.servers.push(server);
  server.listen(0, '127.0.0.1'); await once(server, 'listening');
  f.origin = `http://127.0.0.1:${server.address().port}`;
  f.request = async (path, { method = 'GET', body, protocol = '4', token = f.device.token } = {}) => {
    const response = await fetch(f.origin + path, { method,
      headers: { ...(token ? { Authorization: `Bearer ${token}` } : {}), ...(protocol === null ? {} : { 'X-Jingjing-Protocol': protocol }),
        ...(body === undefined ? {} : { 'Content-Type': 'application/json' }) },
      body: body === undefined ? undefined : JSON.stringify(body) });
    return { status: response.status, value: await response.json() };
  };
  return f;
}
function snapshotHistory(store) {
  return Object.fromEntries(['commands', 'changes', 'proposals', 'conflicts', 'devices', 'metadata'].map(table => [table, store.db.prepare(`SELECT * FROM ${table}`).all()]));
}

test('schema2 migration preserves exact history, epoch and legacy fingerprints including normalized events and delete payloads', t => {
  const f = fixture(t), original = event({ reminder_minutes: [60, 1440] });
  const create = command(f.store, 'old-create', { title: '旧活动', event: original });
  const first = f.store.manual(f.actor, create);
  const remove = command(f.store, 'old-delete', { title: 'legacy ignored title', event: original }, 'old-create', 1, 'delete');
  const removed = f.store.manual(f.actor, remove);
  f.store.propose(f.actor, { epoch: f.store.epoch, request_id: 'old-proposal', mutations: [{ entity_id: 'pending', base_version: 0, action: 'create', payload: { title: '旧草案' } }] });
  const history = snapshotHistory(f.store), epoch = f.store.epoch;
  f.store.close(); f.store = null;
  const database = new DatabaseSync(f.path);
  database.exec('ALTER TABLE records DROP COLUMN payload_json; PRAGMA user_version=2'); database.close();
  f.store = new Store(f.path); f.actor = f.store.authenticate(f.device.token);
  assert.equal(f.store.db.prepare('PRAGMA user_version').get().user_version, 10);
  assert.equal(f.store.epoch, epoch); assert.deepEqual(snapshotHistory(f.store), history);
  assert.deepEqual(f.store.manual(f.actor, create), first); assert.deepEqual(f.store.manual(f.actor, remove), removed);
  assert.deepEqual(JSON.parse(f.store.db.prepare('SELECT payload_json FROM records').get().payload_json), { title: first.record.title, event: first.record.event });
  f.store.undo(f.actor, 'old-delete', { epoch, command_id: 'undo-after-upgrade' });
  assert.deepEqual(f.store.record('old-create').event, first.record.event);
});

test('schema2 migration failure rolls back payload column and every history table before retry', t => {
  const f = fixture(t); f.store.manual(f.actor, command(f.store, 'old', { title: '原样保留' }));
  const history = snapshotHistory(f.store); f.store.close(); f.store = null;
  const database = new DatabaseSync(f.path); database.exec('ALTER TABLE records DROP COLUMN payload_json; PRAGMA user_version=2'); database.close();
  assert.throws(() => new Store(f.path, { beforeMigrationCommit: ({ from, to }) => { assert.equal(from, 2); assert.equal(to, 10); throw Error('simulated power loss'); } }), /simulated power loss/);
  const failed = new DatabaseSync(f.path);
  try {
    assert.equal(failed.prepare('PRAGMA user_version').get().user_version, 2);
    assert.equal(failed.prepare('PRAGMA table_info(records)').all().some(row => row.name === 'payload_json'), false);
    for (const [table, rows] of Object.entries(history)) assert.deepEqual(failed.prepare(`SELECT * FROM ${table}`).all(), rows);
  } finally { failed.close(); }
  f.store = new Store(f.path); assert.equal(f.store.record('old').title, '原样保留');
});

test('note full payload survives CRUD, tombstone, restart, undo and conflict receipt', t => {
  const f = fixture(t); const created = f.store.manual(f.actor, command(f.store, 'create', note(), 'note'));
  const edit = command(f.store, 'edit', note('修改标题'), 'note', 1, 'update'); f.store.manual(f.actor, edit);
  const conflict = f.store.manual(f.actor, command(f.store, 'conflict', note('另一端'), 'note', 1, 'update'));
  assert.deepEqual(conflict.details.current.content, { blocks: [] }); assert.equal(conflict.details.current.type, 'note');
  assert.equal(f.store.conflicts(f.actor)[0].mutation.payload.type, 'note');
  f.store.undo(f.actor, 'edit', { epoch: f.store.epoch, command_id: 'undo-edit' });
  f.store.manual(f.actor, command(f.store, 'delete', {}, 'note', 3, 'delete'));
  assert.equal(f.store.record('note').deleted, true); assert.deepEqual(f.store.record('note').content, created.record.content);
  f.store.close(); f.store = new Store(f.path); f.actor = f.store.authenticate(f.device.token);
  const restored = f.store.undo(f.actor, 'delete', { epoch: f.store.epoch, command_id: 'undo-delete' });
  assert.equal(restored.records[0].type, 'note'); assert.equal(restored.records[0].version, 5);
  assert.equal(f.store.list(f.actor)[0].title, created.record.title);
  assert.ok(f.store.pull(f.actor).changes.every(change => change.record.content && !('payload_json' in change.record)));
});

test('typed records cannot be erased by title-only clients or converted to another type', t => {
  const f = fixture(t); f.store.manual(f.actor, command(f.store, 'note', note()));
  for (const payload of [{ title: 'erase' }, { title: 'event', event: event() }, relation('a', 'b')])
    assert.throws(() => f.store.manual(f.actor, command(f.store, 'attempt', payload, 'note', 1, 'update')), { code: 'RECORD_TYPE_CHANGE_FORBIDDEN' });
  f.store.manual(f.actor, command(f.store, 'legacy', { title: '旧条目' }));
  assert.throws(() => f.store.manual(f.actor, command(f.store, 'convert', note(), 'legacy', 1, 'update')), { code: 'RECORD_TYPE_CHANGE_FORBIDDEN' });
  assert.equal(f.store.record('note').version, 1); assert.equal(f.store.record('legacy').type, undefined);
});

test('unknown typed content is rejected before command, record or change rows are persisted', t => {
  const f = fixture(t);
  for (const [payload, code] of [[{ ...note(), content_version: 2 }, 'CONTENT_VERSION_UNSUPPORTED'], [{ ...note(), type: 'future' }, 'RECORD_TYPE_UNSUPPORTED']])
    assert.throws(() => f.store.manual(f.actor, command(f.store, 'unsupported', payload)), { code });
  assert.equal(f.store.list(f.actor).length, 0); assert.equal(f.store.db.prepare('SELECT COUNT(*) AS n FROM commands').get().n, 0);
});

test('final-state relation validation permits forward batch dependencies and cycles, while agent writes still need confirmation', t => {
  const f = fixture(t), agent = f.store.authenticate(f.store.issueDevice('agent', 'agent').token);
  const items = [command(f.store, 'edge', relation('a', 'b')), command(f.store, 'a', note('A')), command(f.store, 'b', note('B')), command(f.store, 'reverse', relation('b', 'a'))];
  const proposal = f.store.propose(agent, { epoch: f.store.epoch, request_id: 'batch', mutations: items });
  assert.equal(f.store.list(f.actor).length, 0);
  assert.throws(() => f.store.decide(agent, proposal.id, { epoch: f.store.epoch, command_id: 'agent-confirm', decision: 'confirm' }), { code: 'FORBIDDEN' });
  const receipt = f.store.decide(f.actor, proposal.id, { epoch: f.store.epoch, command_id: 'confirmed', decision: 'confirm' });
  assert.equal(receipt.records.length, 4); assert.equal(receipt.records[0].type, 'relation');
  f.store.undo(f.actor, 'confirmed', { epoch: f.store.epoch, command_id: 'undo-batch' });
  assert.equal(f.store.list(f.actor).length, 0); assert.equal(f.store.record('edge').content.target.id, 'b');
});

test('relation rejects unavailable endpoints, relation endpoints, self links and active duplicates atomically', t => {
  const f = fixture(t); for (const id of ['a', 'b']) f.store.manual(f.actor, command(f.store, id, note(id)));
  f.store.manual(f.actor, command(f.store, 'edge', relation('a', 'b')));
  for (const [id, payload, code] of [
    ['missing', relation('a', 'missing'), 'RELATION_ENDPOINT_UNAVAILABLE'],
    ['relation-target', relation('a', 'edge'), 'RELATION_ENDPOINT_UNAVAILABLE'],
    ['relation-source', relation('edge', 'b'), 'RELATION_ENDPOINT_UNAVAILABLE'],
    ['self', relation('a', 'a'), 'RELATION_SELF_REFERENCE'],
    ['duplicate', relation('a', 'b'), 'RELATION_DUPLICATE']
  ]) { assert.throws(() => f.store.manual(f.actor, command(f.store, id, payload)), { code }); assert.equal(f.store.record(id), null); }
  assert.equal(f.store.pull(f.actor).cursor, 3);
});

test('endpoint deletion retains relation and relation undo refuses missing dependencies without changing versions', t => {
  const f = fixture(t); for (const id of ['a', 'b']) f.store.manual(f.actor, command(f.store, id, note(id)));
  f.store.manual(f.actor, command(f.store, 'edge', relation('a', 'b')));
  f.store.manual(f.actor, command(f.store, 'remove-edge', {}, 'edge', 1, 'delete'));
  f.store.manual(f.actor, command(f.store, 'remove-target', {}, 'b', 1, 'delete'));
  assert.throws(() => f.store.undo(f.actor, 'remove-edge', { epoch: f.store.epoch, command_id: 'bad-undo' }), { code: 'RELATION_ENDPOINT_UNAVAILABLE' });
  assert.equal(f.store.record('edge').version, 2); assert.equal(f.store.record('edge').deleted, true);
  f.store.undo(f.actor, 'remove-target', { epoch: f.store.epoch, command_id: 'restore-target' });
  f.store.undo(f.actor, 'remove-edge', { epoch: f.store.epoch, command_id: 'restore-edge' });
  const edge = f.store.record('edge');
  f.store.manual(f.actor, command(f.store, 'remove-source', {}, 'a', 1, 'delete'));
  assert.deepEqual(f.store.record('edge'), edge); assert.ok(f.store.list(f.actor).some(record => record.id === 'edge'));
  f.store.undo(f.actor, 'remove-source', { epoch: f.store.epoch, command_id: 'restore-source' });
  assert.deepEqual(f.store.record('edge'), edge);
});

test('undo cannot recreate an active duplicate relation or overwrite later note edits', t => {
  const f = fixture(t); for (const id of ['a', 'b']) f.store.manual(f.actor, command(f.store, id, note(id)));
  f.store.manual(f.actor, command(f.store, 'edge', relation('a', 'b')));
  f.store.manual(f.actor, command(f.store, 'delete-edge', {}, 'edge', 1, 'delete'));
  f.store.manual(f.actor, command(f.store, 'replacement', relation('a', 'b')));
  assert.throws(() => f.store.undo(f.actor, 'delete-edge', { epoch: f.store.epoch, command_id: 'undo-duplicate' }), { code: 'RELATION_DUPLICATE' });
  assert.equal(f.store.record('edge').version, 2);
  f.store.manual(f.actor, command(f.store, 'later', note('后续修改'), 'a', 1, 'update'));
  assert.equal(f.store.undo(f.actor, 'a', { epoch: f.store.epoch, command_id: 'undo-overwrite' }).status, 'conflict');
  assert.equal(f.store.record('a').title, '后续修改');
});

test('invalid dependency in a confirmed batch rolls back every record, receipt and change', t => {
  const f = fixture(t), proposal = f.store.propose(f.actor, { epoch: f.store.epoch, request_id: 'invalid-batch', mutations: [
    command(f.store, 'a', note()), command(f.store, 'bad', relation('a', 'missing'))
  ] });
  assert.throws(() => f.store.decide(f.actor, proposal.id, { epoch: f.store.epoch, command_id: 'confirm-bad', decision: 'confirm' }), { code: 'RELATION_ENDPOINT_UNAVAILABLE' });
  assert.equal(f.store.record('a'), null); assert.equal(f.store.record('bad'), null); assert.equal(f.store.pull(f.actor).cursor, 0);
  assert.equal(f.store.proposals(f.actor)[0].status, 'pending');
  assert.equal(f.store.db.prepare('SELECT COUNT(*) AS n FROM commands').get().n, 0);
});

test('HTTP capabilities are public while every authenticated v1 data route rejects missing or old protocol without mutation', async t => {
  const f = await httpFixture(t), health = await f.request('/health', { token: null, protocol: null });
  assert.equal(health.value.schema, 10); assert.equal(health.value.protocol_version, 4);
  const capabilities = await f.request('/v1/capabilities', { token: null, protocol: null });
  assert.deepEqual(capabilities.value, { protocol_version: 4, min_protocol_version: 4, record_types: { basic: 1, event: 1, note: 1, relation: 1, life_node: 1, achievement: 1, bill_account: 1, bill_entry: 1 }, chat: { version: 2, stream: true, poll: true, tools: true }, agent: { version: 3 }, memory: { version: 1 }, voice: { version: 1 } });
  const paths = ['/v1/records', '/v1/sync/pull', '/v1/proposals', '/v1/conflicts', '/v1/devices', '/v1/attachments'];
  for (const protocol of [null, '1', '2', '3', '04', '5', '4,4']) for (const path of paths) {
    const rejected = await f.request(path, { protocol });
    assert.equal(rejected.status, 426); assert.deepEqual(rejected.value, { error: 'CLIENT_UPGRADE_REQUIRED', details: { required_protocol: 4 } });
  }
  for (const path of ['/v1/records', '/v1/sync/push', '/v1/proposals', '/v1/proposals/absent/decision', '/v1/commands/absent/undo', '/v1/devices/absent/revoke'])
    assert.equal((await f.request(path, { method: 'POST', protocol: null, body: command(f.store, 'blocked', note()) })).status, 426);
  assert.equal((await f.request('/v1/records', { token: null, protocol: null })).status, 401);
  assert.equal(f.store.pull(f.actor).cursor, 0); assert.equal(f.store.db.prepare('SELECT COUNT(*) AS n FROM commands').get().n, 0);
  assert.equal((await f.request('/v1/records', { method: 'POST', body: command(f.store, 'allowed', note()) })).status, 200);
  assert.equal((await f.request('/v1/sync/pull')).value.changes[0].record.type, 'note');
});

test('typed command and record persist exactly through queue/cache reopen while legacy delete commands stay unchanged', async t => {
  const f = fixture(t), queuePath = join(f.root, 'queue.json'), cachePath = join(f.root, 'cache.json');
  let queue = await OfflineQueue.open({ storage: new AtomicJsonStorage(queuePath) });
  const input = command(f.store, 'note', note()); await queue.enqueue(input);
  queue = await OfflineQueue.open({ storage: new AtomicJsonStorage(queuePath) }); assert.deepEqual(queue.list()[0].command, input);
  await queue.flush(async ({ commands }) => f.store.push(f.actor, commands));
  let cache = await ServerCache.open({ storage: new AtomicJsonStorage(cachePath) }); await cache.pull(async ({ epoch, cursor, limit }) => f.store.pull(f.actor, cursor, limit, epoch));
  cache = await ServerCache.open({ storage: new AtomicJsonStorage(cachePath) }); assert.deepEqual(cache.get('note'), queue.list()[0].receipt.record);
  const oldDelete = command(f.store, 'old-delete', { title: 'legacy delete payload', event: event() }, 'note', 1, 'delete');
  await queue.enqueue(oldDelete); assert.deepEqual(queue.list()[1].command, oldDelete);
});

test('unknown typed cache content rejects entire page and stored cache without advancing cursor or modifying disk', async () => {
  const storage = memoryStorage(), cache = await ServerCache.open({ storage });
  const make = (seq, type = 'note', content_version = 1) => ({ cursor: seq, command_id: `command-${seq}`, record: {
    ...note(), type, content_version, id: `record-${seq}`, version: 1, deleted: false, updated_at: seq
  } });
  await cache.applyPage({ epoch: 'epoch', cursor: 1, has_more: false, changes: [make(1)] }); const before = clone(storage.value);
  for (const bad of [make(3, 'future'), make(3, 'note', 2)]) {
    await assert.rejects(cache.applyPage({ epoch: 'epoch', cursor: 3, has_more: false, changes: [make(2), bad] }));
    assert.deepEqual(storage.value, before); assert.equal(cache.cursor, 1); assert.equal(cache.get('record-2'), null);
  }
  storage.value.records[0].content_version = 2; const corrupt = clone(storage.value);
  await assert.rejects(ServerCache.open({ storage }), { code: 'CONTENT_VERSION_UNSUPPORTED' }); assert.deepEqual(storage.value, corrupt);
});

test('unsupported typed receipt never becomes acknowledged and preserves the original queued command', async () => {
  const storage = memoryStorage(), queue = await OfflineQueue.open({ storage });
  const input = command({ epoch: 'epoch' }, 'note', note()); await queue.enqueue(input);
  const receipt = { command_id: 'note', status: 'completed', record: { ...note(), id: 'note', version: 1, deleted: false, updated_at: 1, content_version: 2 } };
  await assert.rejects(queue.ack(receipt), { code: 'CONTENT_VERSION_UNSUPPORTED' });
  const result = await queue.flush(async () => ({ results: [receipt] }));
  assert.equal(result.acked, 0); assert.equal(result.retry_pending, 1); assert.deepEqual(queue.list()[0].command, input); assert.equal(queue.list()[0].state, 'pending');
  const reopened = await OfflineQueue.open({ storage }); assert.deepEqual(reopened.list()[0].command, input);
});

test('formatted note image references require complete attachment metadata and unlink/delete never remove its bytes', async t => {
  const f = fixture(t), files = new Attachments(f.store, { directory: join(f.root, 'files') });
  const bytes = Buffer.from('fixture image bytes'), id = createHash('sha256').update(bytes).digest('hex');
  const paragraph = { id: 'paragraph', type: 'paragraph', runs: [{ text: '保留字体、颜色与链接', marks: { bold: true, color: '#Ff8800', font_size: 24, href: 'https://example.org/note' } }] };
  const image = { id: 'photo', type: 'image', attachment_id: id, alt: '我的照片' };
  const payload = note('图文笔记', [paragraph, image]);
  const create = command(f.store, 'image-note', payload);
  assert.throws(() => f.store.manual(f.actor, create), { code: 'ATTACHMENT_REFERENCE_UNAVAILABLE' });
  await assert.rejects(files.upload(f.actor, Readable.from([Buffer.from('wrong')]), { expectedSha256: id, filename: 'image.png', mime: 'image/png', epoch: f.store.epoch }));
  assert.throws(() => f.store.manual(f.actor, create), { code: 'ATTACHMENT_REFERENCE_UNAVAILABLE' });
  await files.upload(f.actor, Readable.from([bytes]), { expectedSha256: id, filename: 'image.png', mime: 'image/png', epoch: f.store.epoch });
  const receipt = f.store.manual(f.actor, create); assert.deepEqual(receipt.record.content, payload.content);
  f.store.manual(f.actor, command(f.store, 'image-link', relation('image-note', id, 'attachment')));
  f.store.manual(f.actor, command(f.store, 'unlink-image', note('图文笔记', [paragraph]), 'image-note', 1, 'update'));
  assert.deepEqual(readFileSync(files.get(f.actor, id).path), bytes);
  f.store.undo(f.actor, 'unlink-image', { epoch: f.store.epoch, command_id: 'undo-image-unlink' });
  assert.deepEqual(f.store.record('image-note').content, payload.content);
  f.store.manual(f.actor, command(f.store, 'delete-image-note', {}, 'image-note', 3, 'delete'));
  assert.equal(f.store.record('image-link').deleted, false); assert.deepEqual(readFileSync(files.get(f.actor, id).path), bytes);
  const bundlePath = join(f.root, 'bundle'); backupBundle(f.store, f.actor, files, bundlePath);
  const restored = restoreBundle(bundlePath, join(f.root, 'restored')), copy = new Store(restored.database);
  try {
    const actor = copy.authenticate(copy.issueDevice('new-device').token), restoredFiles = new Attachments(copy, { directory: join(restored.path, 'attachments') });
    assert.deepEqual(copy.record('image-note'), f.store.record('image-note'));
    assert.deepEqual(copy.record('image-link'), f.store.record('image-link'));
    assert.deepEqual(readFileSync(restoredFiles.get(actor, id).path), bytes);
    copy.undo(actor, 'delete-image-note', { epoch: copy.epoch, command_id: 'restore-note' });
    assert.deepEqual(copy.record('image-note').content, payload.content);
  } finally { copy.close(); }
});

test('undo with missing note attachment rolls back the complete multi-record restore', async t => {
  const f = fixture(t), files = new Attachments(f.store, { directory: join(f.root, 'files') });
  const bytes = Buffer.from('original note image'), id = createHash('sha256').update(bytes).digest('hex');
  await files.upload(f.actor, Readable.from([bytes]), { expectedSha256: id, filename: 'image.png', mime: 'image/png', epoch: f.store.epoch });
  f.store.manual(f.actor, command(f.store, 'a', note('A')));
  f.store.manual(f.actor, command(f.store, 'b', note('B', [{ id: 'image', type: 'image', attachment_id: id, alt: '' }])));
  const proposal = f.store.propose(f.actor, { epoch: f.store.epoch, request_id: 'remove-both', mutations: ['a', 'b'].map(entity => command(f.store, entity, {}, entity, 1, 'delete')) });
  f.store.decide(f.actor, proposal.id, { epoch: f.store.epoch, command_id: 'confirmed-delete', decision: 'confirm' });
  // Simulates an unavailable attachment after an incomplete external repair.
  f.store.db.prepare('DELETE FROM attachments WHERE id=?').run(id);
  const cursor = f.store.pull(f.actor).cursor;
  assert.throws(() => f.store.undo(f.actor, 'confirmed-delete', { epoch: f.store.epoch, command_id: 'bad-undo' }), { code: 'ATTACHMENT_REFERENCE_UNAVAILABLE' });
  assert.equal(f.store.record('a').version, 2); assert.equal(f.store.record('a').deleted, true);
  assert.equal(f.store.record('b').version, 2); assert.equal(f.store.pull(f.actor).cursor, cursor);
  assert.equal(f.store.db.prepare("SELECT undone FROM commands WHERE id='confirmed-delete'").get().undone, 0);
});

test('protocol guard also rejects attachment upload/download before metadata or bytes can be accessed', async t => {
  const f = await httpFixture(t), id = '1'.repeat(64);
  const blocked = await fetch(f.origin + `/v1/attachments/${id}?epoch=${f.store.epoch}`, {
    method: 'PUT', headers: { Authorization: `Bearer ${f.device.token}`, 'Content-Type': 'image/png' }, body: Buffer.from('untrusted bytes')
  });
  assert.equal(blocked.status, 426); assert.equal(f.files.list(f.actor).length, 0);
  assert.equal((await f.request(`/v1/attachments/${id}/content`, { protocol: null })).status, 426);
  const hostile = await fetch(f.origin + '/v1/capabilities', { headers: { Origin: 'https://foreign.example' } }); assert.equal(hostile.status, 403);
});

test('typed receipts in persisted failed or conflicted entries cannot bypass version validation on reopen', async () => {
  const storage = memoryStorage(), queue = await OfflineQueue.open({ storage }); await queue.enqueue(command({ epoch: 'epoch' }, 'note', note()));
  storage.value.entries[0].state = 'conflict';
  storage.value.entries[0].receipt = { command_id: 'note', status: 'conflict', details: { current: { ...note(), id: 'note', version: 2, updated_at: 1, deleted: false, content_version: 2 } } };
  const before = clone(storage.value);
  await assert.rejects(OfflineQueue.open({ storage }), { code: 'CONTENT_VERSION_UNSUPPORTED' }); assert.deepEqual(storage.value, before);
});

test('same-version full records compare object keys semantically while content and array order remain protected', async () => {
  const paragraph = (id, text) => ({ id, type: 'paragraph', runs: [{ text, marks: { bold: false, color: '#123456', font_size: 16, href: null } }] });
  const original = { ...note('笔记', [paragraph('first', '第一段'), paragraph('second', '第二段')]), id: 'note', version: 1, deleted: false, updated_at: 1 };
  const cache = await ServerCache.open({ storage: memoryStorage() });
  const page = (cursor, record) => ({ epoch: 'epoch', cursor, has_more: false, changes: [{ cursor, command_id: `command-${cursor}`, record }] });
  await cache.applyPage(page(1, original));
  const reverseKeys = value => Array.isArray(value) ? value.map(reverseKeys) : value && typeof value === 'object'
    ? Object.fromEntries(Object.entries(value).reverse().map(([key, nested]) => [key, reverseKeys(nested)])) : value;
  await cache.applyPage(page(2, reverseKeys(original))); assert.equal(cache.cursor, 2); assert.deepEqual(cache.get('note'), original);
  const edited = clone(original); edited.content.blocks[0].runs[0].text = '实际修改';
  await assert.rejects(cache.applyPage(page(3, edited)), { code: 'SERVER_VERSION_CONFLICT' }); assert.equal(cache.cursor, 2);
  const reordered = clone(original); reordered.content.blocks.reverse();
  await assert.rejects(cache.applyPage(page(3, reordered)), { code: 'SERVER_VERSION_CONFLICT' }); assert.equal(cache.cursor, 2);
});
