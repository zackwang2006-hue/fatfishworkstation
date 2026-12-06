const permanent = new Set(['MEMORY_HISTORY_CHANGED','MEMORY_DEVICE_CHANGED','INVALID_MEMORY_PAGE','INVALID_MEMORY_STATE','INVALID_MEMORY_ENTITY','INVALID_MEMORY_SOURCE','INVALID_MEMORY_SOURCE_PAGE','INVALID_MEMORY_JOURNAL','INVALID_MEMORY_RECEIPT','AGENT_HISTORY_CHANGED','AGENT_DEVICE_CHANGED','AGENT_IDENTITY_UNAVAILABLE','INVALID_AGENT_STATE','INVALID_AGENT_PAGE','INVALID_AGENT_ENTITY','INVALID_AGENT_SOURCE','INVALID_AGENT_JOURNAL','INVALID_AGENT_RECEIPT','CHAT_HISTORY_CHANGED','CHAT_PROTOCOL_UNSUPPORTED','INVALID_CHAT_PAGE','INVALID_CHAT_RECEIPT','INVALID_CHAT_ENTITY','INVALID_PROVIDER_CATALOG','IMPORT_CREDENTIALS', 'UNAUTHORIZED', 'FORBIDDEN', 'CLIENT_UPGRADE_REQUIRED', 'SERVER_PROTOCOL_UNSUPPORTED', 'RECORD_TYPE_UNSUPPORTED', 'CONTENT_VERSION_UNSUPPORTED', 'SYNC_RESET_REQUIRED', 'INVALID_SERVER_RECORD', 'INVALID_PROPOSAL_PAGE', 'INVALID_PUSH_RESPONSE']);

/** A single network lane. Local writes never await this scheduler. */
export class AutoSync {
  constructor({ sync, enabled = () => true, notify = () => {}, interval = 1500, clock = Date.now }) {
    this.sync = sync; this.enabled = enabled; this.notify = notify; this.interval = interval; this.clock = clock;
    this.running = null; this.timer = null; this.stopped = true; this.again = false;
    this.state = { paused: false, error: null, failures: 0, next_at: null };
  }
  snapshot() { return { ...this.state, running: Boolean(this.running) }; }
  start() { this.stopped = false; this.trigger('startup'); }
  async stop() { this.stopped = true; clearTimeout(this.timer); this.timer = null; await this.running?.catch(() => {}); }
  trigger(reason = 'local') {
    if (reason === 'manual' || reason === 'paired') this.state = { paused: false, error: null, failures: 0, next_at: null };
    if (this.stopped || this.state.paused || !this.enabled()) return;
    if (this.running) { this.again = true; return this.running; }
    if (reason !== 'manual' && reason !== 'paired' && this.state.failures && this.state.next_at > this.clock()) return;
    this.#schedule(reason === 'poll' ? this.interval : 30);
  }
  #schedule(ms) {
    clearTimeout(this.timer); this.state.next_at = this.clock() + ms;
    this.timer = setTimeout(() => { this.timer = null; void this.#run(); }, ms); this.timer.unref?.();
  }
  async #run() {
    if (this.stopped || this.running || this.state.paused || !this.enabled()) return;
    this.state.next_at = null; this.again = false;
    this.running = Promise.resolve().then(this.sync);
    try { await this.running; this.state.error = null; this.state.failures = 0; }
    catch (error) {
      this.state.error = error.code ?? error.message; this.state.failures++;
      this.state.paused = permanent.has(this.state.error) || [401, 403, 426].includes(error.status);
    } finally {
      this.running = null;
      if (!this.stopped && !this.state.paused && this.enabled()) this.#schedule(this.state.failures ? Math.min(60000, 1000 * 2 ** Math.min(6, this.state.failures - 1)) : this.again ? 30 : this.interval);
      this.notify();
    }
  }
}
