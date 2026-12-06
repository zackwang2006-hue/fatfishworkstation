import test from 'node:test';
import assert from 'node:assert/strict';
import { createHash, randomUUID } from 'node:crypto';
import {
  copyFileSync, existsSync, mkdirSync, mkdtempSync, readFileSync, readdirSync,
  rmSync, statSync, symlinkSync, writeFileSync
} from 'node:fs';
import { join, resolve, sep, basename } from 'node:path';
import { tmpdir } from 'node:os';
import { PassThrough, Readable } from 'node:stream';
import { setImmediate as turn } from 'node:timers/promises';
import { Store } from '../store.mjs';
import { Attachments, DEFAULT_ATTACHMENT_LIMIT } from '../attachments.mjs';
import { backup, restore } from '../backup.mjs';

const sha256 = bytes => createHash('sha256').update(bytes).digest('hex');
const fault = code => error => error?.code === code;
const from = bytes => Readable.from([bytes]);

function temporary(t, beforeCleanup = () => {}) {
  const directory = mkdtempSync(join(tmpdir(), 'jingjing-attachments-'));
  t.after(() => {
    beforeCleanup();
    const target = resolve(directory), parent = resolve(tmpdir());
    assert.ok(target.startsWith(parent + sep) && basename(target).startsWith('jingjing-attachments-'));
    rmSync(target, { recursive: true, force: true });
  });
  return directory;
}

function setup(t, options = {}) {
  let store;
  const root = temporary(t, () => store?.close());
  store = new Store(join(root, 'data.sqlite'));
  const owner = store.authenticate(store.issueDevice('attachment-owner').token);
  const agent = store.authenticate(store.issueDevice('attachment-agent', 'agent').token);
  const attachments = new Attachments(store, { directory: join(root, 'blobs'), ...options });
  const uploadOptions = (bytes, extra = {}) => ({
    expectedSha256: sha256(bytes), filename: '流水.pdf', mime: 'application/pdf', epoch: store.epoch, ...extra
  });
  return { root, store, owner, agent, attachments, uploadOptions };
}

test('attachments: original binary bytes are content-addressed and agent-readable', async t => {
  const f = setup(t), bytes = Buffer.from([0, 255, 4, 13, 10, 128]);
  assert.equal(f.attachments.maxBytes, 20 * 1024 * 1024);
  assert.equal(DEFAULT_ATTACHMENT_LIMIT, f.attachments.maxBytes);
  const result = await f.attachments.upload(f.owner, from(bytes), f.uploadOptions(bytes));
  assert.equal(result.id, sha256(bytes));
  assert.equal(result.size, bytes.length);
  assert.equal(result.status, 'complete');
  const loaded = f.attachments.get(f.agent, result.id);
  assert.deepEqual(readFileSync(loaded.path), bytes);
  assert.equal(loaded.path, join(f.attachments.directory, 'objects', sha256(bytes)));
  assert.deepEqual(f.attachments.list(f.owner), [result]);
  assert.equal(f.store.list(f.owner).length, 0);
  assert.equal(f.store.pull(f.owner).changes.length, 0);
});

test('attachments: completed metadata and bytes survive reopening the database', async t => {
  const root = temporary(t), database = join(root, 'data.sqlite'), directory = join(root, 'blobs');
  let store = new Store(database), device = store.issueDevice('persistent');
  const bytes = Buffer.from('persistent attachment'), id = sha256(bytes);
  try {
    const attachments = new Attachments(store, { directory });
    await attachments.upload(store.authenticate(device.token), from(bytes), {
      expectedSha256: id, epoch: store.epoch, filename: 'note.txt', mime: 'text/plain'
    });
  } finally { store.close(); }
  store = new Store(database);
  try {
    const attachments = new Attachments(store, { directory });
    assert.deepEqual(readFileSync(attachments.get(store.authenticate(device.token), id).path), bytes);
  } finally { store.close(); }
});

test('attachments: incomplete uploads cannot be read and a real stream interruption can retry completely', async t => {
  const f = setup(t), bytes = Buffer.from('first part then remaining content'), stream = new PassThrough();
  const pending = f.attachments.upload(f.owner, stream, f.uploadOptions(bytes));
  stream.write(bytes.subarray(0, 5));
  await turn();
  assert.equal(f.attachments.list(f.owner)[0].status, 'incomplete');
  assert.throws(() => f.attachments.get(f.owner, sha256(bytes)), fault('ATTACHMENT_INCOMPLETE'));
  const staging = readdirSync(f.attachments.stagingDirectory);
  assert.equal(staging.length, 1);
  assert.equal(statSync(join(f.attachments.stagingDirectory, staging[0])).size, 5);
  stream.destroy(new Error('simulated disconnected socket'));
  await assert.rejects(pending, fault('UPLOAD_INTERRUPTED'));
  assert.deepEqual(readdirSync(f.attachments.stagingDirectory), []);
  assert.deepEqual(readdirSync(f.attachments.objectsDirectory), []);
  const retried = await f.attachments.upload(f.owner, from(bytes), f.uploadOptions(bytes));
  assert.equal(retried.status, 'complete');
  assert.deepEqual(readFileSync(f.attachments.get(f.owner, retried.id).path), bytes);
});

test('attachments: size limit is inclusive and overflow never publishes a file', async t => {
  const f = setup(t, { maxBytes: 8 }), exact = Buffer.alloc(8, 1), large = Buffer.alloc(9, 2);
  assert.equal((await f.attachments.upload(f.owner, from(exact), f.uploadOptions(exact))).size, 8);
  await assert.rejects(f.attachments.upload(f.owner, from(large), f.uploadOptions(large)), fault('ATTACHMENT_TOO_LARGE'));
  assert.equal(f.attachments.list(f.owner).find(row => row.id === sha256(large)).status, 'incomplete');
  assert.equal(existsSync(join(f.attachments.objectsDirectory, sha256(large))), false);
  assert.deepEqual(readdirSync(f.attachments.stagingDirectory), []);
});

test('attachments: checksum mismatch and invalid chunks cannot mark metadata complete', async t => {
  const f = setup(t), expected = Buffer.from('expected'), wrong = Buffer.from('wrong');
  await assert.rejects(f.attachments.upload(f.owner, from(wrong), f.uploadOptions(expected)), fault('ATTACHMENT_CHECKSUM_MISMATCH'));
  await assert.rejects(f.attachments.upload(f.owner, Readable.from(['not binary']), f.uploadOptions(expected)), fault('INVALID_ATTACHMENT_CHUNK'));
  assert.equal(f.attachments.list(f.owner)[0].status, 'incomplete');
  assert.deepEqual(readdirSync(f.attachments.objectsDirectory), []);
  assert.deepEqual(readdirSync(f.attachments.stagingDirectory), []);
  assert.equal((await f.attachments.upload(f.owner, from(expected), f.uploadOptions(expected))).status, 'complete');
});

test('attachments: repeated and concurrent identical content keeps one object and original successful metadata', async t => {
  const f = setup(t), bytes = Buffer.from('same content');
  const [first, second] = await Promise.all([
    f.attachments.upload(f.owner, from(bytes), f.uploadOptions(bytes, { filename: 'first.txt' })),
    f.attachments.upload(f.owner, from(bytes), f.uploadOptions(bytes, { filename: 'second.txt' }))
  ]);
  assert.deepEqual(second, first);
  const third = await f.attachments.upload(f.owner, from(bytes), f.uploadOptions(bytes, { filename: 'third.txt' }));
  assert.deepEqual(third, first);
  assert.deepEqual(readdirSync(f.attachments.objectsDirectory), [sha256(bytes)]);
  assert.deepEqual(readdirSync(f.attachments.stagingDirectory), []);
  assert.equal(f.attachments.list(f.owner).length, 1);
  await assert.rejects(f.attachments.upload(f.owner, from(Buffer.from('tampered')), f.uploadOptions(bytes)), fault('ATTACHMENT_CHECKSUM_MISMATCH'));
  assert.deepEqual(f.attachments.get(f.owner, first.id).metadata, first);
});

test('attachments: commit failure leaves an unreadable orphan that a full retry safely reuses', async t => {
  const f = setup(t), bytes = Buffer.from('fsynced before database commit'), stream = new PassThrough();
  const pending = f.attachments.upload(f.owner, stream, f.uploadOptions(bytes));
  stream.write(bytes);
  await turn();
  f.store.beforeCommit = () => { throw new Error('injected commit failure'); };
  stream.end();
  await assert.rejects(pending, fault('ATTACHMENT_IO_ERROR'));
  f.store.beforeCommit = undefined;
  assert.equal(existsSync(join(f.attachments.objectsDirectory, sha256(bytes))), true);
  assert.throws(() => f.attachments.get(f.owner, sha256(bytes)), fault('ATTACHMENT_INCOMPLETE'));
  assert.deepEqual(readdirSync(f.attachments.stagingDirectory), []);
  assert.equal((await f.attachments.upload(f.owner, from(bytes), f.uploadOptions(bytes))).status, 'complete');
});

test('attachments: client path-like filenames are display-only and invalid hashes never reach the filesystem', async t => {
  const f = setup(t), bytes = Buffer.from('path-safe'), filename = '../../outside/CON:..\\secret.pdf';
  const uploaded = await f.attachments.upload(f.owner, from(bytes), f.uploadOptions(bytes, { filename }));
  assert.equal(uploaded.filename, filename);
  assert.equal(f.attachments.get(f.owner, uploaded.id).path, join(f.attachments.objectsDirectory, sha256(bytes)));
  assert.equal(existsSync(join(f.root, 'outside')), false);
  for (const id of ['../secret', 'C:\\secret', 'a'.repeat(64) + '/x', '%2e%2e', 'A'.repeat(64)]) {
    assert.throws(() => f.attachments.get(f.owner, id), fault('INVALID_ATTACHMENT_ID'));
    await assert.rejects(f.attachments.upload(f.owner, from(bytes), f.uploadOptions(bytes, { expectedSha256: id })), fault('INVALID_ATTACHMENT_ID'));
  }
  await assert.rejects(f.attachments.upload(f.owner, from(bytes), f.uploadOptions(bytes, { filename: 'x\r\nHeader: value' })), fault('INVALID_ATTACHMENT_METADATA'));
  await assert.rejects(f.attachments.upload(f.owner, from(bytes), f.uploadOptions(bytes, { mime: 'text/plain\r\nx' })), fault('INVALID_ATTACHMENT_METADATA'));
});

test('attachments: storage directories cannot redirect writes through a junction', t => {
  const root = temporary(t), store = new Store(':memory:');
  t.after(() => store.close());
  const directory = join(root, 'blobs'), outside = join(root, 'outside');
  mkdirSync(directory); mkdirSync(outside);
  symlinkSync(outside, join(directory, 'objects'), 'junction');
  assert.throws(() => new Attachments(store, { directory }), fault('UNSAFE_ATTACHMENT_PATH'));
  assert.deepEqual(readdirSync(outside), []);
});

test('attachments: owner role and current epoch are required; revoked actors cannot read or finish uploads', async t => {
  const f = setup(t), bytes = Buffer.from('authorized content');
  await assert.rejects(f.attachments.upload(f.agent, from(bytes), f.uploadOptions(bytes)), fault('FORBIDDEN'));
  await assert.rejects(f.attachments.upload(f.owner, from(bytes), f.uploadOptions(bytes, { epoch: null })), fault('EPOCH_REQUIRED'));
  await assert.rejects(f.attachments.upload(f.owner, from(bytes), f.uploadOptions(bytes, { epoch: 'old' })), fault('SYNC_RESET_REQUIRED'));
  assert.deepEqual(f.attachments.list(f.owner), []);
  const stream = new PassThrough(), pending = f.attachments.upload(f.owner, stream, f.uploadOptions(bytes));
  stream.write(bytes); await turn();
  f.store.revoke(f.owner, f.owner.id);
  stream.end();
  await assert.rejects(pending, fault('UNAUTHORIZED'));
  assert.throws(() => f.attachments.list(f.owner), fault('UNAUTHORIZED'));
  assert.throws(() => f.attachments.get(f.owner, sha256(bytes)), fault('UNAUTHORIZED'));
  assert.deepEqual(readdirSync(f.attachments.objectsDirectory), []);
});

test('attachments: epoch is rechecked after streaming before publication', async t => {
  const f = setup(t), bytes = Buffer.from('old branch'), stream = new PassThrough();
  const pending = f.attachments.upload(f.owner, stream, f.uploadOptions(bytes));
  stream.write(bytes); await turn();
  f.store.db.prepare("UPDATE metadata SET value=? WHERE key='epoch'").run(randomUUID());
  stream.end();
  await assert.rejects(pending, fault('SYNC_RESET_REQUIRED'));
  assert.deepEqual(readdirSync(f.attachments.objectsDirectory), []);
  assert.equal(f.attachments.list(f.owner)[0].status, 'incomplete');
});

test('attachments: get detects a missing or corrupted complete object before download', async t => {
  const f = setup(t), bytes = Buffer.from('checksum protected');
  const uploaded = await f.attachments.upload(f.owner, from(bytes), f.uploadOptions(bytes));
  const path = f.attachments.get(f.owner, uploaded.id).path;
  const corrupt = Buffer.from(bytes); corrupt[0] ^= 1; writeFileSync(path, corrupt);
  assert.throws(() => f.attachments.get(f.agent, uploaded.id), fault('ATTACHMENT_INTEGRITY_FAILED'));
  rmSync(path);
  assert.throws(() => f.attachments.get(f.agent, uploaded.id), fault('ATTACHMENT_MISSING'));
  assert.equal((await f.attachments.upload(f.owner, from(bytes), f.uploadOptions(bytes))).status, 'complete');
});

test('attachments: manifest verifies restored metadata and bytes and rejects missing, corrupted or path-injected entries', async t => {
  const f = setup(t), bytes = Buffer.from('restorable file');
  await f.attachments.upload(f.owner, from(bytes), f.uploadOptions(bytes));
  const interrupted = Buffer.from('incomplete file');
  await assert.rejects(f.attachments.upload(f.owner, from(bytes), f.uploadOptions(interrupted)), fault('ATTACHMENT_CHECKSUM_MISMATCH'));
  const manifest = f.attachments.manifest(f.owner);
  assert.equal(manifest.files.length, 1);
  const snapshot = join(f.root, 'backup.sqlite'), database = join(f.root, 'restored.sqlite');
  backup(f.store, f.owner, snapshot); restore(snapshot, database);
  const store = new Store(database);
  try {
    const owner = store.authenticate(store.issueDevice('restored-owner').token);
    const attachments = new Attachments(store, { directory: join(f.root, 'restored-blobs') });
    assert.throws(() => attachments.verifyManifest(owner, manifest), fault('ATTACHMENT_MISSING'));
    for (const file of manifest.files)
      copyFileSync(f.attachments.get(f.owner, file.id).path, join(attachments.objectsDirectory, file.id));
    assert.deepEqual(attachments.verifyManifest(owner, manifest), { status: 'verified', count: 1 });
    assert.equal(attachments.list(owner).filter(row => row.status === 'incomplete').length, 1);
    assert.throws(() => attachments.verifyManifest(owner, { ...manifest, files: [] }), fault('ATTACHMENT_MANIFEST_MISMATCH'));
    const injected = structuredClone(manifest); injected.files[0].relative_path = '../../outside';
    assert.throws(() => attachments.verifyManifest(owner, injected), fault('INVALID_ATTACHMENT_MANIFEST'));
    const altered = structuredClone(manifest); altered.files[0].filename = 'different.pdf';
    assert.throws(() => attachments.verifyManifest(owner, altered), fault('ATTACHMENT_MANIFEST_MISMATCH'));
    const path = attachments.get(owner, sha256(bytes)).path;
    const corrupt = Buffer.from(bytes); corrupt[0] ^= 1; writeFileSync(path, corrupt);
    assert.throws(() => attachments.verifyManifest(owner, manifest), fault('ATTACHMENT_INTEGRITY_FAILED'));
  } finally { store.close(); }
});

test('attachments: zero-byte files are valid and malformed inputs do not create metadata', async t => {
  const f = setup(t), empty = Buffer.alloc(0);
  await assert.rejects(f.attachments.upload(f.owner, from(empty), null), fault('INVALID_ATTACHMENT_OPTIONS'));
  await assert.rejects(f.attachments.upload(f.owner, {}, f.uploadOptions(empty)), fault('INVALID_ATTACHMENT_STREAM'));
  assert.equal(f.attachments.list(f.owner).length, 0);
  const result = await f.attachments.upload(f.owner, from(empty), f.uploadOptions(empty));
  assert.equal(result.size, 0);
  assert.equal(statSync(f.attachments.get(f.owner, result.id).path).size, 0);
});
