export const time = value => Date.parse(value + '+08:00');
export function event(overrides = {}) {
  return {
    start_at: time('2026-12-10T10:00:00'), end_at: time('2026-12-10T11:00:00'),
    timezone: 'Asia/Shanghai', all_day: false, description: '活动说明', location: '图书馆',
    source_url: 'https://example.com/activity', completed: false, reminder_minutes: [1440, 60],
    checkpoints: [], recurrence: null, exceptions: [], ...overrides
  };
}
export function point(overrides = {}) {
  return { id: 'registration', title: '报名截止', at: time('2026-12-07T18:00:00'),
    kind: 'registration_deadline', completed: false, reminder_minutes: [4320, 1440], ...overrides };
}
export const record = (data, extra = {}) => ({ id: 'activity', version: 1, title: '活动', deleted: false, updated_at: 1, event: data, ...extra });
