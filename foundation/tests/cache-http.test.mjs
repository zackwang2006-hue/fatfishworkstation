import test from 'node:test';
import assert from 'node:assert/strict';
import { mkdtemp, readFile, rm } from 'node:fs/promises';
import { tmpdir } from 'node:os';
import { basename, join, resolve, sep } from 'node:path';
import { once } from 'node:events';
import { Store } from '../store.mjs';
import { createServer } from '../server.mjs';
import { backup, restore } from '../backup.mjs';
import { AtomicJsonStorage, OfflineQueue } from '../client/offline-queue.mjs';
import { ServerCache } from '../client/server-cache.mjs';

async function fixture(t) {
  const root = await mkdtemp(join(tmpdir(), 'jingjing-cache-http-'));
  const services = [], stores = [];
  t.after(async () => {
    for (const server of services) if (server.listening) await new Promise((done, reject) => server.close(error => error ? reject(error) : done()));
    for (const store of stores) store.close();
    const target = resolve(root), parent = resolve(tmpdir());
    assert.ok(target.startsWith(parent + sep) && basename(target).startsWith('jingjing-cache-http-'));
    await rm(target, { recursive: true, force: true });
  });
  const makeStore = name => { const store = new Store(join(root, name)); stores.push(store); return store; };
  async function serve(store) {
    const server = createServer(store, { logger() {} }); services.push(server);
    server.listen(0, '127.0.0.1'); await once(server, 'listening');
    return { server, url: `http://127.0.0.1:${server.address().port}` };
  }
  return { root, makeStore, serve };
}

function httpClient(url, token) {
  return {
    url, token,
    async request(path, { method = 'GET', body } = {}) {
      const response = await fetch(this.url + path, { method,
        headers: { 'X-Jingjing-Protocol': '4', Authorization: `Bearer ${this.token}`, ...(body === undefined ? {} : { 'Content-Type': 'application/json' }) },
        body: body === undefined ? undefined : JSON.stringify(body), signal: AbortSignal.timeout(5000)
      });
      const data = await response.json();
      if (!response.ok) throw Object.assign(new Error(data.error || `HTTP_${response.status}`), { code: data.error, status: response.status });
      return data;
    },
    pull({ epoch, cursor, limit }) {
      const query = new URLSearchParams({ cursor: String(cursor), limit: String(limit) });
      if (epoch !== null) query.set('epoch', epoch);
      return this.request(`/v1/sync/pull?${query}`);
    },
    push(body) { return this.request('/v1/sync/push', { method: 'POST', body }); },
    write(command) { return this.request('/v1/records', { method: 'POST', body: command }); }
  };
}

const command = (epoch, command_id, entity_id, base_version, title, action = base_version ? 'update' : 'create') => ({
  epoch, command_id, entity_id, base_version, action, payload: action === 'delete' ? {} : { title }
});

test('real HTTP cache persists two rounds of updates and deletion tombstones for offline reopening', async t => {
  const f = await fixture(t), store = f.makeStore('live.sqlite'), device = store.issueDevice('cache-device');
  const { server, url } = await f.serve(store), client = httpClient(url, device.token);
  const path = join(f.root, 'cache.json');
  let cache = await ServerCache.open({ storage: new AtomicJsonStorage(path) });
  await client.write(command(store.epoch, 'create-shared', 'shared', 0, 'First'));
  await client.write(command(store.epoch, 'create-other', 'other', 0, 'Keep offline'));
  const first = await cache.pull(request => client.pull(request), { limit: 1 });
  assert.equal(first.pages, 2); assert.equal(cache.cursor, 2); assert.equal(cache.get('shared').version, 1);

  await client.write(command(store.epoch, 'edit-shared-1', 'shared', 1, 'Second'));
  const second = await cache.pull(request => client.pull(request));
  assert.equal(second.pages, 1); assert.equal(cache.cursor, 3); assert.equal(cache.get('shared').title, 'Second');
  await client.write(command(store.epoch, 'edit-shared-2', 'shared', 2, 'Third'));
  await cache.pull(request => client.pull(request));
  assert.equal(cache.get('shared').version, 3); assert.equal(cache.get('shared').title, 'Third');

  await client.write(command(store.epoch, 'delete-shared', 'shared', 3, '', 'delete'));
  await cache.pull(request => client.pull(request));
  assert.equal(cache.cursor, 5); assert.deepEqual(cache.list().map(row => row.id), ['other']);
  assert.equal(cache.get('shared').deleted, true); assert.equal(cache.get('shared').version, 4);
  const expected = cache.list({ includeDeleted: true }), epoch = cache.epoch;

  await new Promise((done, reject) => server.close(error => error ? reject(error) : done()));
  cache = await ServerCache.open({ storage: new AtomicJsonStorage(path) });
  assert.deepEqual(cache.list({ includeDeleted: true }), expected);
  assert.equal(cache.cursor, 5); assert.equal(cache.epoch, epoch); assert.equal(cache.get('other').title, 'Keep offline');
  await assert.rejects(cache.pull(request => client.pull(request)));
  assert.deepEqual(cache.list({ includeDeleted: true }), expected); assert.equal(cache.cursor, 5);
});

test('real HTTP restore revokes authentication, preserves cache and outbox, and rejects old-epoch writes after reset', async t => {
  const f = await fixture(t), source = f.makeStore('source.sqlite'), device = source.issueDevice('original-device');
  const live = await f.serve(source), client = httpClient(live.url, device.token), oldEpoch = source.epoch;
  await client.write(command(oldEpoch, 'create-shared', 'shared', 0, 'Snapshot content'));
  const snapshot = join(f.root, 'backup.sqlite');
  backup(source, source.authenticate(device.token), snapshot);
  await client.write(command(oldEpoch, 'old-branch-edit', 'shared', 1, 'Old branch version two'));

  const cachePath = join(f.root, 'cache.json'), queuePath = join(f.root, 'outbox.json');
  const cache = await ServerCache.open({ storage: new AtomicJsonStorage(cachePath) });
  const queue = await OfflineQueue.open({ storage: new AtomicJsonStorage(queuePath) });
  await cache.pull(request => client.pull(request), { limit: 1 });
  const original = command(cache.epoch, 'queued-old-branch', 'shared', 2, 'Unsynced old edit');
  await queue.enqueue(original);
  const cacheBytes = await readFile(cachePath, 'utf8'), queueBytes = await readFile(queuePath, 'utf8');
  const originalCache = cache.list({ includeDeleted: true }), originalQueue = queue.list();

  await new Promise((done, reject) => live.server.close(error => error ? reject(error) : done()));
  const restoredPath = join(f.root, 'restored.sqlite'), outcome = restore(snapshot, restoredPath);
  assert.notEqual(outcome.epoch, oldEpoch);
  const restored = f.makeStore('restored.sqlite'), service = await f.serve(restored);
  client.url = service.url;

  await assert.rejects(cache.pull(request => client.pull(request)), error => error.status === 401 && error.code === 'UNAUTHORIZED');
  assert.equal(await readFile(cachePath, 'utf8'), cacheBytes); assert.equal(await readFile(queuePath, 'utf8'), queueBytes);
  client.token = restored.issueDevice('repaired-device').token;
  await assert.rejects(cache.pull(request => client.pull(request)), error => error.status === 409 && error.code === 'SYNC_RESET_REQUIRED');
  assert.deepEqual(cache.list({ includeDeleted: true }), originalCache); assert.equal(cache.epoch, oldEpoch);
  assert.deepEqual(queue.list(), originalQueue);
  assert.equal(await readFile(cachePath, 'utf8'), cacheBytes); assert.equal(await readFile(queuePath, 'utf8'), queueBytes);

  // Recreate the same numeric version on a different history branch.
  await client.write(command(restored.epoch, 'new-branch-edit', 'shared', 1, 'Restored branch version two'));
  assert.equal(restored.record('shared').version, original.base_version);
  await cache.reset(); await cache.pull(request => client.pull(request), { limit: 1 });
  assert.equal(cache.epoch, restored.epoch); assert.equal(cache.get('shared').title, 'Restored branch version two');
  assert.deepEqual(queue.list()[0].command, original); assert.equal(queue.list()[0].command.epoch, oldEpoch);

  let pushes = 0;
  const push = async body => { pushes++; assert.equal(body.commands[0].epoch, oldEpoch); return client.push(body); };
  const summary = await queue.flush(push);
  assert.equal(summary.failed, 1); assert.equal(queue.list()[0].state, 'failed');
  assert.equal(queue.list()[0].receipt.error, 'SYNC_RESET_REQUIRED');
  await queue.flush(push); assert.equal(pushes, 1);
  await assert.rejects(queue.retry(original.command_id), /EPOCH_REQUIRES_NEW_COMMAND/);
  assert.equal(restored.record('shared').title, 'Restored branch version two');
  assert.equal(restored.record('shared').version, original.base_version);
  const reopenedQueue = await OfflineQueue.open({ storage: new AtomicJsonStorage(queuePath) });
  const reopenedCache = await ServerCache.open({ storage: new AtomicJsonStorage(cachePath) });
  assert.deepEqual(reopenedQueue.list()[0].command, original); assert.equal(reopenedQueue.list()[0].state, 'failed');
  assert.equal(reopenedCache.epoch, restored.epoch); assert.equal(reopenedCache.get('shared').title, 'Restored branch version two');
});
