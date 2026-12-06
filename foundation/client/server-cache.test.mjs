import test from 'node:test';
import assert from 'node:assert/strict';
import { mkdtemp, readFile, writeFile, rm } from 'node:fs/promises';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import { ServerCache } from './server-cache.mjs';
import { AtomicJsonStorage, OfflineQueue } from './offline-queue.mjs';

const change = (cursor, id = 'one', version = cursor, extra = {}) => ({ cursor, command_id: `cmd-${cursor}`,
  record: { id, version, title: `Title ${version}`, deleted: false, updated_at: 1700000000000 + cursor, ...extra } });
const page = (changes, extra = {}) => ({ epoch: 'epoch-one', cursor: changes.at(-1)?.cursor ?? 0, has_more: false, changes, ...extra });
function memoryStorage(initial = null) {
  return { data: structuredClone(initial), failSave: false, saves: 0,
    async load() { return structuredClone(this.data); },
    async save(data) { if (this.failSave) throw Error('DISK_FULL'); this.data = structuredClone(data); this.saves++; } };
}
async function fixture(t) {
  const directory = await mkdtemp(join(tmpdir(), 'jingjing-cache-'));
  t.after(() => rm(directory, { recursive: true, force: true }));
  return join(directory, 'cache.json');
}

test('file cache persists records, cursor and epoch and reads offline after restart', async t => {
  const path = await fixture(t);
  const cache = await ServerCache.open({ storage: new AtomicJsonStorage(path) });
  const requests = [];
  const summary = await cache.pull(async request => {
    requests.push(request);
    return request.cursor === 0 ? page([change(1), change(2, 'two', 1)], { has_more: true }) : page([change(3, 'three', 1)]);
  }, { limit: 2 });
  assert.deepEqual(requests, [{ epoch: null, cursor: 0, limit: 2 }, { epoch: 'epoch-one', cursor: 2, limit: 2 }]);
  assert.deepEqual(summary, { cursor: 3, pages: 2, applied: 3, has_more: false });
  const reopened = await ServerCache.open({ storage: new AtomicJsonStorage(path) });
  assert.equal(reopened.cursor, 3); assert.equal(reopened.epoch, 'epoch-one');
  assert.equal(reopened.list().length, 3);
  const copy = reopened.list(); copy[0].title = 'mutated';
  assert.equal(reopened.get('one').title, 'Title 1');
  assert.equal(reopened.get('missing'), null);
});

test('tombstones survive restart, stay excluded from ordinary lists and prevent resurrection', async t => {
  const path = await fixture(t), cache = await ServerCache.open({ storage: new AtomicJsonStorage(path) });
  await cache.applyPage(page([change(1), change(2, 'one', 2, { deleted: true })]));
  await cache.applyPage(page([change(1)]));
  const reopened = await ServerCache.open({ storage: new AtomicJsonStorage(path) });
  assert.deepEqual(reopened.list(), []);
  assert.equal(reopened.list({ includeDeleted: true })[0].deleted, true);
  assert.equal(reopened.cursor, 2);
});

test('duplicate and stale pages are no-ops; overlapping pages only apply unseen changes', async () => {
  const storage = memoryStorage(), cache = await ServerCache.open({ storage });
  const first = page([change(1), change(2, 'two', 1)]);
  await cache.applyPage(first); await cache.applyPage(first); await cache.applyPage(page([change(1)]));
  assert.equal(storage.saves, 1);
  await cache.applyPage(page([change(2, 'two', 1), change(3, 'three', 1)]), { fromCursor: 1 });
  assert.equal(cache.cursor, 3); assert.equal(cache.list().length, 3);
});

test('entity versions never move backwards and contradictory same-version content rejects the page', async () => {
  const cache = await ServerCache.open({ storage: memoryStorage() });
  await cache.applyPage(page([change(1, 'one', 4)]));
  await cache.applyPage(page([change(2, 'one', 2)]));
  assert.equal(cache.cursor, 2); assert.equal(cache.get('one').version, 4);
  await assert.rejects(cache.applyPage(page([change(3, 'one', 4, { title: 'Contradiction' })])), /SERVER_VERSION_CONFLICT/);
  assert.equal(cache.cursor, 2); assert.equal(cache.get('one').title, 'Title 4');
});

test('a network failure preserves offline records and the committed cursor for retry', async () => {
  const storage = memoryStorage(), cache = await ServerCache.open({ storage });
  await cache.applyPage(page([change(1)]));
  const before = structuredClone(storage.data);
  await assert.rejects(cache.pull(async () => { throw Error('OFFLINE'); }), /OFFLINE/);
  assert.deepEqual(storage.data, before); assert.equal(cache.cursor, 1);
  let sent;
  await cache.pull(async request => { sent = request; return page([change(2)]); });
  assert.equal(sent.cursor, 1); assert.equal(cache.cursor, 2);
});

test('page records and cursor publish only after one successful save', async () => {
  const storage = memoryStorage(), cache = await ServerCache.open({ storage });
  await cache.applyPage(page([change(1)]));
  storage.failSave = true;
  await assert.rejects(cache.pull(async () => page([change(2), change(3, 'two', 1)])), /DISK_FULL/);
  assert.equal(cache.cursor, 1); assert.equal(storage.data.cursor, 1); assert.equal(cache.get('two'), null);
  assert.equal(cache.get('one').version, 1);
  storage.failSave = false;
  await cache.pull(async () => page([change(2), change(3, 'two', 1)]));
  assert.equal(cache.cursor, 3); assert.equal(storage.saves, 2);
});

test('failure on a later page retains earlier committed pages and resumes there', async () => {
  const cache = await ServerCache.open({ storage: memoryStorage() });
  await assert.rejects(cache.pull(async ({ cursor }) => {
    if (cursor === 0) return page([change(1)], { has_more: true });
    throw Error('OFFLINE');
  }), /OFFLINE/);
  assert.equal(cache.cursor, 1); assert.equal(cache.list().length, 1);
  await cache.pull(async ({ cursor }) => { assert.equal(cursor, 1); return page([change(2)]); });
  assert.equal(cache.get('one').version, 2);
});

test('malformed pages do not persist any part of the page', async () => {
  const invalid = [
    page([change(1)], { cursor: 2 }), page([change(2), change(1)]), page([change(1), change(1)]),
    page([], { has_more: true }), page([], { cursor: 1 }), page([change(1)], { epoch: null }),
    page([change(1, 'one', 0)]), page([change(1, 'one', 1, { deleted: 'yes' })]),
    page([change(1)], { has_more: 'true' })
  ];
  for (const response of invalid) {
    const storage = memoryStorage(), cache = await ServerCache.open({ storage });
    await assert.rejects(cache.pull(async () => response));
    assert.equal(cache.cursor, 0); assert.equal(cache.epoch, null); assert.deepEqual(cache.list(), []); assert.equal(storage.data, null);
  }
});

test('pull validates requested cursor and page size and bounds the number of pages', async () => {
  const cache = await ServerCache.open({ storage: memoryStorage() });
  await cache.applyPage(page([change(1)]));
  await assert.rejects(cache.pull(async () => page([])), /INVALID_PULL_PAGE/);
  await assert.rejects(cache.pull(async () => page([change(2), change(3)]), { limit: 1 }), /INVALID_PULL_PAGE/);
  await assert.rejects(cache.pull(async () => page([]), { limit: 101 }), /INVALID_PULL_OPTIONS/);
  const summary = await cache.pull(async ({ cursor }) => page([change(cursor + 1)], { has_more: true }), { maxPages: 2 });
  assert.equal(summary.pages, 2); assert.equal(summary.has_more, true); assert.equal(cache.cursor, 3);
});

test('concurrent pull is single flight', async () => {
  const cache = await ServerCache.open({ storage: memoryStorage() });
  let release, entered, calls = 0;
  const start = new Promise(resolve => entered = resolve), wait = new Promise(resolve => release = resolve);
  const transport = async () => { calls++; entered(); await wait; return page([change(1)]); };
  const one = cache.pull(transport), two = cache.pull(transport);
  assert.strictEqual(one, two);
  await start; release(); await one; assert.equal(calls, 1);
});

test('changed server epoch requires explicit reset and preserves old offline data', async () => {
  const storage = memoryStorage(), cache = await ServerCache.open({ storage });
  await cache.applyPage(page([change(1)]));
  const previous = structuredClone(storage.data);
  await assert.rejects(cache.pull(async () => page([], { epoch: 'restored-server' })), /SYNC_RESET_REQUIRED/);
  assert.deepEqual(storage.data, previous); assert.equal(cache.get('one').version, 1);
  await assert.rejects(cache.applyPage(page([change(1)], { epoch: 'restored-server' })), /SYNC_RESET_REQUIRED/);
  await cache.reset(); assert.equal(cache.cursor, 0); assert.equal(cache.epoch, null); assert.deepEqual(cache.list(), []);
  await cache.pull(async request => {
    assert.deepEqual(request, { epoch: null, cursor: 0, limit: 100 });
    return page([change(1, 'restored', 1)], { epoch: 'restored-server' });
  });
  assert.equal(cache.epoch, 'restored-server'); assert.equal(cache.get('one'), null);
});

test('reset persistence failure leaves the old cache untouched', async () => {
  const storage = memoryStorage(), cache = await ServerCache.open({ storage });
  await cache.applyPage(page([change(1)])); storage.failSave = true;
  await assert.rejects(cache.reset(), /DISK_FULL/);
  assert.equal(cache.cursor, 1); assert.equal(cache.epoch, 'epoch-one');
});

test('response already in flight cannot repopulate the cache after explicit reset', async () => {
  const cache = await ServerCache.open({ storage: memoryStorage() });
  let release, entered;
  const start = new Promise(resolve => entered = resolve), wait = new Promise(resolve => release = resolve);
  const pending = cache.pull(async () => { entered(); await wait; return page([change(1)]); });
  const rejected = assert.rejects(pending, /SYNC_RESET_REQUIRED/);
  await start; await cache.reset(); release(); await rejected;
  assert.equal(cache.epoch, null); assert.equal(cache.cursor, 0); assert.deepEqual(cache.list(), []);
});

test('empty first page persists epoch; corrupt storage and duplicate persisted records fail visibly', async t => {
  const storage = memoryStorage(), cache = await ServerCache.open({ storage });
  await cache.pull(async () => page([]));
  assert.equal((await ServerCache.open({ storage })).epoch, 'epoch-one');
  const path = await fixture(t); await writeFile(path, '{broken');
  await assert.rejects(ServerCache.open({ storage: new AtomicJsonStorage(path) }));
  assert.equal(await readFile(path, 'utf8'), '{broken');
  await assert.rejects(ServerCache.open({ storage: memoryStorage({ schema_version: 1, epoch: null, cursor: 1, records: [] }) }), /INVALID_CACHE_FILE/);
  await assert.rejects(ServerCache.open({ storage: memoryStorage({ schema_version: 1, epoch: 'a', cursor: 1, records: [change(1).record, change(1).record] }) }), /INVALID_CACHE_FILE/);
});

test('pull and explicit reset never overwrite or delete unsynced local commands', async () => {
  const cache = await ServerCache.open({ storage: memoryStorage() });
  const queue = await OfflineQueue.open({ storage: memoryStorage() });
  const command = { command_id: 'local-edit', entity_id: 'one', epoch: 'epoch-one', base_version: 1, action: 'update', payload: { title: 'My offline edit' } };
  await queue.enqueue(command);
  await cache.pull(async () => page([change(1, 'one', 2)]));
  assert.equal(cache.get('one').title, 'Title 2'); assert.deepEqual(queue.list()[0].command, command);
  await cache.reset(); assert.equal(queue.list()[0].state, 'pending'); assert.deepEqual(queue.list()[0].command, command);
  await cache.pull(async () => page([change(1, 'one', 2)], { epoch: 'restored-epoch' }));
  await queue.flush(async ({ commands }) => {
    assert.equal(cache.epoch, 'restored-epoch'); assert.equal(commands[0].epoch, 'epoch-one');
    return { results: [{ command_id: commands[0].command_id, status: 'failed', error: { code: 'SYNC_RESET_REQUIRED' } }] };
  });
  assert.deepEqual(queue.list()[0].command, command); assert.equal(queue.list()[0].state, 'failed');
});
