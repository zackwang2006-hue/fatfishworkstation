import test from 'node:test';
import assert from 'node:assert/strict';
import { mkdtemp, readFile, writeFile, rm } from 'node:fs/promises';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import { OfflineQueue, AtomicJsonStorage } from './offline-queue.mjs';

const command = (id = '1', extra = {}) => ({ command_id: `cmd-${id}`, entity_id: `item-${id}`, epoch: 'test-epoch', base_version: 0, action: 'create', payload: { title: `Item ${id}` }, ...extra });
const completed = commands => ({ results: commands.map(c => ({ command_id: c.command_id, status: 'completed', record: { id: c.entity_id, version: 1, ...c.payload } })) });
function memoryStorage(initial = null) {
  return { data: structuredClone(initial), failSave: false, async load() { return structuredClone(this.data); }, async save(data) { if (this.failSave) throw Error('DISK_FULL'); this.data = structuredClone(data); } };
}
async function fileFixture(t) {
  const directory = await mkdtemp(join(tmpdir(), 'jingjing-queue-'));
  t.after(() => rm(directory, { recursive: true, force: true }));
  return { directory, path: join(directory, 'queue.json') };
}

test('100 offline commands persist across restart and acknowledge in batches', async t => {
  const { path } = await fileFixture(t);
  let queue = await OfflineQueue.open({ storage: new AtomicJsonStorage(path) });
  for (let i = 0; i < 100; i++) await queue.enqueue(command(i));
  queue = await OfflineQueue.open({ storage: new AtomicJsonStorage(path) });
  const calls = [];
  const summary = await queue.flush(async ({ commands }) => { calls.push(commands.length); return completed(commands); }, { batchSize: 30 });
  assert.deepEqual(calls, [30, 30, 30, 10]);
  assert.equal(summary.acked, 100);
  assert.equal(queue.list().filter(r => r.state === 'acked').length, 100);
  const reloaded = await OfflineQueue.open({ storage: new AtomicJsonStorage(path) });
  let unexpected = 0;
  await reloaded.flush(async () => { unexpected++; });
  assert.equal(unexpected, 0);
});

test('same command is idempotent and same id with changed content is rejected', async () => {
  const queue = await OfflineQueue.open({ storage: memoryStorage() });
  await queue.enqueue(command());
  await queue.enqueue(command());
  assert.equal(queue.list().length, 1);
  await assert.rejects(queue.enqueue(command('1', { payload: { title: 'Different' } })), /IDEMPOTENCY_CONFLICT/);
  const copy = queue.list(); copy[0].command.payload.title = 'mutated';
  assert.equal(queue.list()[0].command.payload.title, 'Item 1');
});

test('network or lost response retains original command id for safe retry', async () => {
  const storage = memoryStorage();
  let queue = await OfflineQueue.open({ storage });
  await queue.enqueue(command());
  const server = new Map();
  const transport = async ({ commands }) => {
    for (const c of commands) if (!server.has(c.command_id)) server.set(c.command_id, { command_id: c.command_id, status: 'completed', record: { id: c.entity_id } });
    throw Error('response lost');
  };
  const summary = await queue.flush(transport);
  assert.equal(summary.retry_pending, 1);
  assert.equal(queue.list()[0].state, 'pending');
  queue = await OfflineQueue.open({ storage });
  await queue.flush(async ({ commands }) => ({ results: commands.map(c => server.get(c.command_id)) }));
  assert.equal(server.size, 1);
  assert.equal(queue.list()[0].attempts, 2);
  assert.equal(queue.list()[0].state, 'acked');
});

test('persisted syncing recovers to pending without discarding payload', async () => {
  const storage = memoryStorage();
  const queue = await OfflineQueue.open({ storage });
  await queue.enqueue(command());
  storage.data.entries[0].state = 'syncing'; storage.data.entries[0].attempts = 1;
  const recovered = await OfflineQueue.open({ storage });
  assert.equal(recovered.list()[0].state, 'pending');
  assert.deepEqual(recovered.list()[0].command, command());
  assert.equal(storage.data.entries[0].last_error.code, 'INTERRUPTED_RETRY_REQUIRED');
});

test('conflicts preserve original command and do not retry automatically', async () => {
  const queue = await OfflineQueue.open({ storage: memoryStorage() });
  await queue.enqueue(command());
  const receipt = { command_id: 'cmd-1', status: 'conflict', record: { id: 'item-1', version: 4, title: 'Other device' }, error: { code: 'VERSION_CONFLICT' } };
  await queue.flush(async () => ({ results: [receipt] }));
  assert.deepEqual(queue.list()[0].command, command());
  assert.deepEqual(queue.list()[0].receipt, receipt);
  await assert.rejects(queue.retry('cmd-1'), /CONFLICT_REQUIRES_NEW_COMMAND/);
  let sent = 0;
  await queue.flush(async () => { sent++; }); assert.equal(sent, 0);
  await queue.enqueue(command('2', { entity_id: 'item-1', base_version: 4, action: 'update' }));
  assert.equal(queue.list().length, 2);
});

test('failed server receipt requires explicit retry', async () => {
  const queue = await OfflineQueue.open({ storage: memoryStorage() }); await queue.enqueue(command());
  await queue.flush(async () => ({ results: [{ command_id: 'cmd-1', status: 'failed', error: { code: 'VALIDATION_ERROR' } }] }));
  assert.equal(queue.list()[0].state, 'failed');
  await queue.retry('cmd-1');
  await queue.flush(async ({ commands }) => completed(commands));
  assert.equal(queue.list()[0].state, 'acked');
});

test('concurrent flush is single flight; enqueue during send is retained for next flush', async () => {
  const queue = await OfflineQueue.open({ storage: memoryStorage() }); await queue.enqueue(command('1'));
  let release, entered;
  const started = new Promise(r => entered = r);
  const waiting = new Promise(r => release = r);
  let calls = 0;
  const transport = async ({ commands }) => { calls++; entered(); await waiting; return completed(commands); };
  const one = queue.flush(transport), two = queue.flush(transport);
  assert.strictEqual(one, two);
  await started; await queue.enqueue(command('2')); release(); await one;
  assert.equal(calls, 1);
  assert.equal(queue.list()[1].state, 'pending');
  await queue.flush(async ({ commands }) => completed(commands));
  assert.equal(queue.list()[1].state, 'acked');
});

test('ack is durable and idempotent, conflicting receipt cannot replace original', async () => {
  const storage = memoryStorage(), queue = await OfflineQueue.open({ storage }); await queue.enqueue(command());
  const receipt = { command_id: 'cmd-1', status: 'completed', record: { version: 1 } };
  await queue.ack(receipt); await queue.ack(receipt);
  await assert.rejects(queue.ack({ ...receipt, record: { version: 2 } }), /ACK_CONFLICT/);
  const reopened = await OfflineQueue.open({ storage }); assert.deepEqual(reopened.list()[0].receipt, receipt);
});

test('malformed partial, duplicate or foreign results retain batch for retry', async () => {
  for (const results of [[], [{ command_id: 'unknown', status: 'completed' }], [{ command_id: 'cmd-1', status: 'completed' }, { command_id: 'cmd-1', status: 'completed' }], [{ command_id: 'cmd-1', status: 'acked' }]]) {
    const queue = await OfflineQueue.open({ storage: memoryStorage() }); await queue.enqueue(command());
    await queue.flush(async () => ({ results }));
    assert.equal(queue.list()[0].state, 'pending');
    assert.equal(queue.list()[0].last_error.code, 'TRANSPORT_OR_PROTOCOL_ERROR');
  }
});

test('storage failure does not publish new in-memory command and queue can recover', async () => {
  const storage = memoryStorage(), queue = await OfflineQueue.open({ storage });
  storage.failSave = true;
  await assert.rejects(queue.enqueue(command()), /DISK_FULL/);
  assert.equal(queue.list().length, 0);
  storage.failSave = false; await queue.enqueue(command()); assert.equal(queue.list().length, 1);
});

test('ack persistence failure leaves recoverable syncing command', async () => {
  const storage = memoryStorage(), queue = await OfflineQueue.open({ storage }); await queue.enqueue(command());
  await assert.rejects(queue.flush(async ({ commands }) => { storage.failSave = true; return completed(commands); }), /DISK_FULL/);
  assert.equal(storage.data.entries[0].state, 'syncing');
  storage.failSave = false;
  const recovered = await OfflineQueue.open({ storage });
  assert.equal(recovered.list()[0].state, 'pending');
  await recovered.flush(async ({ commands }) => completed(commands));
  assert.equal(recovered.list()[0].state, 'acked');
});

test('corrupt committed file is surfaced and never silently reset', async t => {
  const { path } = await fileFixture(t); await writeFile(path, '{broken', 'utf8');
  await assert.rejects(OfflineQueue.open({ storage: new AtomicJsonStorage(path) }));
  assert.equal(await readFile(path, 'utf8'), '{broken');
});

test('invalid commands and invalid persisted states are rejected', async () => {
  const queue = await OfflineQueue.open({ storage: memoryStorage() });
  for (const c of [command('1', { base_version: -1 }), command('1', { payload: {} }), command('1', { payload: { title: 'a', secret: 'bad' } }), command('1', { action: 'drop' })]) await assert.rejects(queue.enqueue(c), /INVALID_COMMAND/);
  const storage = memoryStorage({ schema_version: 1, entries: [{ command: command(), state: 'unknown', attempts: 0 }] });
  await assert.rejects(OfflineQueue.open({ storage }), /INVALID_QUEUE_FILE/);
});

test('batch size cannot exceed the server limit of 100', async () => {
  const queue = await OfflineQueue.open({ storage: memoryStorage() });
  await queue.enqueue(command());
  let calls = 0;
  await assert.rejects(queue.flush(async () => { calls++; }, { batchSize: 101 }), /INVALID_FLUSH_OPTIONS/);
  assert.equal(calls, 0); assert.equal(queue.list()[0].state, 'pending');
});

test('epoch is mandatory and legacy persisted commands are not assigned an invented epoch', async () => {
  const queue = await OfflineQueue.open({ storage: memoryStorage() });
  for (const epoch of [undefined, null, '', 123]) await assert.rejects(queue.enqueue(command('1', { epoch })), /INVALID_COMMAND/);
  const oldCommand = command(); delete oldCommand.epoch;
  await assert.rejects(queue.enqueue(oldCommand), /INVALID_COMMAND/);
  const stored = { schema_version: 1, entries: [{ command: oldCommand, state: 'pending', attempts: 0 }] };
  const storage = memoryStorage(stored);
  await assert.rejects(OfflineQueue.open({ storage }), /INVALID_COMMAND/);
  assert.deepEqual(storage.data, stored);
});

test('creation epoch survives restart and server restore failure requires a newly confirmed command', async t => {
  const { path } = await fileFixture(t);
  let queue = await OfflineQueue.open({ storage: new AtomicJsonStorage(path) });
  const original = command('1', { base_version: 3, action: 'update' });
  await queue.enqueue(original);
  queue = await OfflineQueue.open({ storage: new AtomicJsonStorage(path) });
  let calls = 0;
  const currentEpoch = 'restored-epoch';
  const transport = async ({ commands }) => {
    calls++;
    return { results: commands.map(c => c.epoch === currentEpoch
      ? { command_id: c.command_id, status: 'completed' }
      : { command_id: c.command_id, status: 'failed', error: { code: 'SYNC_RESET_REQUIRED' } }) };
  };
  const summary = await queue.flush(transport);
  assert.equal(summary.failed, 1); assert.deepEqual(queue.list()[0].command, original);
  await queue.flush(transport); assert.equal(calls, 1);
  await assert.rejects(queue.retry('cmd-1'), /EPOCH_REQUIRES_NEW_COMMAND/);
  await assert.rejects(queue.enqueue({ ...original, epoch: currentEpoch }), /IDEMPOTENCY_CONFLICT/);
  await queue.enqueue({ ...original, command_id: 'confirmed-after-reset', epoch: currentEpoch });
  await queue.flush(transport);
  assert.equal(queue.list()[0].state, 'failed'); assert.equal(queue.list()[0].command.epoch, 'test-epoch');
  assert.equal(queue.list()[1].state, 'acked'); assert.equal(queue.list()[1].command.epoch, currentEpoch);
});


test('targeted status reads isolate payloads and failed updates preserve history', async () => {
  const storage=memoryStorage(), queue=await OfflineQueue.open({storage});
  await queue.enqueue(command('history')); await queue.flush(({commands})=>completed(commands));
  const original=queue.get('cmd-history'); const copy=queue.get('cmd-history');
  copy.command.payload.title='outside'; copy.receipt.record.title='outside';
  assert.deepEqual(queue.get('cmd-history'),original);
  assert.equal(queue.state('cmd-history'),'acked'); assert.equal(queue.pendingCount(),0);
  assert.equal(queue.get('missing'),null); assert.equal(queue.state('missing'),null);
  storage.failSave=true; await assert.rejects(queue.enqueue(command('next')),/DISK_FULL/);
  assert.deepEqual(queue.get('cmd-history'),original); assert.equal(queue.get('cmd-next'),null);
  storage.failSave=false; await queue.enqueue(command('next')); assert.equal(queue.pendingCount(),1);
  await queue.flush(({commands})=>completed(commands)); assert.equal(queue.pendingCount(),0);
  const reopened=await OfflineQueue.open({storage}); assert.deepEqual(reopened.list(),queue.list());
});
