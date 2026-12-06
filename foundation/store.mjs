import { DatabaseSync } from 'node:sqlite';
import { randomBytes, randomUUID, createHash } from 'node:crypto';
import { mkdirSync } from 'node:fs';
import { dirname, resolve } from 'node:path';
import { validateEvent, expandEvents, planReminders, EventValidationError } from './contracts/event.mjs';
import { validatePayload, validateRecord, payloadFromRecord, recordType, ContractError } from './contracts/record.mjs';
import { BillingStore, BILL_SCHEMA } from './billing-store.mjs';
import { ChatStore, CHAT_SCHEMA } from './chat-store.mjs';
import { AgentStore, AGENT_SCHEMA } from './agent-store.mjs';
import { MemoryStore, MEMORY_SCHEMA } from './memory-store.mjs';
import { VoiceStore, VOICE_SCHEMA } from './voice-store.mjs';

export class Fault extends Error {
  constructor(code, status = 409, details) {
    super(code);
    this.code = code;
    this.status = status;
    this.details = details;
  }
}

const fail = (code, status = 409, details) => {
  throw new Fault(code, status, details);
};

const hash = x => createHash('sha256').update(x).digest('hex');
const PAGE_BYTES = 1024 * 1024;
const PROPOSAL_SINGLE_BYTES = 3 * PAGE_BYTES;

/** Includes UTF-8 envelope, commas and cursor width; never splits a record.
 * Iterate rows so large histories need not be loaded just to form a small page.
 */
function bytePage({ rows, epoch, cursor, maximum, key, position, project, singleLimit = PAGE_BYTES, oversizedCode }) {
  const values = [];
  let bytes = 0, last = cursor;
  for (const row of rows) {
    const value = project(row), next = position(row);
    const valueBytes = Buffer.byteLength(JSON.stringify(value), 'utf8');
    const envelope = { epoch, cursor: next, has_more: next < maximum, [key]: [] };
    const candidateBytes = Buffer.byteLength(JSON.stringify(envelope), 'utf8') + bytes + valueBytes + (values.length ? 1 : 0);
    if (candidateBytes > PAGE_BYTES && values.length) break;
    if (candidateBytes > singleLimit)
      fail(oversizedCode, 413, { maximum_bytes: singleLimit, cursor, ...(value.id ? { proposal_id: value.id } : {}) });
    values.push(value); bytes += valueBytes + (values.length > 1 ? 1 : 0); last = next;
    if (candidateBytes > PAGE_BYTES) break; // One complete oversized proposal only.
  }
  return { epoch, cursor: last, has_more: last < maximum, [key]: values };
}

export function canonical(x) {
  if (Array.isArray(x))
    return '[' + x.map(canonical).join(',') + ']';
  if (x && typeof x === 'object')
    return '{' + Object.keys(x)
      .sort()
      .map(k => JSON.stringify(k) + ':' + canonical(x[k]))
      .join(',') + '}';
  return JSON.stringify(x);
}

const validId = x => typeof x === 'string' && /^[a-zA-Z0-9_-]{1,100}$/.test(x);

function requireId(x) {
  if (!validId(x)) fail('INVALID_ID', 400);
}

function mutation(m) {
  if (!m || typeof m !== 'object' || Array.isArray(m))
    fail('INVALID_MUTATION', 400);
  requireId(m.entity_id);
  if (
    !Number.isSafeInteger(m.base_version) ||
    m.base_version < 0 ||
    !['create', 'update', 'delete'].includes(m.action)
  )
    fail('INVALID_MUTATION', 400);
  let payload;
  try {
    // Historical deletes ignored their payload. Preserve that fingerprint and
    // never rewrite the client's stored command during an upgrade.
    payload = m.action === 'delete' ? validatePayload(m.payload ?? {}, { action: 'delete' }) : validatePayload(m.payload);
    // v2 normalized event offsets before fingerprinting; keep that behavior.
    if (m.action !== 'delete' && Object.prototype.hasOwnProperty.call(payload, 'event'))
      payload.event = validateEvent(payload.event);
  } catch (error) {
    if (error instanceof ContractError || error instanceof EventValidationError)
      fail(error.code, 400, { field: error.field });
    throw error;
  }
  return {
    entity_id: m.entity_id,
    base_version: m.base_version,
    action: m.action,
    payload
  };
}

export class Store {
  constructor(path, { clock = () => Date.now(), beforeCommit, beforeMigrationCommit } = {}) {
    this.path = path;
    this.clock = clock;
    this.beforeCommit = beforeCommit;
    if (path !== ':memory:')
      mkdirSync(dirname(resolve(path)), { recursive: true });

    this.db = new DatabaseSync(path);
    try {
      this.db.exec('PRAGMA journal_mode=WAL; PRAGMA synchronous=FULL; PRAGMA foreign_keys=ON; PRAGMA busy_timeout=5000;');
      const version = this.db.prepare('PRAGMA user_version').get().user_version;
      if (version > 10) fail('SCHEMA_TOO_NEW', 500);
      if (version < 10) {
        this.db.exec('BEGIN IMMEDIATE');
        try {
          this.db.exec(`
      CREATE TABLE IF NOT EXISTS devices(id TEXT PRIMARY KEY,name TEXT NOT NULL,role TEXT NOT NULL,token_hash TEXT UNIQUE NOT NULL,expires_at INTEGER NOT NULL,revoked INTEGER NOT NULL DEFAULT 0);
      CREATE TABLE IF NOT EXISTS records(id TEXT PRIMARY KEY,version INTEGER NOT NULL,title TEXT NOT NULL,deleted INTEGER NOT NULL,updated_at INTEGER NOT NULL,event_json TEXT,payload_json TEXT);
      CREATE TABLE IF NOT EXISTS changes(seq INTEGER PRIMARY KEY AUTOINCREMENT,record_json TEXT NOT NULL,command_id TEXT NOT NULL,at INTEGER NOT NULL);
      CREATE TABLE IF NOT EXISTS commands(id TEXT PRIMARY KEY,fingerprint TEXT NOT NULL,result TEXT NOT NULL,before_json TEXT,after_json TEXT,committed_at INTEGER NOT NULL,undone INTEGER NOT NULL DEFAULT 0);
      CREATE TABLE IF NOT EXISTS proposals(id TEXT PRIMARY KEY,request_id TEXT UNIQUE NOT NULL,fingerprint TEXT NOT NULL,mutations TEXT NOT NULL,status TEXT NOT NULL,expires_at INTEGER NOT NULL,result TEXT);
      CREATE TABLE IF NOT EXISTS conflicts(command_id TEXT PRIMARY KEY,device_id TEXT NOT NULL,mutation_json TEXT NOT NULL,current_json TEXT,at INTEGER NOT NULL);
      CREATE TABLE IF NOT EXISTS metadata(key TEXT PRIMARY KEY,value TEXT NOT NULL);
          `);
          if (!this.db.prepare('PRAGMA table_info(records)').all().some(column => column.name === 'event_json'))
            this.db.exec('ALTER TABLE records ADD COLUMN event_json TEXT');
          if (!this.db.prepare('PRAGMA table_info(records)').all().some(column => column.name === 'payload_json'))
            this.db.exec('ALTER TABLE records ADD COLUMN payload_json TEXT');
          // Only the current record table gains a complete payload. Historical
          // changes, receipts, proposal bodies and command fingerprints stay exact.
          const fill = this.db.prepare('UPDATE records SET payload_json=? WHERE id=?');
          for (const row of this.db.prepare('SELECT * FROM records WHERE payload_json IS NULL').all()) {
            const payload = { title: row.title, ...(row.event_json === null ? {} : { event: JSON.parse(row.event_json) }) };
            validatePayload(payload);
            fill.run(JSON.stringify(payload), row.id);
          }
          this.db.prepare('INSERT OR IGNORE INTO metadata VALUES(?,?)').run('epoch', randomUUID());
          // Schema 4 is a compatibility fence for life/achievement records. The
          // existing JSON columns suffice; historical rows and epoch stay exact.
          this.db.exec(BILL_SCHEMA);
          this.db.exec(CHAT_SCHEMA);
          this.db.exec(AGENT_SCHEMA);
          this.db.exec(MEMORY_SCHEMA);
          this.db.exec(VOICE_SCHEMA);
          this.db.exec('PRAGMA user_version=10');
          beforeMigrationCommit?.({ from: version, to: 10 });
          this.db.exec('COMMIT');
        } catch (error) { this.db.exec('ROLLBACK'); throw error; }
      }
      const columns = this.db.prepare('PRAGMA table_info(records)').all().map(column => column.name);
      if (!columns.includes('event_json') || !columns.includes('payload_json') ||
          this.db.prepare('SELECT 1 FROM records WHERE payload_json IS NULL LIMIT 1').get() ||
          !this.db.prepare("SELECT value FROM metadata WHERE key='epoch'").get()) fail('INVALID_SCHEMA', 500);
      this.billing = new BillingStore(this);
      this.chat = new ChatStore(this);
      this.agent = new AgentStore(this);
      this.memory = new MemoryStore(this);
      this.voice = new VoiceStore(this);
    } catch (error) { this.db.close(); throw error; }
  }

  close() {
    this.memory?.close();
    this.agent?.close();
    this.chat?.close();
    this.billing?.close();
    this.db.close();
  }

  tx(fn) {
    this.db.exec('BEGIN IMMEDIATE');
    try {
      const r = fn();
      this.beforeCommit?.();
      this.db.exec('COMMIT');
      return r;
    } catch (e) {
      this.db.exec('ROLLBACK');
      throw e;
    }
  }

  issueDevice(name, role = 'owner') {
    if (
      typeof name !== 'string' ||
      !name.trim() ||
      name.length > 100 ||
      !['owner', 'agent'].includes(role)
    )
      fail('INVALID_DEVICE', 400);

    const token = randomBytes(32).toString('base64url'),
      device = {
        id: randomUUID(),
        name,
        role,
        expires_at: this.clock() + 30 * 86400000
      };
    this.db
      .prepare('INSERT INTO devices(id,name,role,token_hash,expires_at) VALUES(?,?,?,?,?)')
      .run(device.id, name, role, hash(token), device.expires_at);
    return { ...device, token };
  }

  authenticate(token) {
    if (typeof token !== 'string' || token.length < 20)
      fail('UNAUTHORIZED', 401);
    const d = this.db
      .prepare('SELECT id,name,role,expires_at,revoked FROM devices WHERE token_hash=?')
      .get(hash(token));
    if (!d || d.revoked || d.expires_at <= this.clock())
      fail('UNAUTHORIZED', 401);
    return { ...d };
  }

  owner(actor) {
    this.active(actor);
    if (actor.role !== 'owner') fail('FORBIDDEN', 403);
  }

  active(actor) {
    const d = actor && this.db
      .prepare('SELECT role,revoked,expires_at FROM devices WHERE id=?')
      .get(actor.id);
    if (!d || d.revoked || d.expires_at <= this.clock() || d.role !== actor.role)
      fail('UNAUTHORIZED', 401);
  }

  devices(actor) {
    this.owner(actor);
    return this.db
      .prepare('SELECT id,name,role,expires_at,revoked FROM devices')
      .all();
  }

  revoke(actor, id) {
    this.owner(actor);
    requireId(id);
    const r = this.db.prepare('UPDATE devices SET revoked=1 WHERE id=?').run(id);
    if (!r.changes) fail('NOT_FOUND', 404);
    return { status: 'revoked' };
  }

  record(id) {
    const r = this.db.prepare('SELECT * FROM records WHERE id=?').get(id);
    return r ? this.publicRecord(r) : null;
  }

  publicRecord(row) {
    return validateRecord({ id: row.id, version: row.version, deleted: !!row.deleted,
      updated_at: row.updated_at, ...JSON.parse(row.payload_json) });
  }

  list(actor) {
    this.active(actor);
    return this.db
      .prepare('SELECT * FROM records WHERE deleted=0 ORDER BY id')
      .all()
      .map(r => this.publicRecord(r));
  }

  events(actor, options) {
    try { return expandEvents(this.list(actor), options); }
    catch (error) { if (error instanceof EventValidationError) fail(error.code, 400, { field: error.field }); throw error; }
  }

  reminderPlan(actor, options) {
    try { return planReminders(this.list(actor), { ...options, epoch: this.epoch }); }
    catch (error) { if (error instanceof EventValidationError) fail(error.code, 400, { field: error.field }); throw error; }
  }

  receipt(id, fingerprint) {
    const c = this.db.prepare('SELECT * FROM commands WHERE id=?').get(id);
    if (!c) return null;
    if (c.fingerprint !== fingerprint) fail('IDEMPOTENCY_CONFLICT');
    const result = JSON.parse(c.result);
    const original = result.command_id !== id
      ? this.db
        .prepare('SELECT undone FROM commands WHERE id=?')
        .get(result.command_id)
      : c;
    return original?.undone ? { ...result, undone: true } : result;
  }

  command(actor, id, fp, source, fn) {
    try {
      return this.tx(() => {
        const previous = this.receipt(id, fp);
        return previous ?? fn();
      });
    } catch (e) {
      if (e instanceof Fault && ['LIFE_PARENT_UNAVAILABLE', 'LIFE_CYCLE', 'LIFE_MULTIPLE_ROOTS', 'LIFE_ROOT_REQUIRED', 'LIFE_ROOT_PROTECTED', 'BILL_ACCOUNT_UNAVAILABLE', 'BILL_TRANSFER_ACCOUNT_INVALID', 'BILL_REFUND_ORIGINAL_UNAVAILABLE', 'BILL_REFUND_EXCEEDS_ORIGINAL', 'BILL_SOURCE_UNAVAILABLE'].includes(e.code)) {
        const conflictId = source.entity_id ?? source.root_id ?? e.details?.entity_id;
        e = new Fault('VERSION_CONFLICT', 409, { ...e.details, reason: e.code, current: validId(conflictId) ? this.record(conflictId) : null });
      }
      if (!(e instanceof Fault) || e.code !== 'VERSION_CONFLICT') throw e;
      // Conflict outcomes bind the ID too. Resolution always uses a new command.
      return this.tx(() => {
        const previous = this.receipt(id, fp);
        if (previous) return previous;
        this.db
          .prepare('INSERT INTO conflicts VALUES(?,?,?,?,?)')
          .run(
            id,
            actor.id,
            JSON.stringify(source),
            JSON.stringify(e.details?.current ?? null),
            this.clock()
          );
        return this.remember(id, fp, {
          command_id: id,
          status: 'conflict',
          error: e.code,
          details: e.details
        });
      });
    }
  }

  remember(id, fp, result, before = null, after = null) {
    this.db
      .prepare('INSERT INTO commands(id,fingerprint,result,before_json,after_json,committed_at) VALUES(?,?,?,?,?,?)')
      .run(
        id,
        fp,
        JSON.stringify(result),
        before === null ? null : JSON.stringify(before),
        after === null ? null : JSON.stringify(after),
        this.clock()
      );
    return result;
  }

  change(record, commandId) {
    const payload = payloadFromRecord(record);
    this.db
      .prepare('INSERT INTO records(id,version,title,deleted,updated_at,event_json,payload_json) VALUES(?,?,?,?,?,?,?) ON CONFLICT(id) DO UPDATE SET version=excluded.version,title=excluded.title,deleted=excluded.deleted,updated_at=excluded.updated_at,event_json=excluded.event_json,payload_json=excluded.payload_json')
      .run(
        record.id,
        record.version,
        record.title,
        record.deleted ? 1 : 0,
        record.updated_at,
        record.event === undefined ? null : JSON.stringify(record.event),
        JSON.stringify(payload)
      );
    this.db
      .prepare('INSERT INTO changes(record_json,command_id,at) VALUES(?,?,?)')
      .run(JSON.stringify(record), commandId, this.clock());
    if (['bill_account', 'bill_entry'].includes(record.type)) this.billing.bump();
  }

  apply(m, id) {
    const old = this.record(m.entity_id);
    if (
      (old?.version || 0) !== m.base_version ||
      (m.action === 'create' && old) ||
      (m.action !== 'create' && (!old || old.deleted))
    )
      fail('VERSION_CONFLICT', 409, { current: old });

    if (m.action === 'update' && old.event !== undefined && m.payload.event === undefined)
      fail('EVENT_PAYLOAD_REQUIRED', 400);
    if (m.action === 'update' && (old.type !== undefined || m.payload.type !== undefined) && old.type !== m.payload.type)
      fail('RECORD_TYPE_CHANGE_FORBIDDEN', 400);
    if (old?.type === 'life_node' && old.content.parent_id === null &&
        (m.action === 'delete' || m.payload.content?.parent_id !== null))
      fail('LIFE_ROOT_PROTECTED', 409, { entity_id: old.id });
    if (m.payload.type === 'bill_entry' && m.action !== 'delete') {
      if (m.action === 'create' && m.payload.content.sources.length && !this.billing.writingImport)
        fail('BILL_SOURCE_WRITE_FORBIDDEN', 400);
      if (old && canonical(old.content.sources) !== canonical(m.payload.content.sources))
        fail('BILL_SOURCE_IMMUTABLE', 400);
    }

    const next = {
      ...(m.action === 'delete' ? payloadFromRecord(old) : m.payload),
      id: m.entity_id,
      version: (old?.version || 0) + 1,
      deleted: m.action === 'delete',
      updated_at: this.clock()
    };
    this.change(next, id);
    return { old, next };
  }

  requireEpoch(epoch) {
    if (typeof epoch !== 'string' || !epoch) fail('EPOCH_REQUIRED', 400);
    if (epoch !== this.epoch)
      fail('SYNC_RESET_REQUIRED', 409, { epoch: this.epoch });
  }

  requireAttachmentReference(id) {
    const present = this.db.prepare("SELECT 1 FROM sqlite_master WHERE type='table' AND name='attachments'").get();
    const attachment = present && this.db.prepare('SELECT status,size FROM attachments WHERE id=?').get(id);
    if (!attachment || attachment.status !== 'complete' || !Number.isSafeInteger(attachment.size) || attachment.size < 0)
      fail('ATTACHMENT_REFERENCE_UNAVAILABLE', 409, { attachment_id: id });
  }

  /** Validate the final transaction state, not intermediate batch ordering.
   * Deleting an endpoint intentionally leaves its relation records and files.
   * Only a relation being written/restored must have currently live endpoints.
   */
  validateDependencies(changed) {
    const activeRelations = () => this.db
      .prepare("SELECT * FROM records WHERE deleted=0 AND json_extract(payload_json,'$.type')='relation'")
      .all().map(row => this.publicRecord(row));
    for (const record of changed) {
      if (record.deleted) continue;
      const type = recordType(record);
      if (type === 'note') {
        for (const block of record.content.blocks)
          if (Object.prototype.hasOwnProperty.call(block, 'attachment_id'))
            this.requireAttachmentReference(block.attachment_id);
      } else if (type === 'achievement') {
        for (const photo of record.content.photos) this.requireAttachmentReference(photo.attachment_id);
      } else if (type === 'relation') {
        const { source_id, target } = record.content;
        if (target.kind === 'record' && source_id === target.id)
          fail('RELATION_SELF_REFERENCE', 409, { entity_id: record.id });
        const endpoints = [source_id, ...(target.kind === 'record' ? [target.id] : [])];
        for (const endpoint of endpoints) {
          const value = this.record(endpoint);
          if (!value || value.deleted || recordType(value) === 'relation')
            fail('RELATION_ENDPOINT_UNAVAILABLE', 409, { entity_id: record.id, endpoint_id: endpoint });
        }
        if (target.kind === 'attachment') this.requireAttachmentReference(target.id);
        const duplicate = activeRelations().find(other => other.id !== record.id && canonical(other.content) === canonical(record.content));
        if (duplicate) fail('RELATION_DUPLICATE', 409, { entity_id: record.id, duplicate_id: duplicate.id });
      }
    }
    if (changed.some(record => record.type === 'life_node')) this.validateLifeTree();
    this.billing.validate(changed);
  }

  lifeRecords() {
    return this.db.prepare("SELECT * FROM records WHERE json_extract(payload_json,'$.type')='life_node'")
      .all().map(row => this.publicRecord(row));
  }

  validateLifeTree() {
    const active = this.lifeRecords().filter(record => !record.deleted), byId = new Map(active.map(record => [record.id, record]));
    if (!active.length) return;
    const roots = active.filter(record => record.content.parent_id === null);
    if (roots.length > 1) fail('LIFE_MULTIPLE_ROOTS', 409, { root_ids: roots.map(r => r.id) });
    if (!roots.length) fail('LIFE_ROOT_REQUIRED', 409);
    for (const record of active) {
      const parent = record.content.parent_id;
      if (parent !== null && !byId.has(parent)) fail('LIFE_PARENT_UNAVAILABLE', 409, { entity_id: record.id, parent_id: parent });
    }
    const finished = new Set();
    for (const record of active) {
      const path = new Set(); let cursor = record;
      while (cursor && !finished.has(cursor.id)) {
        if (path.has(cursor.id)) fail('LIFE_CYCLE', 409, { entity_id: record.id, cycle_id: cursor.id });
        path.add(cursor.id); cursor = byId.get(cursor.content.parent_id);
      }
      for (const id of path) finished.add(id);
    }
  }

  lifeSubtree(root) {
    const records = this.lifeRecords().filter(record => !record.deleted), byId = new Map(records.map(record => [record.id, record]));
    const start = byId.get(root);
    if (!start) fail('LIFE_NODE_UNAVAILABLE', 409, { root_id: root });
    if (start.content.parent_id === null) fail('LIFE_ROOT_PROTECTED', 409, { root_id: root });
    const children = new Map();
    for (const record of records) { const key = record.content.parent_id; if (!children.has(key)) children.set(key, []); children.get(key).push(record); }
    const result = [], seen = new Set(), queue = [start];
    for (let i = 0; i < queue.length; i++) {
      const record = queue[i]; if (seen.has(record.id)) fail('LIFE_CYCLE', 409);
      seen.add(record.id); result.push(record); queue.push(...(children.get(record.id) ?? []));
    }
    return result.sort((a, b) => a.id.localeCompare(b.id, 'en'));
  }

  lifeArchiveCommand(root, commandId) {
    let row;
    if (commandId !== undefined && commandId !== null) {
      requireId(commandId); row = this.db.prepare('SELECT * FROM commands WHERE id=?').get(commandId);
    } else {
      row = this.db.prepare("SELECT * FROM commands WHERE json_extract(fingerprint,'$.kind')='life_archive' AND json_extract(fingerprint,'$.root_id')=? AND after_json IS NOT NULL ORDER BY committed_at DESC,rowid DESC LIMIT 1").get(root);
    }
    if (!row || row.undone || !row.after_json) fail('LIFE_ARCHIVE_UNAVAILABLE', 409, { root_id: root });
    const fingerprint = JSON.parse(row.fingerprint);
    if (fingerprint.kind !== 'life_archive' || fingerprint.root_id !== root) fail('LIFE_ARCHIVE_UNAVAILABLE', 409, { root_id: root });
    return row;
  }

  lifeBranch(actor, root, { action = 'archive', archive_command_id } = {}) {
    this.owner(actor); requireId(root);
    if (!['archive', 'restore'].includes(action)) fail('INVALID_LIFE_ACTION', 400);
    let records, archive = null;
    if (action === 'archive') records = this.lifeSubtree(root);
    else {
      const command = this.lifeArchiveCommand(root, archive_command_id); archive = command.id;
      records = JSON.parse(command.after_json).map(record => this.record(record.id));
      if (records.some(record => !record || !record.deleted || record.type !== 'life_node')) fail('LIFE_ARCHIVE_NOT_RESTORABLE', 409, { root_id: root });
      records.sort((a, b) => a.id.localeCompare(b.id, 'en'));
    }
    const result = { epoch: this.epoch, root_id: root, action, archive_command_id: archive, records };
    this.requireLifeResponseSize(result);
    return result;
  }

  requireLifeResponseSize(value) {
    if (Buffer.byteLength(JSON.stringify(value), 'utf8') > 3 * PAGE_BYTES)
      fail('LIFE_BRANCH_TOO_LARGE', 413, { maximum_bytes: 3 * PAGE_BYTES });
  }

  changeLifeBranch(actor, root, input, action) {
    this.owner(actor); requireId(root);
    if (!['archive', 'restore'].includes(action)) fail('INVALID_LIFE_ACTION', 400);
    const keys = ['epoch', 'command_id', 'expected', ...(action === 'restore' ? ['archive_command_id'] : [])];
    if (!input || typeof input !== 'object' || Array.isArray(input) || keys.some(key => !(key in input)) || Object.keys(input).some(key => !keys.includes(key)) ||
        !Array.isArray(input.expected) || !input.expected.length || input.expected.length > 10000 ||
        input.expected.some(row => !row || typeof row !== 'object' || Object.keys(row).sort().join(',') !== 'id,version' || !validId(row.id) || !Number.isSafeInteger(row.version) || row.version < 1) ||
        new Set(input.expected.map(row => row.id)).size !== input.expected.length)
      fail('INVALID_LIFE_BRANCH', 400);
    requireId(input.command_id); this.requireEpoch(input.epoch);
    if (action === 'restore') requireId(input.archive_command_id);
    const fingerprint = canonical({ kind: action === 'archive' ? 'life_archive' : 'life_restore', root_id: root, epoch: input.epoch,
      expected: input.expected, ...(action === 'restore' ? { archive_command_id: input.archive_command_id } : {}) });
    return this.command(actor, input.command_id, fingerprint, { root_id: root, action, ...input }, () => {
      let plan;
      try { plan = this.lifeBranch(actor, root, { action, archive_command_id: input.archive_command_id }); }
      catch (error) {
        if (error instanceof Fault && ['LIFE_NODE_UNAVAILABLE', 'LIFE_ARCHIVE_NOT_RESTORABLE', 'LIFE_ARCHIVE_UNAVAILABLE'].includes(error.code))
          fail('VERSION_CONFLICT', 409, { current: this.record(root), reason: 'LIFE_BRANCH_CHANGED', cause: error.code });
        throw error;
      }
      const expected = new Map(input.expected.map(row => [row.id, row.version]));
      if (plan.records.length !== expected.size || plan.records.some(record => expected.get(record.id) !== record.version))
        fail('VERSION_CONFLICT', 409, { current: this.record(root), reason: 'LIFE_BRANCH_CHANGED', records: plan.records });
      const before = plan.records, after = before.map(record => ({ ...record, version: record.version + 1, deleted: action === 'archive', updated_at: this.clock() }));
      const result = { command_id: input.command_id, status: 'completed', records: after,
        undo_until: this.clock() + 72 * 3600000, archive_command_id: action === 'archive' ? input.command_id : input.archive_command_id };
      this.requireLifeResponseSize(result);
      for (const record of after) this.change(record, input.command_id);
      this.validateDependencies(after);
      return this.remember(input.command_id, fingerprint, result, before, after);
    });
  }

  manual(actor, input) {
    this.owner(actor);
    requireId(input?.command_id);
    this.requireEpoch(input.epoch);
    const m = mutation(input),
      fp = canonical({ kind: 'manual', epoch: input.epoch, mutation: m });

    return this.command(actor, input.command_id, fp, input, () => {
      const { old, next } = this.apply(m, input.command_id);
      this.validateDependencies([next]);
      return this.remember(
        input.command_id,
        fp,
        {
          command_id: input.command_id,
          status: 'completed',
          record: next,
          undo_until: this.clock() + 72 * 3600000
        },
        [old],
        [next]
      );
    });
  }

  /** Restore the exact tombstone payload without accepting replacement content.
   * This is a separate owner command, not a new sync mutation action. A request
   * may be queued offline with its observed version and retried unchanged.
   */
  restore(actor, entity, input) {
    this.owner(actor);
    requireId(entity);
    if (!input || typeof input !== 'object' || Array.isArray(input) ||
        Object.keys(input).some(key => !['epoch', 'command_id', 'base_version'].includes(key)) ||
        !Number.isSafeInteger(input.base_version) || input.base_version < 1)
      fail('INVALID_RESTORE', 400);
    requireId(input.command_id);
    this.requireEpoch(input.epoch);
    const fp = canonical({ kind: 'restore', epoch: input.epoch, entity_id: entity, base_version: input.base_version });
    return this.command(actor, input.command_id, fp, { kind: 'restore', entity_id: entity, ...input }, () => {
      const old = this.record(entity);
      if (!old || !old.deleted || old.version !== input.base_version)
        fail('VERSION_CONFLICT', 409, { current: old });
      const next = { ...payloadFromRecord(old), id: entity, version: old.version + 1, deleted: false, updated_at: this.clock() };
      this.change(next, input.command_id);
      this.validateDependencies([next]);
      return this.remember(input.command_id, fp, {
        command_id: input.command_id, status: 'completed', records: [next], undo_until: this.clock() + 72 * 3600000
      }, [old], [next]);
    });
  }

  propose(actor, input) {
    this.active(actor);
    requireId(input?.request_id);
    this.requireEpoch(input.epoch);
    if (
      !Array.isArray(input.mutations) ||
      !input.mutations.length ||
      input.mutations.length > 50
    )
      fail('INVALID_BATCH', 400);

    const items = input.mutations.map(mutation);
    if (new Set(items.map(m => m.entity_id)).size !== items.length)
      fail('DUPLICATE_ENTITY', 400);
    const fp = canonical({ epoch: input.epoch, items });

    return this.tx(() => {
      const old = this.db
        .prepare('SELECT * FROM proposals WHERE request_id=?')
        .get(input.request_id);
      if (old) {
        if (old.fingerprint !== fp) fail('IDEMPOTENCY_CONFLICT');
        return this.publicProposal(old);
      }

      const id = randomUUID(),
        expires_at = this.clock() + 30 * 60000;
      this.db
        .prepare('INSERT INTO proposals VALUES(?,?,?,?,?,?,NULL)')
        .run(id, input.request_id, fp, JSON.stringify(items), 'pending', expires_at);
      return { id, mutations: items, status: 'pending', expires_at, result: null };
    });
  }

  publicProposal(p) {
    let result = p.result ? JSON.parse(p.result) : null;
    if (
      result &&
      this.db
        .prepare('SELECT undone FROM commands WHERE id=?')
        .get(result.command_id)?.undone
    )
      result = { ...result, undone: true };

    return {
      id: p.id,
      status: result?.undone
        ? 'undone'
        : p.status === 'pending' && this.clock() >= p.expires_at
          ? 'expired'
          : p.status,
      mutations: JSON.parse(p.mutations),
      expires_at: p.expires_at,
      result
    };
  }

  proposals(actor) {
    this.active(actor);
    return this.db
      .prepare('SELECT * FROM proposals ORDER BY expires_at DESC')
      .all()
      .map(p => this.publicProposal(p));
  }

  proposalPage(actor, cursor = 0, limit = 100, epoch) {
    this.active(actor);
    const maximum = this.db.prepare('SELECT COALESCE(MAX(rowid),0) AS value FROM proposals').get().value;
    this.validatePageCursor(cursor, limit, epoch, maximum);
    return bytePage({
      rows: this.db.prepare('SELECT rowid AS page_cursor,* FROM proposals WHERE rowid>? ORDER BY rowid LIMIT ?').iterate(cursor, limit),
      epoch: this.epoch, cursor, maximum, key: 'proposals', position: row => row.page_cursor,
      project: row => this.publicProposal(row), singleLimit: PROPOSAL_SINGLE_BYTES, oversizedCode: 'PROPOSAL_RESPONSE_TOO_LARGE'
    });
  }

  decide(actor, id, input) {
    this.owner(actor);
    if(this.agent?.ownsProposal(id)&&!this.agent.delegating)fail('AGENT_REVIEW_REQUIRED',409);
    requireId(id);
    requireId(input?.command_id);
    this.requireEpoch(input.epoch);
    if (!['confirm', 'cancel'].includes(input.decision))
      fail('INVALID_DECISION', 400);
    const fp = canonical({
      kind: 'decision',
      epoch: input.epoch,
      id,
      decision: input.decision
    });

    return this.command(
      actor,
      input.command_id,
      fp,
      { proposal_id: id, ...input },
      () => {
        const previous = this.receipt(input.command_id, fp);
        if (previous) return previous;
        const p = this.db.prepare('SELECT * FROM proposals WHERE id=?').get(id);
        if (!p) fail('NOT_FOUND', 404);

        if (p.status === 'completed' && input.decision === 'confirm') {
          const result = JSON.parse(p.result);
          const original = this.db
            .prepare('SELECT undone FROM commands WHERE id=?')
            .get(result.command_id);
          if (original?.undone) fail('OPERATION_UNDONE');
          return this.remember(input.command_id, fp, { ...result, repeated: true });
        }
        if (p.status === 'cancelled' && input.decision === 'cancel')
          return this.remember(input.command_id, fp, {
            command_id: input.command_id,
            status: 'cancelled'
          });
        if (p.status !== 'pending') fail('ALREADY_RESOLVED');
        if (this.clock() >= p.expires_at) fail('EXPIRED');

        if (input.decision === 'cancel') {
          this.db
            .prepare("UPDATE proposals SET status='cancelled' WHERE id=?")
            .run(id);
          return this.remember(input.command_id, fp, {
            command_id: input.command_id,
            status: 'cancelled'
          });
        }

        const before = [],
          after = [];
        for (const m of JSON.parse(p.mutations)) {
          const r = this.apply(m, input.command_id);
          before.push(r.old);
          after.push(r.next);
        }
        this.validateDependencies(after);
        const result = {
          command_id: input.command_id,
          status: 'completed',
          records: after,
          undo_until: this.clock() + 72 * 3600000
        };
        this.db
          .prepare("UPDATE proposals SET status='completed', result=? WHERE id=?")
          .run(JSON.stringify(result), id);
        return this.remember(input.command_id, fp, result, before, after);
      }
    );
  }

  undo(actor, target, input) {
    this.owner(actor);
    requireId(target);
    requireId(input?.command_id);
    this.requireEpoch(input.epoch);
    if (this.billing.isDecisionCommand(target)) return this.billing.undoDecisionCommand(actor, target, input);
    if (this.billing.isBatchCommand(target)) return this.billing.undoCommand(actor, target, input);
    const fp = canonical({ kind: 'undo', epoch: input.epoch, target });

    return this.command(
      actor,
      input.command_id,
      fp,
      { target, ...input },
      () => {
        const previous = this.receipt(input.command_id, fp);
        if (previous) return previous;
        const c = this.db.prepare('SELECT * FROM commands WHERE id=?').get(target);
        if (!c) fail('NOT_FOUND', 404);
        if (c.undone)
          return this.remember(input.command_id, fp, {
            command_id: input.command_id,
            status: 'undone',
            target,
            repeated: true
          });
        if (!c.after_json) fail('UNDO_NOT_SUPPORTED');
        if (this.clock() > c.committed_at + 72 * 3600000) fail('UNDO_EXPIRED');

        const before = JSON.parse(c.before_json),
          after = JSON.parse(c.after_json);
        const restored = [];
        after.forEach((r, i) => {
          const current = this.record(r.id);
          if (!current || current.version !== r.version)
            fail('VERSION_CONFLICT', 409, { current });
          const old = before[i];
          const next = {
            ...payloadFromRecord(old ?? r),
            id: r.id,
            version: current.version + 1,
            deleted: old ? old.deleted : true,
            updated_at: this.clock()
          };
          this.change(next, input.command_id);
          restored.push(next);
        });
        this.validateDependencies(restored);
        if (['life_archive', 'life_restore'].includes(JSON.parse(c.fingerprint).kind))
          this.requireLifeResponseSize({ command_id: input.command_id, status: 'undone', target, records: restored });
        this.db.prepare('UPDATE commands SET undone=1 WHERE id=?').run(target);
        return this.remember(input.command_id, fp, {
          command_id: input.command_id,
          status: 'undone',
          target,
          records: restored
        });
      }
    );
  }

  push(actor, commands) {
    this.owner(actor);
    if (!Array.isArray(commands) || commands.length > 100)
      fail('INVALID_BATCH', 400);

    const results = commands.map(input => {
      try {
        return this.manual(actor, input);
      } catch (e) {
        if (!(e instanceof Fault)) throw e;
        if (e.code === 'VERSION_CONFLICT') {
          this.db
            .prepare('INSERT INTO conflicts VALUES(?,?,?,?,?) ON CONFLICT(command_id) DO NOTHING')
            .run(
              input.command_id,
              actor.id,
              JSON.stringify(input),
              JSON.stringify(e.details?.current || null),
              this.clock()
            );
        }
        return {
          command_id: input?.command_id,
          status: e.code === 'VERSION_CONFLICT' ? 'conflict' : 'failed',
          error: e.code,
          details: e.details
        };
      }
    });
    return { results };
  }

  get epoch() {
    return this.db.prepare("SELECT value FROM metadata WHERE key='epoch'").get().value;
  }

  validatePageCursor(cursor, limit, epoch, maximum) {
    if (
      !Number.isSafeInteger(cursor) ||
      cursor < 0 ||
      !Number.isInteger(limit) ||
      limit < 1 ||
      limit > 100
    )
      fail('INVALID_CURSOR', 400);
    if (epoch !== undefined && epoch !== null && epoch !== this.epoch)
      fail('SYNC_RESET_REQUIRED', 409, { epoch: this.epoch });
    if (cursor > 0 && !epoch) fail('EPOCH_REQUIRED', 400);
    if (cursor > maximum) fail('CURSOR_AHEAD', 409, { server_cursor: maximum });
  }

  pull(actor, cursor = 0, limit = 100, epoch) {
    this.active(actor);
    const maximum = this.db
      .prepare('SELECT COALESCE(MAX(seq),0) AS seq FROM changes')
      .get().seq;
    this.validatePageCursor(cursor, limit, epoch, maximum);
    return bytePage({
      rows: this.db.prepare('SELECT * FROM changes WHERE seq>? ORDER BY seq LIMIT ?').iterate(cursor, limit),
      epoch: this.epoch, cursor, maximum, key: 'changes', position: row => row.seq,
      project: row => ({ cursor: row.seq, command_id: row.command_id, record: JSON.parse(row.record_json) }),
      oversizedCode: 'SYNC_RECORD_TOO_LARGE'
    });
  }

  conflicts(actor) {
    this.owner(actor);
    return this.db
      .prepare('SELECT * FROM conflicts ORDER BY at')
      .all()
      .map(r => ({
        command_id: r.command_id,
        device_id: r.device_id,
        mutation: JSON.parse(r.mutation_json),
        current: JSON.parse(r.current_json),
        at: r.at
      }));
  }

  backup(actor, path) {
    this.owner(actor);
    this.db.prepare('VACUUM INTO ?').run(resolve(path));
    return { status: 'saved' };
  }

  invalidateAllDevices() {
    this.tx(() => {
      this.db.exec(
        "UPDATE devices SET revoked=1; UPDATE proposals SET status='cancelled' WHERE status='pending';"
      );
      this.db
        .prepare("UPDATE metadata SET value=? WHERE key='epoch'")
        .run(randomUUID());
      if (this.db.prepare("SELECT 1 AS present FROM sqlite_master WHERE type='table' AND name='jobs'").get())
        this.db.exec("UPDATE jobs SET status='failed',last_error='RESTORE_REVIEW_REQUIRED',lease_token=NULL,lease_until=NULL WHERE status IN ('pending','running')");
    });
  }
}
