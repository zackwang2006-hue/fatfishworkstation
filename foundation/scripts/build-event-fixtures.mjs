import { writeFileSync } from 'node:fs';
import { fileURLToPath } from 'node:url';
import { validateEvent, expandEvents, planReminders } from '../contracts/event.mjs';

const time = value => Date.parse(value + '+08:00');
const event = overrides => validateEvent({
  start_at: time('2026-12-10T10:00:00'), end_at: time('2026-12-10T11:00:00'),
  timezone: 'Asia/Shanghai', all_day: false, description: '公开测试活动', location: '测试地点',
  source_url: 'https://example.com/event', completed: false, reminder_minutes: [1440, 60],
  checkpoints: [], recurrence: null, exceptions: [], ...overrides
});
const point = (id, at, kind = 'deadline', reminders = [4320, 1440]) => ({
  id, title: id, at: time(at), kind, completed: false, reminder_minutes: reminders
});
const record = (id, data, extra = {}) => ({ id, version: 3, title: id, deleted: false, updated_at: time('2026-12-01T00:00:00'), event: data, ...extra });
const cases = [
  { name: 'timed_activity_and_deadlines', records: [record('activity', event({ checkpoints: [
    point('register', '2026-12-07T18:00:00', 'registration_deadline'),
    point('prepare', '2026-12-09T10:00:00', 'milestone', [60]),
    point('submit', '2026-12-12T23:59:00')
  ] }))], from: '2026-12-01T00:00:00', to: '2026-12-20T00:00:00' },
  { name: 'all_day_0900_anchor_checkpoint_exact', records: [record('all-day', event({
    start_at: time('2026-12-15T00:00:00'), end_at: time('2026-12-16T00:00:00'), all_day: true,
    checkpoints: [point('exact-deadline', '2026-12-14T17:30:00')]
  }))], from: '2026-12-10T00:00:00', to: '2026-12-17T00:00:00' },
  { name: 'daily_cancel_complete_reschedule_until_inclusive', records: [record('daily', event({
    recurrence: { frequency: 'daily', interval: 1, until: time('2026-12-14T10:00:00') },
    checkpoints: [point('relative-register', '2026-12-09T18:00:00', 'registration_deadline', [60])],
    exceptions: [
      { occurrence_at: time('2026-12-11T10:00:00'), cancelled: true, completed: false, start_at: null, end_at: null },
      { occurrence_at: time('2026-12-12T10:00:00'), cancelled: false, completed: true, start_at: null, end_at: null },
      { occurrence_at: time('2026-12-13T10:00:00'), cancelled: false, completed: false, start_at: time('2026-12-16T15:00:00'), end_at: null }
    ]
  }))], from: '2026-12-08T00:00:00', to: '2026-12-18T00:00:00' },
  { name: 'weekly_interval_two_until_inclusive', records: [record('weekly', event({
    start_at: time('2026-12-02T20:00:00'), end_at: time('2026-12-02T21:30:00'),
    recurrence: { frequency: 'weekly', interval: 2, until: time('2026-12-30T20:00:00') },
    checkpoints: [point('relative-deadline', '2026-12-01T20:00:00')]
  }))], from: '2026-12-01T00:00:00', to: '2027-01-10T00:00:00' },
  { name: 'unknown_activity_time_checkpoint_only', records: [record('deadline-only', event({
    start_at: null, end_at: null, reminder_minutes: [], checkpoints: [point('known-deadline', '2026-12-06T23:59:00')]
  }))], from: '2026-12-01T00:00:00', to: '2026-12-08T00:00:00' },
  { name: 'completed_and_deleted_have_no_reminders', records: [
    record('completed', event({ completed: true })), record('deleted', event({}), { deleted: true })
  ], from: '2026-12-08T00:00:00', to: '2026-12-12T00:00:00' },
  { name: 'exception_moves_into_window_from_old_anchor', records: [record('moved', event({
    start_at: time('2026-12-01T10:00:00'), end_at: time('2026-12-01T11:00:00'),
    recurrence: { frequency: 'daily', interval: 1, until: time('2026-12-02T10:00:00') },
    exceptions: [{ occurrence_at: time('2026-12-01T10:00:00'), cancelled: false, completed: false, start_at: time('2026-12-20T15:00:00'), end_at: null }]
  }))], from: '2026-12-19T00:00:00', to: '2026-12-22T00:00:00' }
];
const document = {
  schema: 1, timezone: 'Asia/Shanghai', calendar: 'fixed UTC+08:00',
  notes: 'Timeline intersections and reminder fire times use half-open [from,to). All-day main reminders anchor at 09:00; checkpoint times remain exact. Completed checkpoint flags apply to the series.',
  cases: cases.map(({ name, records, from, to }) => {
    const query = { from: time(from), to: time(to), epoch: 'fixture-epoch' };
    return { name, records, query, expected: { timeline: expandEvents(records, query), reminders: planReminders(records, query) } };
  })
};
writeFileSync(fileURLToPath(new URL('../contracts/event-fixtures.json', import.meta.url)), JSON.stringify(document, null, 2) + '\n');
console.log(`Generated ${cases.length} cross-platform schedule fixtures.`);
