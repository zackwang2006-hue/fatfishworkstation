import { planReminders } from './shared.mjs';

/** Recompute short-lived plans from current records; no stale long-running alarm timers. */
export class LocalReminders {
  constructor({ database, snapshot, deliver, notify = () => {}, supported = () => true, clock = () => Date.now(), intervalMs = 15000, catchUpMs = 10 * 60000, maxPerTick = 3 }) {
    Object.assign(this, { database, snapshot, deliver, notify, supported, clock, intervalMs, catchUpMs, maxPerTick });
    this.state = { supported: false, lastChecked: null, lastError: null }; this.running = null; this.timer = null;
    database.recoverReminderClaims();
  }
  status() { return { ...this.state, enabled: this.snapshot().settings.notificationsEnabled, backlog: this.database.pendingReminderCount(), recent: this.database.recentReminders() }; }
  async retry({ key, allowUncertain = false }) { this.database.retryReminder(key, allowUncertain); await this.tick(); }
  start() { this.stopped = false; if (!this.timer) { this.timer = setInterval(() => { void this.tick(); }, this.intervalMs); void this.tick(); } }
  async stop() { this.stopped = true; clearInterval(this.timer); this.timer = null; await this.running; }
  tick() {
    if (this.stopped) return Promise.resolve();
    if (this.running) return this.running;
    this.running = this.#tick().catch(error => { this.state.lastError = error.code ?? 'REMINDER_CHECK_FAILED'; }).finally(() => { this.running = null; this.notify(); });
    return this.running;
  }
  #records(view) { return view.records.filter(row => !['conflict', 'failed'].includes(row.localState) && !row.oldEpoch && !row.awaitingRefresh); }
  async #tick() {
    const now = this.clock(), initial = this.snapshot();
    this.state.supported = this.supported(); this.state.lastChecked = now; this.state.lastError = null;
    const due = initial.settings.notificationsEnabled && this.state.supported && initial.epoch
      ? planReminders(this.#records(initial), { from: Math.max(0, now - this.catchUpMs), to: now + 1, epoch: initial.epoch }) : [];
    for (const alarm of due) this.database.claimReminder(alarm, 'pending');
    let attempted = 0;
    for (const pending of this.database.pendingReminders()) {
      const current = this.snapshot();
      const record = this.#records(current).find(row => row.id === pending.record_id);
      // An edit, completion, deletion or epoch reset while a prior toast was in flight invalidates old plans.
      const alarm = record && current.epoch && planReminders([record], { from: pending.fire_at, to: pending.fire_at + 1, epoch: current.epoch }).find(item => item.id === pending.key);
      if (!alarm) { this.database.finishReminder(pending.key, 'cancelled', 'PLAN_CHANGED'); continue; }
      if (!current.settings.notificationsEnabled || !this.state.supported || attempted >= this.maxPerTick) continue;
      if (!this.database.takeReminder(alarm.id)) continue;
      attempted++;
      try {
        const shown = await this.deliver(alarm);
        const latest = this.snapshot(), row = this.#records(latest).find(item => item.id === alarm.entity_id);
        const stillCurrent = latest.settings.notificationsEnabled && row && planReminders([row], { from: alarm.fire_at, to: alarm.fire_at + 1, epoch: latest.epoch }).some(item => item.id === alarm.id);
        this.database.finishReminder(alarm.id, stillCurrent ? (shown ? 'shown' : 'uncertain') : 'cancelled', stillCurrent ? null : 'PLAN_CHANGED');
      } catch {
        this.database.finishReminder(alarm.id, 'failed', 'NATIVE_NOTIFICATION_FAILED'); this.state.lastError = 'NATIVE_NOTIFICATION_FAILED';
      }
    }
  }
}
