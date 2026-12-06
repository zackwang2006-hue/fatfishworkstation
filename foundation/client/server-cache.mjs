import { validateRecord } from '../contracts/record.mjs';

const clone = value => structuredClone(value);
const integer = value => Number.isSafeInteger(value) && value >= 0;
const nonempty = value => typeof value === 'string' && value.length > 0;
const canonical = value => {
  if (Array.isArray(value)) return '[' + value.map(canonical).join(',') + ']';
  if (value && typeof value === 'object') return '{' + Object.keys(value).sort().map(key => JSON.stringify(key) + ':' + canonical(value[key])).join(',') + '}';
  return JSON.stringify(value);
};
function fail(code) { const error = new Error(code); error.code = code; throw error; }
function record(value) {
  return validateRecord(value);
}
function validatePage(page) {
  if (!page || !nonempty(page.epoch) || !integer(page.cursor) || typeof page.has_more !== 'boolean' || !Array.isArray(page.changes)) fail('INVALID_PULL_PAGE');
  let previous = 0;
  for (const change of page.changes) {
    if (!change || !integer(change.cursor) || change.cursor <= previous || !nonempty(change.command_id)) fail('INVALID_PULL_PAGE');
    record(change.record); previous = change.cursor;
  }
  if (page.changes.length ? page.cursor !== previous : page.has_more) fail('INVALID_PULL_PAGE');
}
function empty() { return { schema_version: 1, epoch: null, cursor: 0, records: [] }; }
function validateDocument(document) {
  if (!document || document.schema_version !== 1 || !integer(document.cursor) ||
      !(document.epoch === null || nonempty(document.epoch)) || !Array.isArray(document.records)) fail('INVALID_CACHE_FILE');
  if (document.epoch === null && (document.cursor !== 0 || document.records.length)) fail('INVALID_CACHE_FILE');
  const ids = new Set();
  for (const value of document.records) {
    const row = record(value);
    if (ids.has(row.id)) fail('INVALID_CACHE_FILE');
    ids.add(row.id);
  }
}

/** Server state only. Use separate storage from OfflineQueue; local edits belong in a UI overlay. */
export class ServerCache {
  #storage; #document; #lookupDocument; #byId; #serial = Promise.resolve(); #pull; #generation = 0;
  constructor(storage, document) { this.#storage = storage; this.#document = document; }
  static async open({ storage }) {
    if (typeof storage?.load !== 'function' || typeof storage?.save !== 'function') fail('INVALID_STORAGE');
    const document = (await storage.load()) ?? empty();
    validateDocument(document);
    return new ServerCache(storage, clone(document));
  }
  get cursor() { return this.#document.cursor; }
  get epoch() { return this.#document.epoch; }
  list({ includeDeleted = false, types, ids } = {}) {
    return clone(this.#document.records.filter(row => (includeDeleted || !row.deleted) && (!ids || ids.has(row.id)) && (!types || types.includes(row.type ?? (row.event ? "event" : "basic")))));
  }
  queryIds(predicate) { return this.#document.records.filter(predicate).map(({id,updated_at})=>({id,updated_at})); }
  aggregate(reducer,initial) { return clone(this.#document.records.reduce(reducer,initial)); }
  count() { return this.#document.records.reduce((n,r)=>n+Number(!r.deleted),0); }
  summaries(types,ids) { return this.#document.records.filter(r => (!types||types.includes(r.type))&&(!ids||ids.has(r.id))).map(({id,title,type,deleted,version,updated_at})=>({id,title,type,deleted,version,updated_at})); }
  get(id) { if(this.#lookupDocument!==this.#document){this.#byId=new Map(this.#document.records.map(row=>[row.id,row]));this.#lookupDocument=this.#document;}return clone(this.#byId.get(id) ?? null); }
  #serialize(operation) {
    const run = this.#serial.then(operation);
    this.#serial = run.catch(() => {});
    return run;
  }
  /** Explicitly clear server cache after a restore; never touches the command queue. */
  reset() {
    return this.#serialize(async () => {
      const next = empty();
      await this.#storage.save(next);
      this.#document = next; this.#generation++;
    });
  }
  applyPage(page, { fromCursor = this.cursor } = {}) {
    return this.#applyPage(clone(page), fromCursor, this.#generation);
  }
  /** Materialize all fixed batch-result pages atomically, without advancing pull history. */
  applyRecords(records, { epoch } = {}) {
    const incoming = clone(records), generation = this.#generation;
    return this.#serialize(async () => {
      if (!Array.isArray(incoming) || !nonempty(epoch)) fail('INVALID_PULL_PAGE');
      if (generation !== this.#generation || (this.epoch !== null && this.epoch !== epoch)) fail('SYNC_RESET_REQUIRED');
      const next = clone(this.#document), rows = new Map(next.records.map(row => [row.id, row])), seen = new Set();
      let applied = 0; const changed = new Map();
      for (const value of incoming) {
        const row = record(value);
        if (seen.has(row.id)) fail('INVALID_PULL_PAGE');
        seen.add(row.id);
        const old = rows.get(row.id);
        if (old && row.version < old.version) continue;
        if (old && row.version === old.version) {
          if (canonical(record(old)) !== canonical(row)) fail('SERVER_VERSION_CONFLICT');
          continue;
        }
        rows.set(row.id, row); changed.set(row.id, row); applied++;
      }
      next.records = [...rows.values()]; next.epoch = epoch;
      if (this.#storage.saveDelta) await this.#storage.saveDelta({epoch:next.epoch,cursor:next.cursor,records:[...changed.values()]}, {epoch:this.epoch,cursor:this.cursor});
      else await this.#storage.save(next);
      this.#document = next;
      return { cursor: next.cursor, applied };
    });
  }
  #applyPage(page, fromCursor, generation) {
    return this.#serialize(async () => {
      validatePage(page);
      if (generation !== this.#generation || (this.epoch !== null && this.epoch !== page.epoch)) fail('SYNC_RESET_REQUIRED');
      if (!integer(fromCursor) || fromCursor > this.cursor) fail('INVALID_PULL_CURSOR');
      // Replayed pages must not replace newer entities or move the cursor backwards.
      if (this.epoch !== null && page.cursor <= this.cursor) return { cursor: this.cursor, applied: 0 };
      if (page.cursor < fromCursor || (page.changes.length ? page.changes[0].cursor <= fromCursor : page.cursor !== fromCursor)) fail('INVALID_PULL_PAGE');
      const next = clone(this.#document), rows = new Map(next.records.map(row => [row.id, row]));
      let applied = 0; const changed = new Map();
      for (const change of page.changes) {
        if (change.cursor <= this.cursor) continue;
        const incoming = record(change.record), old = rows.get(incoming.id);
        if (old && incoming.version < old.version) continue;
        if (old && incoming.version === old.version) {
          if (canonical(record(old)) !== canonical(incoming)) fail('SERVER_VERSION_CONFLICT');
          continue;
        }
        rows.set(incoming.id, incoming); changed.set(incoming.id, incoming); applied++;
      }
      next.records = [...rows.values()]; next.cursor = page.cursor; next.epoch = page.epoch;
      // Save records and cursor together, then expose both to readers.
      if (this.#storage.saveDelta) await this.#storage.saveDelta({epoch:next.epoch,cursor:next.cursor,records:[...changed.values()]}, {epoch:this.epoch,cursor:this.cursor});
      else await this.#storage.save(next);
      this.#document = next;
      return { cursor: next.cursor, applied };
    });
  }
  /** transport({epoch,cursor,limit}) resolves to Store.pull's page. Failures reject without advancing that page. */
  pull(transport, { limit = 100, maxPages = 100 } = {}) {
    if (this.#pull) return this.#pull;
    if (typeof transport !== 'function' || !Number.isSafeInteger(limit) || limit < 1 || limit > 100 ||
        !Number.isSafeInteger(maxPages) || maxPages < 1) return Promise.reject(new Error('INVALID_PULL_OPTIONS'));
    const run = this.#runPull(transport, limit, maxPages);
    this.#pull = run.finally(() => { this.#pull = null; });
    return this.#pull;
  }
  async #runPull(transport, limit, maxPages) {
    const summary = { cursor: this.cursor, pages: 0, applied: 0, has_more: false };
    for (let i = 0; i < maxPages; i++) {
      await this.#serial;
      const fromCursor = this.cursor, epoch = this.epoch, generation = this.#generation;
      const page = clone(await transport({ epoch, cursor: fromCursor, limit }));
      validatePage(page);
      if (epoch !== null && epoch !== page.epoch) fail('SYNC_RESET_REQUIRED');
      if (page.cursor < fromCursor || page.changes.length > limit ||
          (page.changes.length ? page.changes[0].cursor <= fromCursor : page.cursor !== fromCursor)) fail('INVALID_PULL_PAGE');
      const result = await this.#applyPage(page, fromCursor, generation);
      summary.cursor = result.cursor; summary.pages++; summary.applied += result.applied; summary.has_more = page.has_more;
      if (!page.has_more) break;
    }
    return summary;
  }
}
