import test from 'node:test';
import assert from 'node:assert/strict';
import { createHash } from 'node:crypto';
import { once } from 'node:events';
import {
  copyFileSync, existsSync, mkdirSync, mkdtempSync, rmSync, rmdirSync, symlinkSync
} from 'node:fs';
import { basename, join, resolve, sep } from 'node:path';
import { tmpdir } from 'node:os';
import { Readable } from 'node:stream';
import { spawnSync } from 'node:child_process';
import { Store } from '../store.mjs';
import { Attachments } from '../attachments.mjs';
import { backupBundle, restoreBundle } from '../bundle.mjs';
import { backup, restore, prepareRestoredDatabase } from '../backup.mjs';
import { JobQueue } from '../jobs.mjs';
import { createServer } from '../server.mjs';

const digest = bytes => createHash('sha256').update(bytes).digest('hex');
function fixture(t) {
  const root = mkdtempSync(join(tmpdir(), 'jingjing-integration-review-'));
  const stores = [], servers = [];
  t.after(async () => {
    for (const server of servers) await new Promise(resolve => server.close(resolve));
    for (const store of stores.reverse()) store.close();
    const target = resolve(root), parent = resolve(tmpdir());
    assert.ok(target.startsWith(parent + sep) && basename(target).startsWith('jingjing-integration-review-'));
    rmSync(target, { recursive: true, force: true });
  });
  function open(path = join(root, 'live.sqlite'), options) {
    const store = new Store(path, options); stores.push(store); return store;
  }
  const store = open(), actor = store.authenticate(store.issueDevice('review-owner').token);
  const files = new Attachments(store, { directory: join(root, 'live-attachments') });
  return { root, store, actor, files, open, servers };
}

test('integration review: bundle object ancestors cannot redirect restore outside the package', async t => {
  const f = fixture(t), bytes = Buffer.from('controlled bundle object'), id = digest(bytes);
  await f.files.upload(f.actor, Readable.from([bytes]), {
    expectedSha256: id, filename: 'test.bin', epoch: f.store.epoch
  });
  const bundle = join(f.root, 'bundle'); backupBundle(f.store, f.actor, f.files, bundle);
  const objects = join(bundle, 'attachments', 'objects'), outside = join(f.root, 'outside-package');
  mkdirSync(outside); copyFileSync(join(objects, id), join(outside, id));
  rmSync(join(objects, id)); rmdirSync(objects);
  symlinkSync(outside, objects, 'junction');
  assert.throws(() => restoreBundle(bundle, join(f.root, 'restored')), { code: 'UNSAFE_BACKUP_PATH' });
});

test('integration review: restore identity reset and job quarantine commit or roll back together', t => {
  const f = fixture(t), queue = new JobQueue(f.store);
  const job = queue.enqueue(f.actor, { epoch: f.store.epoch, dedupe_key: 'old-reminder', kind: 'reminder.test' });
  const proposal = f.store.propose(f.actor, {
    epoch: f.store.epoch, request_id: 'old-proposal',
    mutations: [{ entity_id: 'record', base_version: 0, action: 'create', payload: { title: 'pending' } }]
  });
  const epoch = f.store.epoch;
  f.store.db.exec(`CREATE TRIGGER fail_job_restore BEFORE UPDATE ON jobs
    BEGIN SELECT RAISE(ABORT, 'injected job quarantine failure'); END;`);
  assert.throws(() => prepareRestoredDatabase(f.store), /injected job quarantine failure/);
  assert.equal(f.store.epoch, epoch, 'failed quarantine must not commit the new epoch');
  assert.equal(queue.get(f.actor, job.id).status, 'pending');
  assert.equal(f.store.proposals(f.actor).find(row => row.id === proposal.id).status, 'pending');
});

test('integration review: restored pending and leased jobs remain quarantined while completed jobs stay completed', t => {
  const f = fixture(t), queue = new JobQueue(f.store);
  const enqueue = (key, extra = {}) => queue.enqueue(f.actor, {
    epoch: f.store.epoch, dedupe_key: key, kind: 'reminder.test', ...extra
  });
  const completed = enqueue('completed'), completedLease = queue.claim();
  queue.finish(completedLease.id, completedLease.lease_token, { result: { sent: true } });
  const running = enqueue('running'), runningLease = queue.claim();
  const pending = enqueue('future', { run_at: Date.now() + 60_000 });
  const bundle = join(f.root, 'bundle'); backupBundle(f.store, f.actor, f.files, bundle);
  const restored = restoreBundle(bundle, join(f.root, 'restored'));
  const database = f.open(restored.database), restoredQueue = new JobQueue(database);
  const owner = database.authenticate(database.issueDevice('new-owner').token);
  assert.equal(restoredQueue.claim(), null);
  for (const job of [running, pending]) {
    const row = restoredQueue.get(owner, job.id);
    assert.equal(row.status, 'failed'); assert.equal(row.last_error, 'RESTORE_REVIEW_REQUIRED');
  }
  assert.equal(restoredQueue.get(owner, completed.id).status, 'completed');
  assert.throws(() => restoredQueue.finish(running.id, runningLease.lease_token), { code: 'STALE_LEASE' });
});

test('integration review: failed database-only restore retains a marker and cannot start the service', t => {
  const f = fixture(t), queue = new JobQueue(f.store);
  queue.enqueue(f.actor, { epoch: f.store.epoch, dedupe_key: 'reminder', kind: 'reminder.test' });
  f.store.db.exec(`CREATE TRIGGER fail_restore BEFORE UPDATE ON jobs
    BEGIN SELECT RAISE(ABORT, 'injected restore failure'); END;`);
  const source = join(f.root, 'backup.sqlite'), target = join(f.root, 'failed-restore.sqlite');
  backup(f.store, f.actor, source);
  assert.throws(() => restore(source, target), /injected restore failure/);
  assert.equal(existsSync(target + '.restore-incomplete'), true);
  const child = spawnSync(process.execPath, [resolve('server.mjs')], {
    env: { ...process.env, JINGJING_DB: target }, encoding: 'utf8', windowsHide: true, timeout: 5000
  });
  assert.notEqual(child.status, 0);
  assert.match(child.stderr, /RESTORE_INCOMPLETE/);
});

test('integration review: two workers share one lease and an expired worker cannot commit over its successor', t => {
  const f = fixture(t); let now = 100;
  f.store.clock = () => now;
  const first = new JobQueue(f.store), otherStore = f.open(f.store.path, { clock: () => now });
  const second = new JobQueue(otherStore);
  const job = first.enqueue(f.actor, { epoch: f.store.epoch, dedupe_key: 'shared', kind: 'test.shared' });
  const lease = first.claim({ lease_ms: 10 }); assert.equal(lease.id, job.id);
  assert.equal(second.claim(), null);
  now = 110; const successor = second.claim({ lease_ms: 10 });
  assert.equal(successor.attempts, 2); assert.notEqual(successor.lease_token, lease.lease_token);
  assert.throws(() => first.finish(lease.id, lease.lease_token), { code: 'STALE_LEASE' });
  assert.equal(second.finish(successor.id, successor.lease_token).status, 'completed');
});

test('integration review: chunked HTTP overflow responds safely and attachment routes do not expose paths or secrets', async t => {
  const f = fixture(t), logs = [], device = f.store.issueDevice('http-client');
  const files = new Attachments(f.store, { directory: f.files.directory, maxBytes: 8 });
  const server = createServer(f.store, { attachments: files, logger: entry => logs.push(entry) });
  f.servers.push(server); server.listen(0, '127.0.0.1'); await once(server, 'listening');
  const origin = `http://127.0.0.1:${server.address().port}`, bytes = Buffer.from('secret!!');
  const filename = 'private-note.html', id = digest(bytes);
  const endpoint = `/v1/attachments/${id}?filename=${filename}&epoch=${f.store.epoch}`;
  const put = body => fetch(origin + endpoint, {
    method: 'PUT', headers: { 'X-Jingjing-Protocol': '4', Authorization: `Bearer ${device.token}`, 'Content-Type': 'text/html' },
    body: Readable.from([body]), duplex: 'half'
  });
  const overflow = await put(Buffer.alloc(9)); assert.equal(overflow.status, 413);
  assert.equal((await overflow.json()).error, 'ATTACHMENT_TOO_LARGE');
  const uploaded = await put(bytes); assert.equal(uploaded.status, 200);
  assert.equal((await uploaded.json()).id, id);
  const headers = { 'X-Jingjing-Protocol': '4', Authorization: `Bearer ${device.token}` };
  const list = await fetch(origin + '/v1/attachments', { headers });
  const listing = await list.text(); assert.equal(listing.includes(f.root), false);
  assert.equal(listing.includes('objects'), false); assert.equal(listing.includes(device.token), false);
  const download = await fetch(origin + `/v1/attachments/${id}/content`, { headers });
  assert.equal(download.status, 200);
  assert.match(download.headers.get('content-disposition'), /^attachment;/);
  assert.equal(download.headers.get('content-security-policy'), "default-src 'none'; sandbox");
  assert.deepEqual(Buffer.from(await download.arrayBuffer()), bytes);
  const encodedLogs = JSON.stringify(logs);
  for (const secret of [device.token, filename, f.root, id, bytes.toString()])
    assert.equal(encodedLogs.includes(secret), false);
});
