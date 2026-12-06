import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import {
  validateEvent, expandEvents, planReminders, DAY_MS, MAX_QUERY_RANGE_MS,
  DEFAULT_EVENT_REMINDERS, DEFAULT_DEADLINE_REMINDERS
} from '../contracts/event.mjs';
import { event, point, record, time } from './event-support.mjs';

const range = { from: time('2026-12-01T00:00:00'), to: time('2026-12-20T00:00:00'), epoch: 'epoch-one' };
const invalid = value => assert.throws(() => validateEvent(value), { code: 'INVALID_EVENT' });

test('event contract requires explicit times and complete fields without inventing reminders', () => {
  assert.deepEqual(validateEvent(event()), event());
  const missing = event(); delete missing.description; invalid(missing);
  invalid(event({ start_at: null, end_at: null }));
  invalid(event({ start_at: '2026-12-10' }));
  invalid(event({ timezone: 'UTC' }));
  invalid(event({ completed: 1 }));
  invalid(event({ invented: true }));
  invalid(event({ source_url: 'javascript:alert(1)' }));
  invalid(event({ source_url: 'https://user:password@example.com/' }));
  const known = event({ start_at: null, end_at: null, reminder_minutes: [], checkpoints: [point()] });
  assert.equal(validateEvent(known).start_at, null);
  assert.deepEqual(DEFAULT_EVENT_REMINDERS, [1440, 60]);
  assert.deepEqual(DEFAULT_DEADLINE_REMINDERS, [4320, 1440]);
  assert.deepEqual(planReminders([record(event({ reminder_minutes: [] }))], range), []);
});

test('event contract rejects malformed checkpoint, reminder, recurrence and exception data', () => {
  for (const reminders of [[-1], [1.2], [60, 60], [Infinity], [527041]]) invalid(event({ reminder_minutes: reminders }));
  invalid(event({ checkpoints: [point(), point()] }));
  invalid(event({ checkpoints: [point({ kind: 'made_up' })] }));
  invalid(event({ end_at: event().start_at }));
  invalid(event({ recurrence: { frequency: 'monthly', interval: 1, until: null } }));
  invalid(event({ recurrence: { frequency: 'daily', interval: 0, until: null } }));
  invalid(event({ start_at: null, end_at: null, checkpoints: [point()], recurrence: { frequency: 'daily', interval: 1, until: null } }));
  invalid(event({ recurrence: { frequency: 'daily', interval: 1, until: event().start_at - 1 } }));
  const recurrence = { frequency: 'daily', interval: 1, until: null };
  const exception = { occurrence_at: event().start_at + 1, cancelled: false, completed: false, start_at: null, end_at: null };
  invalid(event({ recurrence, exceptions: [exception] }));
  exception.occurrence_at = event().start_at;
  invalid(event({ recurrence, exceptions: [exception, exception] }));
  invalid(event({ exceptions: [exception] }));
  invalid(event({ recurrence, exceptions: [{ ...exception, start_at: time('2026-12-10T15:00:00'), end_at: time('2026-12-10T14:00:00') }] }));
});

test('timeline uses UTC milliseconds, half-open boundaries and overlapping intervals', () => {
  const item = event({ checkpoints: [point({ at: time('2026-12-10T12:00:00') })] });
  const from = time('2026-12-10T10:30:00'), to = time('2026-12-10T12:00:00');
  const timeline = expandEvents([record(item)], { from, to });
  assert.equal(timeline.length, 1); assert.equal(timeline[0].at, time('2026-12-10T10:00:00'));
  assert.equal(timeline[0].timezone, 'Asia/Shanghai');
  const boundary = expandEvents([record(item)], { from: to, to: to + 1 });
  assert.equal(boundary.length, 1); assert.equal(boundary[0].checkpoint_id, 'registration');
  assert.throws(() => expandEvents([record(item)], { ...range, limit: 1 }), { code: 'EVENT_EXPANSION_LIMIT' });
  assert.throws(() => expandEvents([], { from: 0, to: MAX_QUERY_RANGE_MS + 1 }), { code: 'INVALID_EVENT_QUERY' });
});

test('all-day intervals require local midnight and reminders use 09:00 while deadlines keep exact times', () => {
  invalid(event({ all_day: true }));
  const item = event({ start_at: time('2026-12-10T00:00:00'), end_at: time('2026-12-11T00:00:00'), all_day: true,
    checkpoints: [point({ at: time('2026-12-09T17:30:00'), reminder_minutes: [60] })] });
  const timeline = expandEvents([record(item)], range), alarms = planReminders([record(item)], range);
  assert.equal(timeline.find(row => row.kind === 'event').at, time('2026-12-10T00:00:00'));
  const main = alarms.filter(row => row.kind === 'event');
  assert(main.every(row => row.target_at === time('2026-12-10T09:00:00')));
  assert.deepEqual(main.map(row => row.fire_at), [time('2026-12-09T09:00:00'), time('2026-12-10T08:00:00')]);
  assert.equal(alarms.find(row => row.checkpoint_id).fire_at, time('2026-12-09T16:30:00'));
});

test('daily exceptions cancel, complete and move one instance with its duration and checkpoints', () => {
  const start = event().start_at;
  const item = event({ recurrence: { frequency: 'daily', interval: 1, until: start + 4 * DAY_MS }, checkpoints: [point({ at: start - 2 * 3600000, reminder_minutes: [60] })], exceptions: [
    { occurrence_at: start + DAY_MS, cancelled: true, completed: false, start_at: null, end_at: null },
    { occurrence_at: start + 2 * DAY_MS, cancelled: false, completed: true, start_at: null, end_at: null },
    { occurrence_at: start + 3 * DAY_MS, cancelled: false, completed: false, start_at: time('2026-12-17T15:00:00'), end_at: null }
  ] });
  const rows = expandEvents([record(item)], range), alarms = planReminders([record(item)], range);
  assert.equal(rows.filter(row => row.kind === 'event').length, 4);
  assert.equal(rows.some(row => row.occurrence_at === start + DAY_MS), false);
  assert(rows.filter(row => row.occurrence_at === start + 2 * DAY_MS).every(row => row.completed));
  assert.equal(alarms.some(row => row.occurrence_at === start + 2 * DAY_MS), false);
  const moved = rows.find(row => row.kind === 'event' && row.occurrence_at === start + 3 * DAY_MS);
  assert.equal(moved.at, time('2026-12-17T15:00:00')); assert.equal(moved.end_at, time('2026-12-17T16:00:00'));
  assert.equal(rows.find(row => row.checkpoint_id && row.occurrence_at === moved.occurrence_at).at, time('2026-12-17T13:00:00'));
  assert(rows.some(row => row.occurrence_at === start + 4 * DAY_MS));
});

test('weekly interval and inclusive until preserve original anchor across year boundaries', () => {
  const start = time('2026-12-20T19:00:00'), until = start + 28 * DAY_MS;
  const item = event({ start_at: start, end_at: start + 3600000, recurrence: { frequency: 'weekly', interval: 2, until } });
  const rows = expandEvents([record(item)], { from: start, to: until + 10 * DAY_MS });
  assert.deepEqual(rows.map(row => row.occurrence_at), [start, start + 14 * DAY_MS, until]);
  assert.deepEqual(rows.map(row => row.at), rows.map(row => row.occurrence_at));
});

test('exceptions moved into a query are found even when their original anchor is outside the window', () => {
  const start = time('2026-01-01T10:00:00'), moved = time('2026-12-10T10:00:00');
  const item = event({ start_at: start, end_at: start + 3600000, recurrence: { frequency: 'daily', interval: 1, until: start },
    exceptions: [{ occurrence_at: start, cancelled: false, completed: false, start_at: moved, end_at: null }] });
  assert.equal(expandEvents([record(item)], range)[0].at, moved);
  assert.equal(planReminders([record(item)], range).length, 2);
});

test('reminder plans replace changed targets, suppress completed/deleted items and retain delivered keys on title edits', () => {
  const initial = record(event({ checkpoints: [point()] }));
  const before = planReminders([initial], range);
  const retitled = planReminders([{ ...initial, version: 2, title: '新标题' }], range);
  assert.deepEqual(retitled.map(row => row.id), before.map(row => row.id));
  assert(retitled.every(row => row.version === 2));
  const moved = record(event({ start_at: event().start_at + DAY_MS, end_at: event().end_at + DAY_MS }));
  assert(planReminders([moved], range).every(row => !before.some(old => old.id === row.id)));
  assert.deepEqual(planReminders([{ ...initial, deleted: true }], range), []);
  assert.deepEqual(planReminders([record(event({ completed: true, checkpoints: [point()] }))], range), []);
  assert(planReminders([record(event({ checkpoints: [point({ completed: true })] }))], range).every(row => row.checkpoint_id === null));
  const exact = before[0].fire_at;
  assert.equal(planReminders([initial], { from: exact, to: exact + 1 }).length, 1);
  assert.equal(planReminders([initial], { from: exact - 1, to: exact }).length, 0);
});

const fixtures = JSON.parse(readFileSync(new URL('../contracts/event-fixtures.json', import.meta.url), 'utf8'));
for (const item of fixtures.cases) test('cross-platform schedule fixture: ' + item.name, () => {
  assert.deepEqual(expandEvents(item.records, item.query), item.expected.timeline);
  assert.deepEqual(planReminders(item.records, item.query), item.expected.reminders);
});
