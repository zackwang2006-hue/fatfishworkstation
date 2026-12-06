/** Shared schedule contract: pure JavaScript, usable in the server and native shells. */
export const DAY_MS = 86400000;
export const TIMEZONE = 'Asia/Shanghai';
export const DEFAULT_EVENT_REMINDERS = Object.freeze([1440, 60]);
export const DEFAULT_DEADLINE_REMINDERS = Object.freeze([4320, 1440]);
export const MAX_QUERY_RANGE_MS = 366 * DAY_MS;
const MAX_TIME = 253402271999999; // End of year 9999 in the supported UTC+08 calendar.
const MAX_REMINDER_MINUTES = 366 * 24 * 60;
const EVENT_KEYS = ['start_at', 'end_at', 'timezone', 'all_day', 'description', 'location', 'source_url', 'completed', 'reminder_minutes', 'checkpoints', 'recurrence', 'exceptions'];
const CHECKPOINT_KEYS = ['id', 'title', 'at', 'kind', 'completed', 'reminder_minutes'];
const EXCEPTION_KEYS = ['occurrence_at', 'cancelled', 'completed', 'start_at', 'end_at'];
const KINDS = new Set(['registration_deadline', 'deadline', 'milestone']);
const own = (value, key) => Object.prototype.hasOwnProperty.call(value, key);

export class EventValidationError extends Error {
  constructor(code, field) { super(code); this.code = code; this.field = field; }
}
const fail = (field, code = 'INVALID_EVENT') => { throw new EventValidationError(code, field); };
const timestamp = value => Number.isSafeInteger(value) && value >= 0 && value <= MAX_TIME;
const midnight = value => (value + 8 * 3600000) % DAY_MS === 0;
function fields(value, keys, field) {
  if (!value || typeof value !== 'object' || Array.isArray(value) ||
      keys.some(key => !own(value, key)) || Object.keys(value).some(key => !keys.includes(key))) fail(field);
}
function text(value, maximum, field, required = false) {
  if (typeof value !== 'string' || value.length > maximum || (required && !value.trim())) fail(field);
}
function reminders(value, field) {
  if (!Array.isArray(value) || value.length > 32 ||
      value.some(minutes => !Number.isSafeInteger(minutes) || minutes < 0 || minutes > MAX_REMINDER_MINUTES) ||
      new Set(value).size !== value.length) fail(field);
  return [...value].sort((a, b) => b - a);
}

/** All fields are explicit. This validator never invents dates or reminder choices. */
export function validateEvent(input) {
  fields(input, EVENT_KEYS, 'event');
  if (input.timezone !== TIMEZONE || typeof input.all_day !== 'boolean' || typeof input.completed !== 'boolean') fail('timezone/flags');
  if (input.start_at !== null && !timestamp(input.start_at)) fail('start_at');
  if (input.end_at !== null && (!timestamp(input.end_at) || input.start_at === null || input.end_at <= input.start_at)) fail('end_at');
  if (input.all_day && (input.start_at === null || !midnight(input.start_at) || (input.end_at !== null && !midnight(input.end_at)))) fail('all_day');
  text(input.description, 20000, 'description'); text(input.location, 500, 'location'); text(input.source_url, 2000, 'source_url');
  if (input.source_url) {
    let url; try { url = new URL(input.source_url); } catch { fail('source_url'); }
    if (!['https:', 'http:'].includes(url.protocol) || url.username || url.password) fail('source_url');
  }
  if (!Array.isArray(input.checkpoints) || input.checkpoints.length > 100 ||
      !Array.isArray(input.exceptions) || input.exceptions.length > 1000) fail('checkpoints/exceptions');
  const checkpointIds = new Set();
  const checkpoints = input.checkpoints.map(point => {
    fields(point, CHECKPOINT_KEYS, 'checkpoint');
    if (typeof point.id !== 'string' || !/^[A-Za-z0-9_-]{1,100}$/.test(point.id) || checkpointIds.has(point.id)) fail('checkpoint.id');
    checkpointIds.add(point.id); text(point.title, 500, 'checkpoint.title', true);
    if (!timestamp(point.at) || !KINDS.has(point.kind) || typeof point.completed !== 'boolean') fail('checkpoint');
    return { id: point.id, title: point.title, at: point.at, kind: point.kind, completed: point.completed, reminder_minutes: reminders(point.reminder_minutes, 'checkpoint.reminder_minutes') };
  });
  if (input.start_at === null && !checkpoints.length) fail('time_required');
  let recurrence = null, period = null;
  if (input.recurrence !== null) {
    fields(input.recurrence, ['frequency', 'interval', 'until'], 'recurrence');
    const rule = input.recurrence;
    if (input.start_at === null || !['daily', 'weekly'].includes(rule.frequency) ||
        !Number.isSafeInteger(rule.interval) || rule.interval < 1 || rule.interval > 365 ||
        (rule.until !== null && (!timestamp(rule.until) || rule.until < input.start_at))) fail('recurrence');
    recurrence = { frequency: rule.frequency, interval: rule.interval, until: rule.until };
    period = DAY_MS * rule.interval * (rule.frequency === 'weekly' ? 7 : 1);
  } else if (input.exceptions.length) fail('exceptions_without_recurrence');
  const duration = input.end_at === null ? null : input.end_at - input.start_at;
  const exceptionTimes = new Set();
  const exceptions = input.exceptions.map(exception => {
    fields(exception, EXCEPTION_KEYS, 'exception');
    if (!timestamp(exception.occurrence_at) || exceptionTimes.has(exception.occurrence_at) ||
        exception.occurrence_at < input.start_at || (exception.occurrence_at - input.start_at) % period !== 0 ||
        (recurrence.until !== null && exception.occurrence_at > recurrence.until) ||
        typeof exception.cancelled !== 'boolean' || typeof exception.completed !== 'boolean' ||
        (exception.start_at !== null && !timestamp(exception.start_at)) ||
        (exception.end_at !== null && !timestamp(exception.end_at))) fail('exception');
    exceptionTimes.add(exception.occurrence_at);
    const start = exception.start_at ?? exception.occurrence_at;
    const end = exception.end_at ?? (duration === null ? null : start + duration);
    if (end !== null && (!timestamp(end) || end <= start)) fail('exception.end_at');
    if (input.all_day && (!midnight(start) || (end !== null && !midnight(end)))) fail('exception.all_day');
    if (checkpoints.some(point => !timestamp(point.at + start - input.start_at))) fail('exception.checkpoints');
    return { occurrence_at: exception.occurrence_at, cancelled: exception.cancelled, completed: exception.completed, start_at: exception.start_at, end_at: exception.end_at };
  }).sort((a, b) => a.occurrence_at - b.occurrence_at);
  return {
    start_at: input.start_at, end_at: input.end_at, timezone: TIMEZONE, all_day: input.all_day,
    description: input.description, location: input.location, source_url: input.source_url,
    completed: input.completed, reminder_minutes: reminders(input.reminder_minutes, 'reminder_minutes'),
    checkpoints, recurrence, exceptions
  };
}

function query(options, defaultLimit) {
  const { from, to, limit = defaultLimit } = options ?? {};
  if (!timestamp(from) || !timestamp(to) || to <= from || to - from > MAX_QUERY_RANGE_MS ||
      !Number.isSafeInteger(limit) || limit < 1 || limit > 50000) fail('query', 'INVALID_EVENT_QUERY');
  return { from, to, limit };
}

function expand(records, { from, to, limit, includeCompleted }) {
  if (!Array.isArray(records) || records.length > 10000) fail('records', 'INVALID_EVENT_QUERY');
  const result = []; let considered = 0;
  for (const record of records) {
    if (record?.deleted || record?.event === undefined) continue;
    if (typeof record.id !== 'string' || typeof record.title !== 'string' || !Number.isSafeInteger(record.version) || record.version < 1) fail('record', 'INVALID_EVENT_RECORD');
    const event = validateEvent(record.event), duration = event.end_at === null ? null : event.end_at - event.start_at;
    function occurrence(anchor, exception = null) {
      if (++considered > 100000) fail('expansion', 'EVENT_EXPANSION_LIMIT');
      if (exception?.cancelled) return;
      const start = exception?.start_at ?? anchor;
      const end = exception?.end_at ?? (duration === null ? null : start + duration);
      const occurrence_at = event.recurrence ? anchor : null;
      const done = event.completed || Boolean(exception?.completed);
      function add(checkpoint = null) {
        const at = checkpoint ? checkpoint.at + (event.recurrence ? start - event.start_at : 0) : start;
        const finish = checkpoint ? null : end;
        const completed = done || Boolean(checkpoint?.completed);
        if (at === null || !timestamp(at) || (completed && !includeCompleted) ||
            !(at < to && (at >= from || (finish !== null && finish > from)))) return;
        if (result.length >= limit) fail('limit', 'EVENT_EXPANSION_LIMIT');
        const checkpoint_id = checkpoint?.id ?? null;
        result.push({
          id: JSON.stringify([record.id, occurrence_at, checkpoint_id]), entity_id: record.id, version: record.version,
          title: checkpoint?.title ?? record.title, event_title: record.title, kind: checkpoint?.kind ?? 'event',
          at, start_at: at, end_at: finish, occurrence_at, checkpoint_id,
          timezone: TIMEZONE, all_day: checkpoint ? false : event.all_day,
          description: event.description, location: event.location, source_url: event.source_url,
          completed, reminder_minutes: [...(checkpoint?.reminder_minutes ?? event.reminder_minutes)]
        });
      }
      if (event.start_at !== null) add();
      for (const checkpoint of event.checkpoints) add(checkpoint);
    }
    if (!event.recurrence) { occurrence(event.start_at); continue; }
    const period = DAY_MS * event.recurrence.interval * (event.recurrence.frequency === 'weekly' ? 7 : 1);
    const offsets = [0, ...event.checkpoints.map(point => point.at - event.start_at)];
    const earliest = Math.min(...offsets), latest = Math.max(duration ?? 0, ...offsets);
    const first = Math.max(0, Math.floor((from - event.start_at - latest) / period) - 1);
    const last = Math.min(
      Math.ceil((to - event.start_at - earliest) / period) + 1,
      event.recurrence.until === null ? Infinity : Math.floor((event.recurrence.until - event.start_at) / period)
    );
    const exceptions = new Map(event.exceptions.map(item => [item.occurrence_at, item]));
    if (last - first > 100000) fail('recurrence', 'EVENT_EXPANSION_LIMIT');
    for (let index = first; index <= last; index++) {
      const anchor = event.start_at + index * period;
      if (!exceptions.has(anchor)) occurrence(anchor);
    }
    // A moved instance may enter this window from an original date far outside it.
    for (const exception of event.exceptions) occurrence(exception.occurrence_at, exception);
  }
  return result.sort((a, b) => a.at - b.at || (a.id < b.id ? -1 : a.id > b.id ? 1 : 0));
}

/** Timeline intervals intersect [from,to); checkpoints are point events. Cancelled instances are omitted. */
export function expandEvents(records, options) {
  const range = query(options, 2000);
  const includeCompleted = options?.includeCompleted ?? true;
  if (typeof includeCompleted !== 'boolean') fail('includeCompleted', 'INVALID_EVENT_QUERY');
  return expand(records, { ...range, includeCompleted });
}

export function reminderKey({ epoch = '', entity_id, occurrence_at, checkpoint_id, minutes, target_at }) {
  return JSON.stringify([epoch, entity_id, occurrence_at, checkpoint_id, minutes, target_at]);
}

/** Rebuild and replace pending alarms after every change. Keep delivered keys separately. */
export function planReminders(records, options) {
  const { from, to, limit } = query(options, 5000), epoch = options?.epoch ?? '';
  if (typeof epoch !== 'string') fail('epoch', 'INVALID_EVENT_QUERY');
  if (!Array.isArray(records) || records.length > 10000) fail('records', 'INVALID_EVENT_QUERY');
  let advance = 0;
  const relevant = records.filter(record => {
    if (record?.deleted || record?.event === undefined) return false;
    const event = validateEvent(record.event);
    if (event.completed) return false;
    const offsets = [...event.reminder_minutes];
    for (const point of event.checkpoints) if (!point.completed) offsets.push(...point.reminder_minutes);
    for (const minutes of offsets) advance = Math.max(advance, minutes * 60000);
    return offsets.length > 0;
  });
  const rows = expand(relevant, {
    from: Math.max(0, from - 9 * 3600000),
    to: Math.min(MAX_TIME, to + advance),
    limit: 50000, includeCompleted: false
  });
  const result = [];
  for (const row of rows) {
    const target_at = row.at + (row.kind === 'event' && row.all_day ? 9 * 3600000 : 0);
    for (const minutes of row.reminder_minutes) {
      const fire_at = target_at - minutes * 60000;
      if (fire_at < from || fire_at >= to) continue;
      if (result.length >= limit) fail('limit', 'EVENT_EXPANSION_LIMIT');
      const alarm = {
        epoch, entity_id: row.entity_id, version: row.version, title: row.title, event_title: row.event_title,
        kind: row.kind, occurrence_at: row.occurrence_at, checkpoint_id: row.checkpoint_id,
        timezone: TIMEZONE, all_day: row.all_day, target_at, fire_at, minutes
      };
      result.push({ id: reminderKey(alarm), ...alarm });
    }
  }
  return result.sort((a, b) => a.fire_at - b.fire_at || (a.id < b.id ? -1 : a.id > b.id ? 1 : 0));
}
