import { mkdir, open, readFile, rename, unlink } from 'node:fs/promises';
import { dirname } from 'node:path';
import { randomUUID } from 'node:crypto';
import { setTimeout as delay } from 'node:timers/promises';
import { validatePayload, validateRecord } from '../contracts/record.mjs';

const STATES = new Set(['pending', 'syncing', 'conflict', 'failed', 'acked']);
const clone = value => structuredClone(value);
const canonical = value => JSON.stringify(sort(value));
function sort(value) {
  if (Array.isArray(value)) return value.map(sort);
  if (value && typeof value === 'object') return Object.fromEntries(Object.keys(value).sort().map(k => [k, sort(value[k])]));
  return value;
}
function fail(code) { const e = new Error(code); e.code = code; throw e; }
function nonempty(value) { return typeof value === 'string' && value.length > 0; }
function validateCommand(command) {
  if (!command || typeof command !== 'object' || Array.isArray(command)) fail('INVALID_COMMAND');
  const keys = ['command_id', 'entity_id', 'epoch', 'base_version', 'action', 'payload'];
  if (Object.keys(command).some(k => !keys.includes(k)) || keys.some(k => !(k in command))) fail('INVALID_COMMAND');
  if (!nonempty(command.command_id) || !nonempty(command.entity_id) || !nonempty(command.epoch)) fail('INVALID_COMMAND');
  if (!Number.isSafeInteger(command.base_version) || command.base_version < 0) fail('INVALID_COMMAND');
  if (!['create', 'update', 'delete'].includes(command.action)) fail('INVALID_COMMAND');
  if (!command.payload || typeof command.payload !== 'object' || Array.isArray(command.payload)) fail('INVALID_COMMAND');
  // Validate, but persist the original command. Normalizing an already queued
  // payload would change the content bound to its immutable command ID.
  try { validatePayload(command.payload, { action: command.action }); }
  catch (error) {
    if (error.code === 'INVALID_PAYLOAD' && !['type', 'content_version', 'content'].some(key => key in command.payload))
      fail('INVALID_COMMAND');
    throw error;
  }
}
function validateReceipt(receipt) {
  if (!receipt || typeof receipt !== 'object' || !nonempty(receipt.command_id) || !['completed', 'conflict', 'failed'].includes(receipt.status)) fail('INVALID_RECEIPT');
  const values = [receipt.record, receipt.current, receipt.details?.current, ...(Array.isArray(receipt.records) ? receipt.records : [])];
  for (const value of values) if (value && ['type', 'content_version', 'content'].some(key => Object.prototype.hasOwnProperty.call(value, key)))
    validateRecord(value);
}
function validateDocument(document) {
  if (!document || document.schema_version !== 1 || !Array.isArray(document.entries)) fail('INVALID_QUEUE_FILE');
  const ids = new Set();
  for (const row of document.entries) {
    validateCommand(row.command);
    if (!STATES.has(row.state) || ids.has(row.command.command_id) || !Number.isSafeInteger(row.attempts) || row.attempts < 0) fail('INVALID_QUEUE_FILE');
    ids.add(row.command.command_id);
    if (row.receipt !== null && row.receipt !== undefined) validateReceipt(row.receipt);
    if (row.state === 'acked') {
      validateReceipt(row.receipt);
      if (row.receipt.status !== 'completed' || row.receipt.command_id !== row.command.command_id) fail('INVALID_QUEUE_FILE');
    }
  }
}

/** File adapter for phase-one verification only. One queue instance/process per path. */
export class AtomicJsonStorage {
  constructor(path) { this.path = path; }
  async load() {
    try { return JSON.parse(await readFile(this.path, 'utf8')); }
    catch (error) { if (error.code === 'ENOENT') return null; throw error; }
  }
  async save(document) {
    await mkdir(dirname(this.path), { recursive: true });
    const temporary = `${this.path}.${randomUUID()}.tmp`;
    let handle;
    try {
      handle = await open(temporary, 'wx', 0o600);
      await handle.writeFile(JSON.stringify(document, null, 2), 'utf8');
      await handle.sync();
      await handle.close(); handle = null;
      for (let attempt = 0; ; attempt++) {
        try { await rename(temporary, this.path); break; }
        catch (error) {
          // Windows scanners can briefly hold a replacement target open.
          // Retry the atomic rename itself; never unlink the committed file.
          if (process.platform !== 'win32' || !['EPERM', 'EACCES', 'EBUSY'].includes(error.code) || attempt >= 4) throw error;
          await delay(10 * (2 ** attempt));
        }
      }
    } catch (error) {
      await handle?.close().catch(() => {});
      await unlink(temporary).catch(() => {});
      throw error;
    }
  }
}

/**
 * Durable command queue. transport receives {commands:[...]} and returns
 * {results:[{command_id,status:'completed'|'conflict'|'failed',record?,error?}]}.
 * Authentication and HTTP are supplied by the caller; secrets are never stored here.
 */
export class OfflineQueue {
  #storage; #document; #clock; #serial = Promise.resolve(); #flush;
  constructor(storage, document, clock) { this.#storage = storage; this.#document = document; this.#clock = clock; }
  static async open({ storage, clock = () => new Date().toISOString() }) {
    if (!storage?.load || !storage?.save) fail('INVALID_STORAGE');
    const document = (await storage.load()) ?? { schema_version: 1, entries: [] };
    validateDocument(document);
    let recovered = false;
    for (const row of document.entries) if (row.state === 'syncing') {
      row.state = 'pending'; row.last_error = { code: 'INTERRUPTED_RETRY_REQUIRED' }; row.updated_at = clock(); recovered = true;
    }
    if (recovered) await storage.save(document);
    return new OfflineQueue(storage, clone(document), clock);
  }
  #update(mutate) {
    const run = this.#serial.then(async () => {
      // Queue mutations replace row fields; command/receipt payloads are immutable
      // internally. Copy rows, not the entire accumulated payload history.
      const next = { ...this.#document, entries: this.#document.entries.map(row => ({ ...row })) };
      const value = mutate(next);
      // Publish state only after the persistence operation succeeds.
      await this.#storage.save(next);
      this.#document = next;
      return clone(value);
    });
    this.#serial = run.catch(() => {});
    return run;
  }
  list() { return clone(this.#document.entries); }
  get(commandId) { const row=this.#document.entries.find(r=>r.command.command_id===commandId); return row ? clone(row) : null; }
  pendingCount() { let count=0; for(const row of this.#document.entries) if(row.state!=='acked')count++; return count; }
  state(commandId) { return this.#document.entries.find(r=>r.command.command_id===commandId)?.state ?? null; }
  async enqueue(command) {
    validateCommand(command);
    const immutable = clone(command);
    return this.#update(document => {
      const existing = document.entries.find(r => r.command.command_id === immutable.command_id);
      if (existing) {
        if (canonical(existing.command) !== canonical(immutable)) fail('IDEMPOTENCY_CONFLICT');
        return existing;
      }
      const now = this.#clock();
      const row = { command: immutable, state: 'pending', attempts: 0, created_at: now, updated_at: now, last_error: null, receipt: null };
      document.entries.push(row); return row;
    });
  }
  async retry(commandId) {
    return this.#update(document => {
      const row = document.entries.find(r => r.command.command_id === commandId);
      if (!row) fail('NOT_FOUND');
      if (row.state === 'conflict') fail('CONFLICT_REQUIRES_NEW_COMMAND');
      if ((typeof row.last_error === 'string' ? row.last_error : row.last_error?.code) === 'SYNC_RESET_REQUIRED') fail('EPOCH_REQUIRES_NEW_COMMAND');
      if (row.state !== 'failed' && row.state !== 'pending') fail('INVALID_STATE');
      row.state = 'pending'; row.last_error = null; row.receipt = null; row.updated_at = this.#clock(); return row;
    });
  }
  async ack(receipt) {
    validateReceipt(receipt);
    if (receipt.status !== 'completed') fail('INVALID_ACK');
    const immutable = clone(receipt);
    return this.#update(document => {
      const row = document.entries.find(r => r.command.command_id === immutable.command_id);
      if (!row) fail('NOT_FOUND');
      if (row.state === 'acked') {
        if (canonical(row.receipt) !== canonical(immutable)) fail('ACK_CONFLICT');
        return row;
      }
      if (row.state === 'conflict') fail('INVALID_STATE');
      row.state = 'acked'; row.receipt = immutable; row.last_error = null; row.updated_at = this.#clock(); return row;
    });
  }
  flush(transport, { batchSize = 100 } = {}) {
    if (this.#flush) return this.#flush;
    if (typeof transport !== 'function' || !Number.isSafeInteger(batchSize) || batchSize < 1 || batchSize > 100) return Promise.reject(new Error('INVALID_FLUSH_OPTIONS'));
    const run = this.#runFlush(transport, batchSize);
    this.#flush = run.finally(() => { this.#flush = null; });
    return this.#flush;
  }
  async #runFlush(transport, batchSize) {
    // Snapshot once: concurrent new commands remain pending for the next flush.
    await this.#serial;
    const ids = this.#document.entries.filter(r => r.state === 'pending').map(r => r.command.command_id);
    const summary = { sent: 0, acked: 0, conflict: 0, failed: 0, retry_pending: 0 };
    for (let offset = 0; offset < ids.length; offset += batchSize) {
      const selected = new Set(ids.slice(offset, offset + batchSize));
      const batch = await this.#update(document => document.entries.filter(r => selected.has(r.command.command_id) && r.state === 'pending').map(row => {
        row.state = 'syncing'; row.attempts += 1; row.last_error = null; row.updated_at = this.#clock(); return clone(row.command);
      }));
      if (!batch.length) continue;
      summary.sent += batch.length;
      let results;
      try {
        const response = await transport({ commands: clone(batch) });
        if (!Array.isArray(response?.results)) fail('INVALID_RESPONSE');
        const expected = new Set(batch.map(c => c.command_id)), seen = new Set();
        for (const receipt of response.results) {
          validateReceipt(receipt);
          if (!expected.has(receipt.command_id) || seen.has(receipt.command_id)) fail('INVALID_RESPONSE');
          seen.add(receipt.command_id);
        }
        if (seen.size !== expected.size) fail('INVALID_RESPONSE');
        results = clone(response.results);
      } catch {
        await this.#update(document => {
          for (const row of document.entries) if (selected.has(row.command.command_id) && row.state === 'syncing') {
            row.state = 'pending'; row.last_error = { code: 'TRANSPORT_OR_PROTOCOL_ERROR' }; row.updated_at = this.#clock(); summary.retry_pending += 1;
          }
        });
        break; // Do not spin or continue sending during a network/protocol failure.
      }
      await this.#update(document => {
        for (const receipt of results) {
          const row = document.entries.find(r => r.command.command_id === receipt.command_id);
          if (row.state === 'acked') continue; // An independent receipt was already persisted.
          if (row.state !== 'syncing') fail('INVALID_STATE');
          row.state = receipt.status === 'completed' ? 'acked' : receipt.status;
          row.receipt = receipt; row.last_error = receipt.error ?? null; row.updated_at = this.#clock(); summary[row.state] += 1;
        }
      });
    }
    return summary;
  }
}
