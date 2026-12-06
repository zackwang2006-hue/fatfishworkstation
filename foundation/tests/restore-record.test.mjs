import test from 'node:test';
import assert from 'node:assert/strict';
import { once } from 'node:events';
import { mkdtempSync, readFileSync, writeFileSync, rmSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join, resolve, sep, basename } from 'node:path';
import { Readable } from 'node:stream';
import { Store } from '../store.mjs';
import { Attachments } from '../attachments.mjs';
import { createServer } from '../server.mjs';
import { backupBundle, restoreBundle } from '../bundle.mjs';
const fixtures = JSON.parse(readFileSync(new URL('../contracts/rich-editor-fixtures.json', import.meta.url), 'utf8'));
const imageId = fixtures.attachment.sha256, png = Buffer.from(fixtures.attachment.base64, 'base64'), payload = fixtures.cases[0].payload;
const relation = (source, id) => ({ title: '引用', type: 'relation', content_version: 1, content: { source_id: source, target: { kind: 'record', id }, relation: 'reference' } });
async function fixture(t) {
  const root = mkdtempSync(join(tmpdir(), 'jingjing-restore-record-'));
  const f = { root, now: 1700000000000 }; f.store = new Store(join(root, 'db.sqlite'), { clock: () => f.now });
  f.device = f.store.issueDevice('restore-owner'); f.actor = f.store.authenticate(f.device.token); f.files = new Attachments(f.store, { directory: join(root, 'files') });
  f.server = createServer(f.store, { attachments: f.files, logger() {} }); f.server.listen(0, '127.0.0.1'); await once(f.server, 'listening');
  f.origin = `http://127.0.0.1:${f.server.address().port}`;
  f.request = async (path, body, { token = f.device.token, protocol = '4' } = {}) => { const response = await fetch(f.origin + path, { method: body === undefined ? 'GET' : 'POST', headers: { ...(token ? { Authorization: `Bearer ${token}` } : {}), ...(protocol ? { 'X-Jingjing-Protocol': protocol } : {}), ...(body ? { 'Content-Type': 'application/json' } : {}) }, body: body === undefined ? undefined : JSON.stringify(body) }); return { status: response.status, body: await response.json() }; };
  f.cmd = (id, entity, body, version = 0, action = version ? 'update' : 'create') => ({ epoch: f.store.epoch, command_id: id, entity_id: entity, base_version: version, action, payload: body });
  f.write = (id, entity, body, version, action) => f.store.manual(f.actor, f.cmd(id, entity, body, version, action));
  f.restoreBody = (id = 'restore', version = 2) => ({ epoch: f.store.epoch, command_id: id, base_version: version });
  f.upload = () => f.files.upload(f.actor, Readable.from([png]), { expectedSha256: imageId, filename: 'fixture.png', mime: 'image/png', epoch: f.store.epoch });
  await f.upload();
  t.after(async () => { await new Promise(r => f.server.close(r)); f.store.close(); assert.ok(resolve(root).startsWith(resolve(tmpdir()) + sep) && basename(root).startsWith('jingjing-restore-record-')); rmSync(root, { recursive: true, force: true }); });
  return f;
}

test('restore HTTP supports another device deletion older than 72 hours and restores exact original ID/content', async t => {
  const f = await fixture(t); f.write('create', 'note', payload); const other = f.store.authenticate(f.store.issueDevice('other-device').token);
  f.store.manual(other, f.cmd('other-delete', 'note', {}, 1, 'delete')); f.now += 73 * 3600000;
  const restored = await f.request('/v1/records/note/restore', f.restoreBody()); assert.equal(restored.status, 200);
  assert.deepEqual(restored.body.records[0].content, payload.content); assert.equal(restored.body.records[0].id, 'note'); assert.equal(restored.body.records[0].version, 3); assert.equal(restored.body.records[0].deleted, false);
  assert.equal(restored.body.undo_until, f.now + 72 * 3600000);
  const undone = f.store.undo(f.actor, 'restore', { epoch: f.store.epoch, command_id: 'undo-restore' }); assert.equal(undone.records[0].deleted, true); assert.deepEqual(undone.records[0].content, payload.content);
  const replay = await f.request('/v1/records/note/restore', f.restoreBody()); assert.equal(replay.body.undone, true); assert.equal(f.store.record('note').version, 4);
});

test('offline persisted restore request and lost-response replay use the exact ID/body without another version', async t => {
  const f = await fixture(t); f.write('create', 'note', payload); f.write('delete', 'note', {}, 1, 'delete');
  const body = f.restoreBody(), path = join(f.root, 'offline-restore.json'); writeFileSync(path, JSON.stringify({ path: '/v1/records/note/restore', server_scope: f.origin, body }));
  const queued = JSON.parse(readFileSync(path, 'utf8')); const first = await f.request(queued.path, queued.body); assert.equal(first.status, 200); // The caller deliberately ignores this reply.
  const reloaded = JSON.parse(readFileSync(path, 'utf8')); const repeated = await f.request(reloaded.path, reloaded.body); assert.deepEqual(repeated, first);
  assert.equal(f.store.record('note').version, 3); assert.deepEqual(reloaded.body, body);
  const changed = await f.request(queued.path, { ...body, base_version: 3 }); assert.equal(changed.status, 409); assert.equal(changed.body.error, 'IDEMPOTENCY_CONFLICT');
});

test('stale restore version binds a conflict receipt and never overwrites a later restored edit', async t => {
  const f = await fixture(t); f.write('create', 'note', payload); f.write('delete', 'note', {}, 1, 'delete');
  f.store.restore(f.actor, 'note', f.restoreBody('other-restore')); const edited = structuredClone(payload); edited.content.blocks[0].runs[0].text = '他端最新'; f.write('later-edit', 'note', edited, 3);
  const body = f.restoreBody('stale'), first = await f.request('/v1/records/note/restore', body); assert.equal(first.status, 409); assert.equal(first.body.status, 'conflict'); assert.equal(first.body.details.current.version, 4);
  assert.deepEqual(await f.request('/v1/records/note/restore', body), first); assert.deepEqual(f.store.record('note').content, edited.content);
});

test('restore owner/protocol/strict-body validation cannot accept payload replacement or caller identity', async t => {
  const f = await fixture(t); f.write('create', 'note', payload); f.write('delete', 'note', {}, 1, 'delete');
  const agent = f.store.issueDevice('agent', 'agent'); assert.equal((await f.request('/v1/records/note/restore', f.restoreBody(), { token: agent.token })).status, 403);
  assert.equal((await f.request('/v1/records/note/restore', f.restoreBody(), { token: null })).status, 401);
  assert.equal((await f.request('/v1/records/note/restore', f.restoreBody(), { protocol: null })).status, 426);
  for (const extra of [{ payload: { title: 'overwrite' } }, { actor: 'owner' }, { base_version: 0 }, { base_version: 1.5 }]) {
    const result = await f.request('/v1/records/note/restore', { ...f.restoreBody(), ...extra }); assert.equal(result.status, 400); assert.equal(result.body.error, 'INVALID_RESTORE');
  }
  assert.equal(f.store.record('note').version, 2); assert.equal(f.store.record('note').deleted, true);
});

test('restoring relation validates endpoint and duplicate dependencies atomically', async t => {
  const f = await fixture(t); f.write('a', 'a', payload); f.write('b', 'b', payload); f.write('edge', 'edge', relation('a', 'b'));
  f.write('delete-edge', 'edge', {}, 1, 'delete'); f.write('delete-b', 'b', {}, 1, 'delete');
  const body = f.restoreBody('restore-edge'); const failed = await f.request('/v1/records/edge/restore', body); assert.equal(failed.status, 409); assert.equal(failed.body.error, 'RELATION_ENDPOINT_UNAVAILABLE'); assert.equal(f.store.record('edge').version, 2);
  f.store.restore(f.actor, 'b', f.restoreBody('restore-b')); const restored = await f.request('/v1/records/edge/restore', body); assert.equal(restored.status, 200); assert.equal(restored.body.records[0].version, 3);
  f.write('delete-again', 'edge', {}, 3, 'delete'); f.write('duplicate', 'duplicate', relation('a', 'b'));
  const duplicate = await f.request('/v1/records/edge/restore', f.restoreBody('restore-duplicate', 4)); assert.equal(duplicate.body.error, 'RELATION_DUPLICATE'); assert.equal(f.store.record('edge').deleted, true); assert.equal(f.store.record('edge').version, 4);
});

test('restoring note with missing image fails without publishing content, change or receipt and may retry after repair', async t => {
  const f = await fixture(t); f.write('create', 'note', payload); f.write('delete', 'note', {}, 1, 'delete');
  const cursor = f.store.pull(f.actor).cursor; f.store.db.prepare('DELETE FROM attachments WHERE id=?').run(imageId);
  const body = f.restoreBody(); const failed = await f.request('/v1/records/note/restore', body); assert.equal(failed.body.error, 'ATTACHMENT_REFERENCE_UNAVAILABLE'); assert.equal(f.store.pull(f.actor).cursor, cursor); assert.equal(f.store.record('note').version, 2);
  assert.equal(f.store.db.prepare('SELECT COUNT(*) AS n FROM commands WHERE id=?').get(body.command_id).n, 0);
  await f.upload(); assert.equal((await f.request('/v1/records/note/restore', body)).status, 200); assert.equal(f.store.record('note').version, 3);
});

test('restore rollback on interrupted commit keeps tombstone and permits unchanged retry', async t => {
  const f = await fixture(t); f.write('create', 'note', payload); f.write('delete', 'note', {}, 1, 'delete'); const cursor = f.store.pull(f.actor).cursor;
  f.store.beforeCommit = () => { throw Error('injected interruption'); };
  assert.throws(() => f.store.restore(f.actor, 'note', f.restoreBody()), /injected interruption/); f.store.beforeCommit = undefined;
  assert.equal(f.store.record('note').version, 2); assert.equal(f.store.record('note').deleted, true); assert.equal(f.store.pull(f.actor).cursor, cursor);
  assert.equal(f.store.restore(f.actor, 'note', f.restoreBody()).records[0].version, 3);
});

test('restore receipt survives bundle restore with image and original restore remains undoable', async t => {
  const f = await fixture(t); f.write('create', 'note', payload); f.write('delete', 'note', {}, 1, 'delete'); f.store.restore(f.actor, 'note', f.restoreBody());
  const source = join(f.root, 'bundle'); backupBundle(f.store, f.actor, f.files, source); const result = restoreBundle(source, join(f.root, 'restored')); const restored = new Store(result.database, { clock: () => f.now });
  try { const actor = restored.authenticate(restored.issueDevice('restored').token), files = new Attachments(restored, { directory: join(result.path, 'attachments') }); assert.deepEqual(restored.record('note'), f.store.record('note')); assert.deepEqual(readFileSync(files.get(actor, imageId).path), png);
    const undone = restored.undo(actor, 'restore', { epoch: restored.epoch, command_id: 'undo-restored-operation' }); assert.equal(undone.records[0].deleted, true); assert.equal(undone.records[0].version, 4);
  } finally { restored.close(); }
});

test('restoring endpoint does not resurrect separately deleted reference and undo restore preserves the reference', async t => {
  const f = await fixture(t); f.write('a', 'a', payload); f.write('b', 'b', payload); f.write('edge', 'edge', relation('a', 'b'));
  f.write('delete-a', 'a', {}, 1, 'delete'); f.write('unlink', 'edge', {}, 1, 'delete'); const edge = f.store.record('edge');
  f.store.restore(f.actor, 'a', f.restoreBody()); assert.deepEqual(f.store.record('edge'), edge);
  f.store.undo(f.actor, 'restore', { epoch: f.store.epoch, command_id: 'undo-restore' }); assert.deepEqual(f.store.record('edge'), edge); assert.equal(f.store.record('a').deleted, true);
});

test('undo restore has its own 72-hour boundary and refuses a later edit', async t => {
  const f = await fixture(t); f.write('a', 'a', payload); f.write('delete-a', 'a', {}, 1, 'delete'); f.store.restore(f.actor, 'a', f.restoreBody()); f.now += 72 * 3600000;
  assert.equal(f.store.undo(f.actor, 'restore', { epoch: f.store.epoch, command_id: 'boundary' }).records[0].deleted, true);
  f.store.restore(f.actor, 'a', f.restoreBody('restore-again', 4)); f.now += 72 * 3600000 + 1;
  assert.throws(() => f.store.undo(f.actor, 'restore-again', { epoch: f.store.epoch, command_id: 'expired' }), { code: 'UNDO_EXPIRED' });
  f.write('b', 'b', payload); f.write('delete-b', 'b', {}, 1, 'delete'); f.store.restore(f.actor, 'b', f.restoreBody('restore-b')); f.write('edit-b', 'b', fixtures.cases[1].payload, 3);
  assert.equal(f.store.undo(f.actor, 'restore-b', { epoch: f.store.epoch, command_id: 'cannot-overwrite' }).status, 'conflict'); assert.equal(f.store.record('b').version, 4);
});

test('restore is not a sync mutation and old epoch restore never crosses restored branches', async t => {
  const f = await fixture(t); f.write('create', 'note', payload); f.write('delete', 'note', {}, 1, 'delete');
  assert.throws(() => f.store.manual(f.actor, f.cmd('wrong-route', 'note', {}, 2, 'restore')), { code: 'INVALID_MUTATION' });
  const result = await f.request('/v1/records/note/restore', { ...f.restoreBody(), epoch: 'old-epoch' }); assert.equal(result.status, 409); assert.equal(result.body.error, 'SYNC_RESET_REQUIRED'); assert.equal(f.store.record('note').version, 2);
});
