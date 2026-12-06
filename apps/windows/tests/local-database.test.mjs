import test from 'node:test';
import assert from 'node:assert/strict';
import { DatabaseSync } from 'node:sqlite';
import { mkdir, mkdtemp, readFile, writeFile, rm, stat, chmod, readdir } from 'node:fs/promises';
import { fileURLToPath } from 'node:url';
import { join, resolve, sep } from 'node:path';
import { spawnSync } from 'node:child_process';
import { LocalDatabase, commandChecksum } from '../local-database.mjs';
import { LocalDatabase as LegacyDatabase } from './fixtures/sqlite-v1.mjs';
import { OfflineQueue, AtomicJsonStorage, ServerCache } from '../shared.mjs';

const root = fileURLToPath(new URL('../.test-data/', import.meta.url));
async function directory(t) {
  await mkdir(root, { recursive: true }); const path = await mkdtemp(join(root, 'sqlite-'));
  t.after(async () => { assert.ok(resolve(path).startsWith(resolve(root) + sep)); await rm(path, { recursive: true, force: true }); }); return path;
}
async function legacy(path) {
  const queue = await OfflineQueue.open({ storage: new AtomicJsonStorage(join(path, 'outbox.json')) });
  for (const id of ['one', 'two']) await queue.enqueue({ command_id: `cmd-${id}`, entity_id: id, epoch: 'original-epoch', base_version: 0, action: 'create', payload: { title: id } });
  await queue.ack({ command_id: 'cmd-two', status: 'completed', record: { id: 'two', version: 1, title: 'two' } });
  const cache = { schema_version: 1, epoch: 'original-epoch', cursor: 7, records: [
    { id: 'one', version: 3, title: 'Cached original', deleted: false, updated_at: 100 },
    { id: 'deleted', version: 4, title: 'Tombstone', deleted: true, updated_at: 100 }
  ] };
  const meta = { version: 1, settings: { baseUrl: 'http://127.0.0.1:4180', theme: 'mist', closeToTray: true },
    operations: [{ id: 'operation', key: 'undo:x', kind: 'undo', status: 'uncertain', body: { command_id: 'original-id' }, created_at: 100 }],
    resolutions: ['resolved-old'], proposals: [{ id: 'proposal', status: 'pending' }], lastSync: '2026-12-01T00:00:00.000Z', extra: { preserved: true } };
  await writeFile(join(path, 'server-cache.json'), JSON.stringify(cache)); await writeFile(join(path, 'desktop.json'), JSON.stringify(meta));
  return { queue: queue.list(), cache, meta };
}

test('legacy JSON migrates to normalized tables, exact read-only backups and high-schema downgrade guards', async t => {
  const path = await directory(t), source = await legacy(path), names = ['outbox.json', 'server-cache.json', 'desktop.json'];
  const originals = await Promise.all(names.map(name => readFile(join(path, name))));
  const database = await LocalDatabase.open({ directory: path });
  try {
    assert.deepEqual((await database.adapter('queue').load()).entries, source.queue);
    const cache = await database.adapter('cache').load(); assert.equal(cache.cursor, 7); assert.equal(cache.epoch, 'original-epoch'); assert.equal(cache.records.find(row => row.id === 'deleted').deleted, true);
    assert.deepEqual(await database.adapter('meta').load(), source.meta);
    assert.equal(database.db.prepare('SELECT state,payload_title FROM outbox WHERE command_id=?').get('cmd-one').state, 'pending');
    assert.equal(database.db.prepare('SELECT version FROM cache_records WHERE id=?').get('one').version, 3);
    assert.equal(database.migrationInfo().sources.length, 3); assert.equal(database.migrationInfo().completed, true);
    for (let i = 0; i < names.length; i++) {
      const backupPath = join(path, 'legacy-v1', database.migrationInfo().manifest.id, names[i]);
      assert.deepEqual(await readFile(backupPath), originals[i]); assert.equal((await stat(backupPath)).mode & 0o222, 0);
      assert.equal(JSON.parse(await readFile(join(path, names[i]), 'utf8')).schema_version, 2147483647);
    }
    await assert.rejects(OfflineQueue.open({ storage: new AtomicJsonStorage(join(path, 'outbox.json')) }), /INVALID_QUEUE_FILE/);
  } finally { database.close(); }
  const reopened = await LocalDatabase.open({ directory: path });
  try { assert.equal((await reopened.adapter('queue').load()).entries.length, 2); } finally { reopened.close(); }
});

test('migration interruption rolls back all rows and success marker, then retries from intact legacy files', async t => {
  const path = await directory(t); await legacy(path); const before = await readFile(join(path, 'outbox.json'));
  await assert.rejects(LocalDatabase.open({ directory: path, beforeMigrationCommit() { throw Error('injected failure'); } }), /injected failure/);
  const inspect = new DatabaseSync(join(path, 'desktop.sqlite'));
  assert.equal(inspect.prepare('SELECT COUNT(*) AS n FROM outbox').get().n, 0);
  assert.equal(inspect.prepare('SELECT COUNT(*) AS n FROM local_metadata').get().n, 0); inspect.close();
  assert.deepEqual(await readFile(join(path, 'outbox.json')), before);
  const database = await LocalDatabase.open({ directory: path }); try { assert.equal((await database.adapter('queue').load()).entries.length, 2); } finally { database.close(); }
});

test('malformed legacy data is never replaced by an empty database and future schemas are refused', async t => {
  const path = await directory(t); await writeFile(join(path, 'outbox.json'), '{bad');
  await assert.rejects(LocalDatabase.open({ directory: path })); assert.equal(await readFile(join(path, 'outbox.json'), 'utf8'), '{bad');
  const inspect = new DatabaseSync(join(path, 'desktop.sqlite')); inspect.exec('PRAGMA user_version=99'); inspect.close();
  await assert.rejects(LocalDatabase.open({ directory: path }), /LOCAL_SCHEMA_TOO_NEW/);
  const after = new DatabaseSync(join(path, 'desktop.sqlite')); assert.equal(after.prepare('PRAGMA user_version').get().user_version, 99); after.close();
});

test('live process ownership prevents a second database instance and CAS rejects stale adapter snapshots', async t => {
  const path = await directory(t), database = await LocalDatabase.open({ directory: path });
  try {
    await assert.rejects(LocalDatabase.open({ directory: path }), /LOCAL_DATABASE_IN_USE/);
    const one = database.adapter('meta'), two = database.adapter('meta'), a = await one.load(), b = await two.load();
    a.settings.theme = 'mist'; await one.save(a); b.settings.theme = 'ocean';
    await assert.rejects(two.save(b), /LOCAL_STATE_STALE/);
    assert.equal((await database.adapter('meta').load()).settings.theme, 'mist');
  } finally { database.close(); }
  const reopened = await LocalDatabase.open({ directory: path }); reopened.close();
});

test('cache rows and cursor share a transaction and a failed page does not advance either', async t => {
  const path = await directory(t), database = await LocalDatabase.open({ directory: path });
  try {
    const adapter = database.adapter('cache'), cache = await ServerCache.open({ storage: adapter });
    await cache.applyPage({ epoch: 'epoch', cursor: 1, has_more: false, changes: [{ cursor: 1, command_id: 'c1', record: { id: 'r', version: 1, title: 'Original', deleted: false, updated_at: 1 } }] });
    const invalid = await adapter.load(); invalid.records[0].title = 'Must rollback'; invalid.cursor = null;
    await assert.rejects(adapter.save(invalid));
    const stored = await database.adapter('cache').load(); assert.equal(stored.cursor, 1); assert.equal(stored.records[0].title, 'Original');
    await cache.applyPage({ epoch: 'epoch', cursor: 2, has_more: false, changes: [{ cursor: 2, command_id: 'c2', record: { id: 'r', version: 2, title: 'Deleted', deleted: true, updated_at: 2 } }] });
    assert.equal(cache.cursor, 2); assert.equal(cache.get('r').deleted, true);
  } finally { database.close(); }
});

test('process crash leaves a recoverable lease, not a permanent lock or lost command', async t => {
  const path = await directory(t);
  const child = spawnSync(process.execPath, [fileURLToPath(new URL('./sqlite-crash-worker.mjs', import.meta.url)), path], { windowsHide: true, encoding: 'utf8' });
  assert.equal(child.status, 91, child.stderr);
  const database = await LocalDatabase.open({ directory: path });
  try { const queue = await OfflineQueue.open({ storage: database.adapter('queue') }); assert.equal(queue.list()[0].command.payload.title, 'Survived crash'); } finally { database.close(); }
});

test('partial guard publication refuses startup and resumes without reimporting or losing commands', async t => {
  const path = await directory(t); await legacy(path);
  await assert.rejects(LocalDatabase.open({ directory: path, beforeGuardWrite(name) { if (name === 'server-cache.json') throw Error('disk failure'); } }), /MIGRATION_GUARD_INCOMPLETE/);
  const inspect = new DatabaseSync(join(path, 'desktop.sqlite'));
  assert.equal(inspect.prepare('SELECT COUNT(*) AS n FROM outbox').get().n, 2);
  assert.equal(inspect.prepare("SELECT COUNT(*) AS n FROM local_metadata WHERE key='legacy_json_migrated'").get().n, 0); inspect.close();
  assert.equal(JSON.parse(await readFile(join(path, 'outbox.json'), 'utf8')).schema_version, 2147483647);
  assert.equal(JSON.parse(await readFile(join(path, 'server-cache.json'), 'utf8')).schema_version, 1);
  const resumed = await LocalDatabase.open({ directory: path });
  try { assert.equal(resumed.migrationInfo().completed, true); assert.equal((await resumed.adapter('queue').load()).entries.length, 2); } finally { resumed.close(); }
});

test('legacy changes after import are kept and never overwritten by guards', async t => {
  const path = await directory(t); await legacy(path);
  await assert.rejects(LocalDatabase.open({ directory: path, beforeGuardWrite() { throw Error('locked file'); } }), /MIGRATION_GUARD_INCOMPLETE/);
  const changed = JSON.parse(await readFile(join(path, 'outbox.json'), 'utf8')); changed.entries[0].command.payload.title = 'Written by old client';
  await writeFile(join(path, 'outbox.json'), JSON.stringify(changed));
  await assert.rejects(LocalDatabase.open({ directory: path }), /LEGACY_CHANGED_AFTER_MIGRATION/);
  assert.equal(JSON.parse(await readFile(join(path, 'outbox.json'), 'utf8')).entries[0].command.payload.title, 'Written by old client');
  const inspect = new DatabaseSync(join(path, 'desktop.sqlite')); assert.equal(inspect.prepare('SELECT payload_title FROM outbox WHERE command_id=?').get('cmd-one').payload_title, 'one'); inspect.close();
});

test('backup checksum mismatch blocks opening the migrated database', async t => {
  const path = await directory(t); await legacy(path); const database = await LocalDatabase.open({ directory: path });
  const backupPath = join(path, 'legacy-v1', database.migrationInfo().manifest.id, 'outbox.json'); database.close();
  await chmod(backupPath, 0o600); await writeFile(backupPath, 'tampered backup');
  await assert.rejects(LocalDatabase.open({ directory: path }), /LEGACY_BACKUP_CHECKSUM_MISMATCH/);
});

async function schemaOne(path) {
  const database = await LegacyDatabase.open({ directory: path });
  const queue = await OfflineQueue.open({ storage: database.adapter('queue') });
  await queue.enqueue({ command_id: 'original-command', epoch: 'original-epoch', entity_id: 'entity', base_version: 1, action: 'update', payload: { title: '升级前未同步编辑' } });
  const cache = await ServerCache.open({ storage: database.adapter('cache') });
  await cache.applyPage({ epoch: 'original-epoch', cursor: 1, has_more: false, changes: [{ cursor: 1, command_id: 'created-before-upgrade', record: { id: 'entity', version: 1, title: '服务端原文', deleted: false, updated_at: 1 } }] });
  const original = queue.list()[0].command; database.close(); return original;
}

test('actual schema-one implementation upgrades with unchanged command checksum and a consistent backup', async t => {
  const path = await directory(t), original = await schemaOne(path), database = await LocalDatabase.open({ directory: path });
  try {
    assert.equal(database.migrationInfo().schema, 9);
    assert.deepEqual((await database.adapter('queue').load()).entries[0].command, original);
    const saved = database.db.prepare('SELECT command_json,command_hash FROM outbox').get();
    assert.deepEqual(JSON.parse(saved.command_json), original); assert.equal(saved.command_hash, commandChecksum(original)); assert.equal('type' in original.payload, false);
    const manifest = JSON.parse(database.db.prepare('SELECT backup_json FROM schema_migrations WHERE version=2').get().backup_json);
    const backupPath = join(path, 'schema-backups', manifest.name);
    assert.equal((await stat(backupPath)).mode & 0o222, 0);
    const backup = new DatabaseSync(backupPath, { readOnly: true });
    try { assert.equal(backup.prepare('PRAGMA user_version').get().user_version, 1); assert.equal(backup.prepare('SELECT payload_title FROM outbox').get().payload_title, original.payload.title); } finally { backup.close(); }
  } finally { database.close(); }
  await assert.rejects(LegacyDatabase.open({ directory: path }), /LOCAL_SCHEMA_TOO_NEW/);
});

test('schema-two migration failure leaves schema-one and all original commands intact', async t => {
  const path = await directory(t), original = await schemaOne(path);
  await assert.rejects(LocalDatabase.open({ directory: path, beforeSchemaCommit() { throw Error('injected schema failure'); } }), /injected schema failure/);
  const inspect = new DatabaseSync(join(path, 'desktop.sqlite'));
  try { assert.equal(inspect.prepare('PRAGMA user_version').get().user_version, 1); assert.equal(inspect.prepare('SELECT payload_title FROM outbox').get().payload_title, original.payload.title); assert.equal(inspect.prepare('PRAGMA table_info(outbox)').all().some(row => row.name === 'command_json'), false); } finally { inspect.close(); }
  const recovered = await LocalDatabase.open({ directory: path });
  try { assert.deepEqual((await recovered.adapter('queue').load()).entries[0].command, original); } finally { recovered.close(); }
});

test('persisted commands cannot change payload under the same ID and state updates retain original JSON', async t => {
  const path = await directory(t); await schemaOne(path); const database = await LocalDatabase.open({ directory: path });
  try {
    const adapter = database.adapter('queue'), first = await adapter.load(), raw = database.db.prepare('SELECT command_json FROM outbox').get().command_json;
    first.entries[0].state = 'syncing'; await adapter.save(first); assert.equal(database.db.prepare('SELECT command_json FROM outbox').get().command_json, raw);
    const altered = await adapter.load(); altered.entries[0].command.payload.title = 'accidental replacement'; await assert.rejects(adapter.save(altered), /IMMUTABLE_COMMAND_CHANGED/);
    assert.equal(database.db.prepare('SELECT command_json FROM outbox').get().command_json, raw);
    database.db.prepare("UPDATE outbox SET command_hash='tampered'").run(); await assert.rejects(database.adapter('queue').load(), /LOCAL_COMMAND_CHECKSUM_MISMATCH/);
  } finally { database.close(); }
});

test('shared record fixtures retain full payload and formatting through normalized SQLite close/reopen', async t => {
  const path = await directory(t), fixtures = JSON.parse(await readFile(new URL('../../../foundation/contracts/record-fixtures.json', import.meta.url), 'utf8'));
  const database = await LocalDatabase.open({ directory: path });
  try {
    const queue = await OfflineQueue.open({ storage: database.adapter('queue') }), cache = await ServerCache.open({ storage: database.adapter('cache') });
    for (const [index, item] of fixtures.valid.entries()) await queue.enqueue({ command_id: `fixture-command-${index}`, entity_id: item.record.id, epoch: 'fixture-epoch', base_version: 0, action: 'create', payload: item.payload });
    await cache.applyPage({ epoch: 'fixture-epoch', cursor: fixtures.valid.length, has_more: false, changes: fixtures.valid.map((item, index) => ({ cursor: index + 1, command_id: `fixture-command-${index}`, record: item.record })) });
  } finally { database.close(); }
  const reopened = await LocalDatabase.open({ directory: path });
  try {
    const queue = await OfflineQueue.open({ storage: reopened.adapter('queue') }), cache = await ServerCache.open({ storage: reopened.adapter('cache') });
    fixtures.valid.forEach((item, index) => { assert.deepEqual(queue.list()[index].command.payload, item.payload, item.name); assert.deepEqual(cache.get(item.record.id), item.record, item.name); });
  } finally { reopened.close(); }
});

test('invalid schema-one cache or receipt is rejected before schema changes and keeps its backup', async t => {
  for (const kind of ['cache', 'receipt']) {
    const path = await directory(t); await schemaOne(path); const corrupt = new DatabaseSync(join(path, 'desktop.sqlite'));
    if (kind === 'cache') corrupt.prepare("UPDATE cache_records SET event_json=?").run(JSON.stringify({ unexpected: true }));
    else {
      const meta = { id: 'bad-op', key: 'undo:bad', kind: 'undo', status: 'completed', receipt: { records: [{ id: 'bad', title: 'future', version: 1, deleted: false, updated_at: 1, type: 'note', content_version: 99, content: { blocks: [] } }] } };
      corrupt.prepare('INSERT INTO online_operations VALUES(?,?,?,?,?)').run(meta.id, 0, meta.kind, meta.status, JSON.stringify(meta));
    }
    corrupt.close(); await assert.rejects(LocalDatabase.open({ directory: path }));
    const backupNames = (await readdir(join(path, 'schema-backups'))).filter(name => name.endsWith('.sqlite'));
    assert.equal(backupNames.length, 1); assert.equal((await stat(join(path, 'schema-backups', backupNames[0]))).mode & 0o222, 0);
    assert.ok(JSON.parse(await readFile(join(path, 'schema-backups', backupNames[0] + '.json'), 'utf8')).sha256);
    const inspect = new DatabaseSync(join(path, 'desktop.sqlite'));
    try { assert.equal(inspect.prepare('PRAGMA user_version').get().user_version, 1); assert.equal(inspect.prepare('PRAGMA table_info(outbox)').all().some(row => row.name === 'command_json'), false); assert.equal(inspect.prepare('SELECT COUNT(*) AS n FROM outbox').get().n, 1); } finally { inspect.close(); }
  }
});

