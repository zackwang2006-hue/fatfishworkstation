import test from 'node:test';
import assert from 'node:assert/strict';
import { mkdir, mkdtemp, rm } from 'node:fs/promises';
import { join, resolve, sep } from 'node:path';
import { fileURLToPath } from 'node:url';
import { LocalDatabase } from '../local-database.mjs';
import { LocalReminders } from '../reminders.mjs';
import { planReminders } from '../shared.mjs';

const root = fileURLToPath(new URL('../.test-data/', import.meta.url));
const now = Date.parse('2026-12-01T10:00:00+08:00');
function record(id, at = now) { return { id, title: id, version: 1, deleted: false, updated_at: now, localState: 'synced', event: { start_at: at, end_at: null, timezone: 'Asia/Shanghai', all_day: false, description: '', location: '', source_url: '', completed: false, reminder_minutes: [0], checkpoints: [], recurrence: null, exceptions: [] } }; }
async function fixture(t, records = [record('one')]) {
  await mkdir(root, { recursive: true }); const path = await mkdtemp(join(root, 'reminders-'));
  const db = await LocalDatabase.open({ directory: path });
  t.after(async () => { db.close(); assert.ok(resolve(path).startsWith(resolve(root) + sep)); await rm(path, { recursive: true, force: true }); });
  const view = { epoch: 'one-epoch', settings: { notificationsEnabled: true }, records }, delivered = [];
  const options = { database: db, snapshot: () => view, clock: () => now, deliver: async alarm => { delivered.push(alarm.id); return true; } };
  return { db, path, view, delivered, options };
}

test('four simultaneous alarms defer overflow and each is attempted once across ticks and restart', async t => {
  const f = await fixture(t, ['a', 'b', 'c', 'd'].map(id => record(id))), reminders = new LocalReminders(f.options);
  await reminders.tick(); assert.equal(f.delivered.length, 3); assert.equal(reminders.status().backlog, 1);
  f.db.close(); const database = await LocalDatabase.open({ directory: f.path });
  try {
  const reopened = new LocalReminders({ ...f.options, database, clock: () => now + 20 * 60000 }); await reopened.tick();
  assert.equal(f.delivered.length, 4); assert.equal(reopened.status().backlog, 0); await reopened.tick();
  assert.equal(new Set(f.delivered).size, 4); assert.ok(database.recentReminders().every(row => row.status === 'shown'));
  } finally { database.close(); }
});

test('pending reminders are cancelled after reschedule, completion, deletion and epoch reset', async t => {
  const f = await fixture(t, ['changed', 'done', 'deleted', 'epoch'].map(id => record(id)));
  for (const alarm of planReminders(f.view.records, { from: now, to: now + 1, epoch: f.view.epoch })) f.db.claimReminder(alarm, 'pending');
  f.view.records[0].event.start_at += 3600000; f.view.records[1].event.completed = true; f.view.records[2].deleted = true; f.view.epoch = 'new-epoch';
  const reminders = new LocalReminders({ ...f.options, supported: () => false }); await reminders.tick();
  assert.equal(f.delivered.length, 0); assert.equal(reminders.status().backlog, 0); assert.ok(f.db.recentReminders().every(row => row.status === 'cancelled'));
});

test('unsupported and opted-out environments do not claim delivery; old missed alarms are bounded', async t => {
  const f = await fixture(t, [record('old', now - 11 * 60000), record('recent')]);
  const unsupported = new LocalReminders({ ...f.options, supported: () => false }); await unsupported.tick(); assert.equal(f.db.recentReminders().length, 0);
  f.view.settings.notificationsEnabled = false; const enabled = new LocalReminders(f.options); await enabled.tick(); assert.equal(f.delivered.length, 0);
  f.view.settings.notificationsEnabled = true; await enabled.tick(); assert.equal(f.delivered.length, 1); assert.equal(f.db.recentReminders()[0].record_id, 'recent');
});

test('known native failure and crash uncertainty require explicit retry with distinct confirmation', async t => {
  const f = await fixture(t), failure = new LocalReminders({ ...f.options, deliver: async () => { throw Error('native failed'); } });
  await failure.tick(); const key = f.db.recentReminders()[0].key; assert.equal(f.db.recentReminders()[0].status, 'failed');
  const retry = new LocalReminders(f.options); await retry.tick(); assert.equal(f.delivered.length, 0); await retry.retry({ key }); assert.equal(f.delivered.length, 1);
  f.db.finishReminder(key, 'sending'); const recovered = new LocalReminders(f.options); assert.equal(f.db.recentReminders()[0].status, 'uncertain');
  await assert.rejects(recovered.retry({ key }), /REMINDER_RETRY_CONFIRM_REQUIRED/); await recovered.tick(); assert.equal(f.delivered.length, 1);
  await recovered.retry({ key, allowUncertain: true }); assert.equal(f.delivered.length, 2);
});

test('single-flight in-progress delivery checks current schedule before recording shown', async t => {
  const f = await fixture(t); let release, begin;
  const started = new Promise(resolve => { begin = resolve; });
  const reminders = new LocalReminders({ ...f.options, deliver: async () => { begin(); return new Promise(resolve => { release = resolve; }); } });
  const first = reminders.tick(); assert.equal(reminders.tick(), first); await started;
  f.view.records[0].event.completed = true; release(true); await first;
  assert.equal(f.db.recentReminders()[0].status, 'cancelled'); await reminders.tick(); assert.equal(f.db.recentReminders().length, 1);
});

test('all-day event uses Shanghai 09:00 and title edits do not resend an already shown reminder', async t => {
  const f = await fixture(t); f.view.records[0].event.start_at = Date.parse('2026-12-01T00:00:00+08:00'); f.view.records[0].event.all_day = true;
  const reminders = new LocalReminders({ ...f.options, clock: () => now - 3600000 }); await reminders.tick(); assert.equal(f.delivered.length, 1);
  f.view.records[0].title = 'renamed'; f.view.records[0].version++; await reminders.tick(); assert.equal(f.delivered.length, 1);
});
