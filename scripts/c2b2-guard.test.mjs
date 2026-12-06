import test from 'node:test';
import assert from 'node:assert/strict';
import { randomUUID, createHash } from 'node:crypto';
import { mkdirSync, writeFileSync, symlinkSync, openSync, writeSync, closeSync } from 'node:fs';
import path from 'node:path';
import { createIsolatedRun, assertIsolatedRun, guardedPath, assertLoopbackUrl, workerLaunchSpec, digest, PROJECT_ROOT, RUNS_ROOT, FIXED_WORKER } from './c2b2-guard.mjs';

test('file SHA-256 equals independent digest and large files use bounded reads', () => {
  const run = createIsolatedRun({ runId: `guard-hash-${randomUUID()}` });
  const small = guardedPath(run.root, 'small.bin');
  writeFileSync(small, 'abc');
  assert.equal(digest(small), 'ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad');
  const large = guardedPath(run.root, 'large.bin');
  const expected = createHash('sha256');
  const content = Buffer.alloc(1024 * 1024, 0xa5);
  const tail = Buffer.from('partial-block-end-鲸鲸');
  const fd = openSync(large, 'wx');
  try {
    for (let index = 0; index < 9; index++) { writeSync(fd, content); expected.update(content); }
    writeSync(fd, tail); expected.update(tail);
  } finally { closeSync(fd); }
  const reads = [];
  assert.equal(digest(large, sample => reads.push(sample)), expected.digest('hex'));
  assert.equal(reads.length, 10);
  assert.equal(reads.reduce((sum, sample) => sum + sample.bytesRead, 0), content.length * 9 + tail.length);
  assert(reads.every(sample => sample.bufferBytes === 1024 * 1024 && sample.bytesRead <= sample.bufferBytes));
  assert.equal(reads.at(-1).bytesRead, tail.length);
  // A second small hash also checks no bytes from the previous long file leak in.
  assert.equal(digest(small), 'ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad');
});

test('unique synthetic run identity, traversal and reused directory protection', () => {
  const run = createIsolatedRun({ runId: `guard-test-${randomUUID()}` });
  assert.equal(assertIsolatedRun(run.root).syntheticOnly, true);
  assert.equal(path.dirname(run.root), RUNS_ROOT);
  assert.throws(() => createIsolatedRun({ runId: run.runId }), /EEXIST/);
  for (const value of ['../escape', '..', '.', 'a/b', 'a\\b', '', 'a:b']) assert.throws(() => createIsolatedRun({ runId: value }));
  for (const target of [PROJECT_ROOT, path.join(PROJECT_ROOT, 'foundation/data'), path.join(run.root, 'nested')]) assert.throws(() => assertIsolatedRun(target));
  assert.throws(() => assertIsolatedRun(path.relative(PROJECT_ROOT, run.root)), /absolute/);
  assert.equal(guardedPath(run.root, 'data', 'store.db'), path.join(run.root, 'data', 'store.db'));
  assert.throws(() => guardedPath(run.root, '..', 'neighbor'), /escapes synthetic run/);
  assert.throws(() => guardedPath(run.root, PROJECT_ROOT), /escapes synthetic run/);
});

test('missing marker and false identity never authorize an existing directory', () => {
  const root = path.join(RUNS_ROOT, `guard-unmarked-${randomUUID()}`);
  mkdirSync(root);
  assert.throws(() => assertIsolatedRun(root));
  const marker = path.join(root, '.jingjing-synthetic-run.json');
  writeFileSync(marker, JSON.stringify({ schema: 1, phase: '0.8C2B2', syntheticOnly: true, externalServices: true }));
  assert.throws(() => assertIsolatedRun(root));
  writeFileSync(marker, JSON.stringify({ schema: 1, phase: '0.8C2B2', syntheticOnly: true, externalServices: false,
    root, runId: 'wrong-id', nonce: randomUUID() }));
  assert.throws(() => assertIsolatedRun(root), /identity mismatch/);
});

test('junction or symbolic link cannot redirect run content or root', () => {
  const run = createIsolatedRun({ runId: `guard-link-${randomUUID()}` });
  const target = createIsolatedRun({ runId: `guard-link-target-${randomUUID()}` });
  const link = path.join(run.root, 'redirect');
  symlinkSync(target.root, link, process.platform === 'win32' ? 'junction' : 'dir');
  assert.throws(() => guardedPath(run.root, 'redirect', 'store.db'), /symlink\/junction/);
  const linkedRoot = path.join(RUNS_ROOT, `guard-root-link-${randomUUID()}`);
  symlinkSync(run.root, linkedRoot, process.platform === 'win32' ? 'junction' : 'dir');
  assert.throws(() => assertIsolatedRun(linkedRoot), /symlink\/junction/);
  // Links and synthetic fixtures remain as test evidence; no recursive delete.
});

test('only literal loopback endpoint is eligible; no credentials, remote URL or local files', () => {
  for (const value of ['http://127.0.0.1:12345/', 'http://[::1]:12345/path']) assert.equal(assertLoopbackUrl(value).protocol, 'http:');
  for (const value of ['https://api.openai.com/v1', 'http://localhost:12345/', 'file:///C:/Windows',
    'http://127.0.0.1/', 'http://user:pass@127.0.0.1:12345/', 'http://example.com:12345/', 'http://127.0.0.1.example.com:12345/']) assert.throws(() => assertLoopbackUrl(value));
});

test('worker invocation cannot select executable, shell flags, script or inherited secrets', () => {
  const run = createIsolatedRun({ runId: `guard-launch-${randomUUID()}` });
  const segment = randomUUID();
  const prior = process.env.OPENAI_API_KEY; const priorNode = process.env.NODE_OPTIONS;
  process.env.OPENAI_API_KEY = 'synthetic-test-only'; process.env.NODE_OPTIONS = '--require=unexpected';
  try {
    const spec = workerLaunchSpec({ root: run.root, args: ['--root', run.root, '--segment', segment], executable: 'electron.exe' });
    assert.equal(spec.executable, process.execPath);
    assert.deepEqual(spec.args, ['--max-old-space-size=256', FIXED_WORKER, '--root', run.root, '--segment', segment]);
    assert.equal(spec.options.windowsHide, true); assert.equal(spec.options.shell, false);
    assert.equal(spec.options.cwd, run.root); assert.equal(spec.options.detached, false);
    assert.deepEqual(spec.options.stdio, ['ignore', 'pipe', 'pipe', 'ipc']);
    assert.equal(spec.options.env.OPENAI_API_KEY, undefined); assert.equal(spec.options.env.NODE_OPTIONS, undefined);
    assert.equal(spec.options.env.JINGJING_SYNTHETIC_ONLY, '1');
    for (const args of [[], ['--eval', 'launch()'], ['--root', run.root, '--segment', '../x'],
      ['--root', PROJECT_ROOT, '--segment', segment], ['--root', run.root, '--segment', segment, '--url', 'https://api.openai.com']]) {
      assert.throws(() => workerLaunchSpec({ root: run.root, args }), /only fixed/);
    }
  } finally {
    if (prior === undefined) delete process.env.OPENAI_API_KEY; else process.env.OPENAI_API_KEY = prior;
    if (priorNode === undefined) delete process.env.NODE_OPTIONS; else process.env.NODE_OPTIONS = priorNode;
  }
});
