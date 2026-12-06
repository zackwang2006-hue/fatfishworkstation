import { DatabaseSync } from 'node:sqlite';
import { randomUUID, createHash } from 'node:crypto';
import { mkdir, readFile, open, chmod } from 'node:fs/promises';
import { join } from 'node:path';
import { OfflineQueue, ServerCache, AtomicJsonStorage, validatePayload, validateRecord } from './shared.mjs';
import { validateBaseUrl } from './vault.mjs';

const SCHEMA = 9;
const json = value => value === undefined ? null : JSON.stringify(value);
const parse = value => value === null ? undefined : JSON.parse(value);
const stable = value => Array.isArray(value) ? value.map(stable) : value && typeof value === 'object' ? Object.fromEntries(Object.keys(value).sort().map(key => [key, stable(value[key])])) : value;
export const commandChecksum = command => createHash('sha256').update(JSON.stringify(stable(command))).digest('hex');
const legacyCommand = row => ({ command_id: row.command_id, entity_id: row.entity_id, epoch: row.epoch, base_version: row.base_version, action: row.action,
  payload: { ...(row.payload_title === null ? {} : { title: row.payload_title }), ...(row.payload_event_json === null ? {} : { event: parse(row.payload_event_json) }) } });
const legacyRecord = row => ({ id: row.id, version: row.version, title: row.title, deleted: Boolean(row.deleted), updated_at: row.updated_at, ...(row.event_json === null ? {} : { event: parse(row.event_json) }) });
function fail(code) { throw Object.assign(new Error(code), { code }); }
function alive(pid) { try { process.kill(pid, 0); return true; } catch (error) { return error.code !== 'ESRCH'; } }
const DEFAULT_META = { version: 1, settings: { baseUrl: 'http://127.0.0.1:4180', theme: 'ocean', closeToTray: true }, operations: [], resolutions: [], proposals: [], lastSync: null };

/** Normalized SQLite storage, exclusively owned by one live process and guarded by adapter revisions. */
export class LocalDatabase {
  static async open({ directory, beforeMigrationCommit, beforeGuardWrite, beforeSchemaCommit, beforeDraftSchemaCommit, beforeLifeSchemaCommit, beforeBillSchemaCommit, beforeChatSchemaCommit, beforeAgentSchemaCommit, beforeMemorySchemaCommit, beforeAgentIdentitySchemaCommit } = {}) {
    await mkdir(directory, { recursive: true });
    const self = new LocalDatabase(); self.directory = directory; self.nonce = randomUUID(); self.closed = false;
    self.db = new DatabaseSync(join(directory, 'desktop.sqlite'));
    try {
      const version = self.db.prepare('PRAGMA user_version').get().user_version;
      if (version > SCHEMA) fail('LOCAL_SCHEMA_TOO_NEW');
      self.db.exec('PRAGMA journal_mode=WAL; PRAGMA synchronous=FULL; PRAGMA foreign_keys=ON; PRAGMA busy_timeout=5000;');
      if (version === 0) self.db.exec(`BEGIN IMMEDIATE;
        CREATE TABLE IF NOT EXISTS writer_lock(id INTEGER PRIMARY KEY CHECK(id=1),pid INTEGER NOT NULL,nonce TEXT NOT NULL,acquired_at INTEGER NOT NULL);
        CREATE TABLE IF NOT EXISTS revisions(name TEXT PRIMARY KEY,revision INTEGER NOT NULL);
        CREATE TABLE IF NOT EXISTS local_metadata(key TEXT PRIMARY KEY,value TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS sync_state(id INTEGER PRIMARY KEY CHECK(id=1),epoch TEXT,cursor INTEGER NOT NULL);
        CREATE TABLE IF NOT EXISTS cache_records(id TEXT PRIMARY KEY,version INTEGER NOT NULL,title TEXT NOT NULL,deleted INTEGER NOT NULL,updated_at INTEGER NOT NULL,event_json TEXT);
        CREATE TABLE IF NOT EXISTS outbox(command_id TEXT PRIMARY KEY,ordinal INTEGER UNIQUE NOT NULL,entity_id TEXT NOT NULL,epoch TEXT NOT NULL,base_version INTEGER NOT NULL,action TEXT NOT NULL,payload_title TEXT,payload_event_json TEXT,state TEXT NOT NULL,attempts INTEGER NOT NULL,created_at TEXT NOT NULL,updated_at TEXT NOT NULL,error_json TEXT,receipt_json TEXT);
        CREATE INDEX IF NOT EXISTS outbox_entity ON outbox(entity_id,ordinal);
        CREATE INDEX IF NOT EXISTS outbox_state ON outbox(state);
        CREATE TABLE IF NOT EXISTS settings(key TEXT PRIMARY KEY,value_json TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS online_operations(id TEXT PRIMARY KEY,ordinal INTEGER UNIQUE NOT NULL,kind TEXT NOT NULL,status TEXT NOT NULL,operation_json TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS resolutions(command_id TEXT PRIMARY KEY);
        CREATE TABLE IF NOT EXISTS proposals(id TEXT PRIMARY KEY,ordinal INTEGER UNIQUE NOT NULL,proposal_json TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS desktop_extras(key TEXT PRIMARY KEY,value_json TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS migration_sources(filename TEXT PRIMARY KEY,sha256 TEXT NOT NULL,bytes INTEGER NOT NULL,migrated_at INTEGER NOT NULL);
        CREATE TABLE IF NOT EXISTS reminder_delivery(key TEXT PRIMARY KEY,record_id TEXT NOT NULL,fire_at INTEGER NOT NULL,status TEXT NOT NULL,record_version INTEGER NOT NULL,delivered_at INTEGER,detail TEXT);
        PRAGMA user_version=1;
        COMMIT;`);
      self.#tx(() => {
        const lock = self.db.prepare('SELECT * FROM writer_lock WHERE id=1').get();
        if (lock && alive(lock.pid)) fail('LOCAL_DATABASE_IN_USE');
        self.db.prepare('INSERT OR REPLACE INTO writer_lock VALUES(1,?,?,?)').run(process.pid, self.nonce, Date.now());
      });
      if (version < 2) await self.#upgradeSchema({ previousVersion: version, beforeSchemaCommit });
      await self.#migrate(beforeMigrationCommit, beforeGuardWrite);
      if (version < 3) await self.#upgradeDraftSchema(beforeDraftSchemaCommit);
      if (version < 4) await self.#upgradeLifeSchema(beforeLifeSchemaCommit);
      if (version < 5) await self.#upgradeBillSchema(beforeBillSchemaCommit);
      if (version < 6) await self.#upgradeChatSchema(beforeChatSchemaCommit);
      if (version < 7) await self.#upgradeAgentSchema(beforeAgentSchemaCommit);
      if (version < 8) await self.#upgradeMemorySchema(beforeMemorySchemaCommit);
      if (version < 9) await self.#upgradeAgentIdentitySchema(beforeAgentIdentitySchemaCommit);
      return self;
    } catch (error) { self.close(); throw error; }
  }
  #tx(fn) {
    this.db.exec('BEGIN IMMEDIATE');
    try { const result = fn(); this.db.exec('COMMIT'); return result; }
    catch (error) { this.db.exec('ROLLBACK'); throw error; }
  }
  #ownsLock() {
    if (this.closed || this.db.prepare('SELECT nonce FROM writer_lock WHERE id=1').get()?.nonce !== this.nonce) fail('LOCAL_DATABASE_LOCK_LOST');
  }
  async #upgradeAgentIdentitySchema(beforeCommit) {
    const name = `schema8-${randomUUID()}.sqlite`, directory = join(this.directory, 'schema-backups');
    await mkdir(directory, { recursive: true }); const path = join(directory, name);
    this.db.prepare('VACUUM INTO ?').run(path); const bytes = await readFile(path); await chmod(path, 0o400);
    const backup = { name, bytes: bytes.length, sha256: createHash('sha256').update(bytes).digest('hex') };
    await new AtomicJsonStorage(path + '.json').save({ schema: 8, created_at: Date.now(), ...backup }); await chmod(path + '.json', 0o400);
    this.#tx(() => {
      this.#ownsLock();
      this.db.exec(`
        ALTER TABLE agent_connections RENAME TO agent_legacy_connections;
        ALTER TABLE agent_entities RENAME TO agent_legacy_entities;
        ALTER TABLE agent_requests RENAME TO agent_legacy_requests;
        ALTER TABLE agent_reviews RENAME TO agent_legacy_reviews;
        CREATE TABLE agent_identities(scope TEXT NOT NULL,credential_hash TEXT NOT NULL,device_id TEXT NOT NULL,PRIMARY KEY(scope,credential_hash));
        CREATE TABLE agent_connections(scope TEXT NOT NULL,device_id TEXT NOT NULL,epoch TEXT,cursor INTEGER NOT NULL DEFAULT 0,capability_json TEXT,PRIMARY KEY(scope,device_id));
        CREATE TABLE agent_entities(scope TEXT NOT NULL,device_id TEXT NOT NULL,epoch TEXT NOT NULL,kind TEXT NOT NULL,id TEXT NOT NULL,version INTEGER NOT NULL,body_json TEXT NOT NULL,PRIMARY KEY(scope,device_id,epoch,kind,id));
        CREATE TABLE agent_requests(scope TEXT NOT NULL,device_id TEXT NOT NULL,credential_hash TEXT NOT NULL,epoch TEXT NOT NULL,request_id TEXT NOT NULL,kind TEXT NOT NULL,path TEXT NOT NULL,body_json TEXT NOT NULL,checksum TEXT NOT NULL,state TEXT NOT NULL,error TEXT,result_json TEXT,created_at INTEGER NOT NULL,PRIMARY KEY(scope,device_id,epoch,request_id));
        CREATE TABLE agent_reviews(scope TEXT NOT NULL,device_id TEXT NOT NULL,epoch TEXT NOT NULL,review_token TEXT NOT NULL,body_json TEXT NOT NULL,created_at INTEGER NOT NULL,PRIMARY KEY(scope,device_id,epoch,review_token));
      `);
      this.db.prepare('INSERT INTO schema_migrations VALUES(9,?,?)').run(Date.now(), JSON.stringify(backup));
      beforeCommit?.(); this.db.exec('PRAGMA user_version=9');
    });
  }
  async #upgradeMemorySchema(beforeCommit) {
    const name = `schema7-${randomUUID()}.sqlite`, directory = join(this.directory, 'schema-backups');
    await mkdir(directory, { recursive: true }); const path = join(directory, name);
    this.db.prepare('VACUUM INTO ?').run(path); const bytes = await readFile(path); await chmod(path, 0o400);
    const backup = { name, bytes: bytes.length, sha256: createHash('sha256').update(bytes).digest('hex') };
    await new AtomicJsonStorage(path + '.json').save({ schema: 7, created_at: Date.now(), ...backup }); await chmod(path + '.json', 0o400);
    this.#tx(() => {
      this.#ownsLock();
      this.db.exec(`
        CREATE TABLE memory_identities(scope TEXT NOT NULL,credential_hash TEXT NOT NULL,device_id TEXT NOT NULL,PRIMARY KEY(scope,credential_hash));
        CREATE TABLE memory_connections(scope TEXT NOT NULL,device_id TEXT NOT NULL,epoch TEXT,cursor INTEGER NOT NULL DEFAULT 0,capability_json TEXT,PRIMARY KEY(scope,device_id));
        CREATE TABLE memory_entities(scope TEXT NOT NULL,device_id TEXT NOT NULL,epoch TEXT NOT NULL,kind TEXT NOT NULL,id TEXT NOT NULL,version INTEGER NOT NULL,body_json TEXT NOT NULL,PRIMARY KEY(scope,device_id,epoch,kind,id));
        CREATE TABLE memory_source_messages(scope TEXT NOT NULL,device_id TEXT NOT NULL,epoch TEXT NOT NULL,message_id TEXT NOT NULL,body_json TEXT NOT NULL,PRIMARY KEY(scope,device_id,epoch,message_id));
        CREATE TABLE memory_requests(scope TEXT NOT NULL,device_id TEXT NOT NULL,epoch TEXT NOT NULL,request_id TEXT NOT NULL,kind TEXT NOT NULL,path TEXT NOT NULL,body_json TEXT NOT NULL,checksum TEXT NOT NULL,state TEXT NOT NULL,error TEXT,result_json TEXT,created_at INTEGER NOT NULL,PRIMARY KEY(scope,device_id,epoch,request_id));
        CREATE TABLE memory_reviews(scope TEXT NOT NULL,device_id TEXT NOT NULL,epoch TEXT NOT NULL,review_token TEXT NOT NULL,body_json TEXT NOT NULL,created_at INTEGER NOT NULL,PRIMARY KEY(scope,device_id,epoch,review_token));
      `);
      this.db.prepare('INSERT INTO schema_migrations VALUES(8,?,?)').run(Date.now(), JSON.stringify(backup));
      beforeCommit?.(); this.db.exec('PRAGMA user_version=8');
    });
  }
  memoryTransaction(fn) { return this.#tx(() => { this.#ownsLock(); return fn(this.db); }); }
  voiceTransaction(fn) { return this.#tx(() => { this.#ownsLock(); return fn(this.db); }); }
  async #upgradeAgentSchema(beforeCommit) {
    const name = `schema6-${randomUUID()}.sqlite`, directory = join(this.directory, 'schema-backups');
    await mkdir(directory, { recursive: true }); const path = join(directory, name);
    this.db.prepare('VACUUM INTO ?').run(path); const bytes = await readFile(path); await chmod(path, 0o400);
    const backup = { name, bytes: bytes.length, sha256: createHash('sha256').update(bytes).digest('hex') };
    await new AtomicJsonStorage(path + '.json').save({ schema: 6, created_at: Date.now(), ...backup }); await chmod(path + '.json', 0o400);
    this.#tx(() => {
      this.#ownsLock();
      this.db.exec(`
        CREATE TABLE agent_connections(scope TEXT PRIMARY KEY,epoch TEXT,cursor INTEGER NOT NULL DEFAULT 0,capability_json TEXT);
        CREATE TABLE agent_entities(scope TEXT NOT NULL,epoch TEXT NOT NULL,kind TEXT NOT NULL,id TEXT NOT NULL,version INTEGER NOT NULL,body_json TEXT NOT NULL,PRIMARY KEY(scope,epoch,kind,id));
        CREATE TABLE agent_requests(scope TEXT NOT NULL,epoch TEXT NOT NULL,request_id TEXT NOT NULL,kind TEXT NOT NULL,path TEXT NOT NULL,body_json TEXT NOT NULL,checksum TEXT NOT NULL,state TEXT NOT NULL,error TEXT,result_json TEXT,created_at INTEGER NOT NULL,PRIMARY KEY(scope,epoch,request_id));
        CREATE TABLE agent_reviews(scope TEXT NOT NULL,epoch TEXT NOT NULL,review_token TEXT NOT NULL,body_json TEXT NOT NULL,created_at INTEGER NOT NULL,PRIMARY KEY(scope,epoch,review_token));
      `);
      this.db.prepare('INSERT INTO schema_migrations VALUES(7,?,?)').run(Date.now(), JSON.stringify(backup));
      beforeCommit?.(); this.db.exec('PRAGMA user_version=7');
    });
  }
  agentTransaction(fn) { return this.#tx(() => { this.#ownsLock(); return fn(this.db); }); }
  async #upgradeChatSchema(beforeCommit) {
    const name = `schema5-${randomUUID()}.sqlite`, directory = join(this.directory, 'schema-backups');
    await mkdir(directory, { recursive: true }); const path = join(directory, name);
    this.db.prepare('VACUUM INTO ?').run(path); const bytes = await readFile(path); await chmod(path, 0o400);
    const backup = { name, bytes: bytes.length, sha256: createHash('sha256').update(bytes).digest('hex') };
    await new AtomicJsonStorage(path + '.json').save({ schema: 5, created_at: Date.now(), ...backup }); await chmod(path + '.json', 0o400);
    this.#tx(() => {
      this.#ownsLock();
      this.db.exec(`
        CREATE TABLE chat_connections(scope TEXT PRIMARY KEY,epoch TEXT,cursor INTEGER NOT NULL DEFAULT 0,providers_json TEXT,capability_json TEXT);
        CREATE TABLE chat_entities(scope TEXT NOT NULL,epoch TEXT NOT NULL,kind TEXT NOT NULL,id TEXT NOT NULL,version INTEGER NOT NULL,body_json TEXT NOT NULL,PRIMARY KEY(scope,epoch,kind,id));
        CREATE TABLE chat_drafts(scope TEXT NOT NULL,epoch TEXT NOT NULL,conversation_id TEXT NOT NULL,body_json TEXT NOT NULL,saved_at INTEGER NOT NULL,PRIMARY KEY(scope,epoch,conversation_id));
        CREATE TABLE chat_requests(scope TEXT NOT NULL,epoch TEXT NOT NULL,request_id TEXT NOT NULL,kind TEXT NOT NULL,path TEXT NOT NULL,body_json TEXT NOT NULL,state TEXT NOT NULL,error TEXT,result_json TEXT,created_at INTEGER NOT NULL,PRIMARY KEY(scope,epoch,request_id));
        CREATE TABLE chat_events(scope TEXT NOT NULL,epoch TEXT NOT NULL,run_id TEXT NOT NULL,seq INTEGER NOT NULL,event_json TEXT NOT NULL,PRIMARY KEY(scope,epoch,run_id,seq));
        CREATE TABLE chat_cursors(scope TEXT NOT NULL,epoch TEXT NOT NULL,run_id TEXT NOT NULL,cursor INTEGER NOT NULL,PRIMARY KEY(scope,epoch,run_id));
      `);
      this.db.prepare('INSERT INTO schema_migrations VALUES(6,?,?)').run(Date.now(), JSON.stringify(backup));
      beforeCommit?.(); this.db.exec('PRAGMA user_version=6');
    });
  }
  chatTransaction(fn) { return this.#tx(() => { this.#ownsLock(); return fn(this.db); }); }
  async #upgradeBillSchema(beforeCommit) {
    const name = `schema4-${randomUUID()}.sqlite`, directory = join(this.directory, 'schema-backups');
    await mkdir(directory, { recursive: true }); const path = join(directory, name);
    this.db.prepare('VACUUM INTO ?').run(path); const bytes = await readFile(path); await chmod(path, 0o400);
    const backup = { name, bytes: bytes.length, sha256: createHash('sha256').update(bytes).digest('hex') };
    await new AtomicJsonStorage(path + '.json').save({ schema: 4, created_at: Date.now(), ...backup }); await chmod(path + '.json', 0o400);
    await OfflineQueue.open({ storage: { load: async () => this.#read('queue'), save: async () => {} } });
    await ServerCache.open({ storage: { load: async () => this.#read('cache'), save: async () => {} } });
    this.#validateMeta(this.#read('meta'));
    this.#tx(() => {
      this.#ownsLock();
      this.db.exec('CREATE TABLE bill_drafts(entity_id TEXT PRIMARY KEY,storage_revision INTEGER NOT NULL,document_json TEXT NOT NULL,updated_at INTEGER NOT NULL)');
      this.db.prepare('INSERT INTO schema_migrations VALUES(5,?,?)').run(Date.now(), JSON.stringify(backup));
      beforeCommit?.(); this.db.exec('PRAGMA user_version=5');
    });
  }
  async #upgradeLifeSchema(beforeCommit) {
    const name = `schema3-${randomUUID()}.sqlite`, directory = join(this.directory, 'schema-backups');
    await mkdir(directory, { recursive: true }); const path = join(directory, name);
    this.db.prepare('VACUUM INTO ?').run(path); const bytes = await readFile(path); await chmod(path, 0o400);
    const backup = { name, bytes: bytes.length, sha256: createHash('sha256').update(bytes).digest('hex') };
    await new AtomicJsonStorage(path + '.json').save({ schema: 3, created_at: Date.now(), ...backup }); await chmod(path + '.json', 0o400);
    await OfflineQueue.open({ storage: { load: async () => this.#read('queue'), save: async () => {} } });
    await ServerCache.open({ storage: { load: async () => this.#read('cache'), save: async () => {} } });
    this.#validateMeta(this.#read('meta'));
    this.#tx(() => {
      this.#ownsLock();
      this.db.exec('CREATE TABLE life_drafts(entity_id TEXT PRIMARY KEY,storage_revision INTEGER NOT NULL,document_json TEXT NOT NULL,updated_at INTEGER NOT NULL)');
      this.db.prepare('INSERT INTO schema_migrations VALUES(4,?,?)').run(Date.now(), JSON.stringify(backup));
      beforeCommit?.(); this.db.exec('PRAGMA user_version=4');
    });
  }
  async #upgradeDraftSchema(beforeCommit) {
    const name = `schema2-${randomUUID()}.sqlite`, directory = join(this.directory, 'schema-backups');
    await mkdir(directory, { recursive: true }); const path = join(directory, name);
    this.db.prepare('VACUUM INTO ?').run(path); const bytes = await readFile(path); await chmod(path, 0o400);
    const backup = { name, bytes: bytes.length, sha256: createHash('sha256').update(bytes).digest('hex') };
    const manifestPath = path + '.json'; await new AtomicJsonStorage(manifestPath).save({ schema: 2, created_at: Date.now(), ...backup }); await chmod(manifestPath, 0o400);
    await OfflineQueue.open({ storage: { load: async () => this.#read('queue'), save: async () => {} } });
    await ServerCache.open({ storage: { load: async () => this.#read('cache'), save: async () => {} } });
    const meta=this.#read('meta');this.#validateMeta(meta);
    const checkReceipt=value=>{for(const record of [value?.record,value?.current,value?.details?.current,...(Array.isArray(value?.records)?value.records:[])])if(record&&(['type','content','content_version'].some(key=>key in record)||['id','version','title','deleted','updated_at'].every(key=>key in record)))validateRecord(record);};
    for(const row of this.#read('queue').entries)checkReceipt(row.receipt);
    for(const operation of meta.operations){checkReceipt(operation.receipt);for(const mutation of operation.body?.mutations??[])validatePayload(mutation.payload,{action:mutation.action});}
    for(const proposal of meta.proposals){checkReceipt(proposal.result);for(const mutation of proposal.mutations??[])validatePayload(mutation.payload,{action:mutation.action});}
    this.#tx(() => {
      this.#ownsLock(); this.db.exec('CREATE TABLE drafts(entity_id TEXT PRIMARY KEY,storage_revision INTEGER NOT NULL,document_json TEXT NOT NULL,updated_at INTEGER NOT NULL)');
      this.db.prepare('INSERT INTO schema_migrations VALUES(3,?,?)').run(Date.now(), JSON.stringify(backup));
      beforeCommit?.(); this.db.exec('PRAGMA user_version=3');
    });
  }
  async #upgradeSchema({ previousVersion, beforeSchemaCommit }) {
    let backup = null;
    if (previousVersion === 1) {
      const name = `schema1-${randomUUID()}.sqlite`, directory = join(this.directory, 'schema-backups');
      await mkdir(directory, { recursive: true }); const path = join(directory, name);
      this.db.prepare('VACUUM INTO ?').run(path);
      const bytes = await readFile(path); await chmod(path, 0o400);
      backup = { name, bytes: bytes.length, sha256: createHash('sha256').update(bytes).digest('hex') };
      const manifestPath = join(directory, `${name}.json`);
      await new AtomicJsonStorage(manifestPath).save({ schema: 1, created_at: Date.now(), ...backup }); await chmod(manifestPath, 0o400);
      await this.#validateLegacySqlite();
    }
    this.#tx(() => {
      this.#ownsLock();
      this.db.exec(`ALTER TABLE outbox ADD COLUMN command_json TEXT;
        ALTER TABLE outbox ADD COLUMN command_hash TEXT;
        ALTER TABLE cache_records ADD COLUMN record_json TEXT;
        ALTER TABLE cache_records ADD COLUMN record_type TEXT;
        CREATE TABLE schema_migrations(version INTEGER PRIMARY KEY,completed_at INTEGER NOT NULL,backup_json TEXT);`);
      for (const row of this.db.prepare('SELECT * FROM outbox').all()) {
        const command = legacyCommand(row);
        this.db.prepare('UPDATE outbox SET command_json=?,command_hash=? WHERE command_id=?').run(JSON.stringify(command), commandChecksum(command), row.command_id);
      }
      for (const row of this.db.prepare('SELECT * FROM cache_records').all()) {
        const record = legacyRecord(row);
        this.db.prepare('UPDATE cache_records SET record_json=?,record_type=? WHERE id=?').run(JSON.stringify(record), record.event ? 'event' : 'basic', row.id);
      }
      this.db.prepare('INSERT INTO schema_migrations VALUES(2,?,?)').run(Date.now(), json(backup));
      beforeSchemaCommit?.(); this.db.exec('PRAGMA user_version=2');
    });
  }
  async #validateLegacySqlite() {
    const rows = this.db.prepare('SELECT * FROM outbox ORDER BY ordinal').all();
    const queue = { schema_version: 1, entries: rows.map(row => ({ command: legacyCommand(row), state: row.state, attempts: row.attempts, created_at: row.created_at, updated_at: row.updated_at, last_error: parse(row.error_json) ?? null, receipt: parse(row.receipt_json) ?? null })) };
    await OfflineQueue.open({ storage: { load: async () => structuredClone(queue), save: async () => {} } });
    const records = this.db.prepare('SELECT * FROM cache_records ORDER BY id').all().map(legacyRecord);
    const state = this.db.prepare('SELECT epoch,cursor FROM sync_state WHERE id=1').get();
    if (!state && records.length) fail('INVALID_CACHE_FILE');
    await ServerCache.open({ storage: { load: async () => ({ schema_version: 1, ...(state ?? { epoch: null, cursor: 0 }), records }), save: async () => {} } });
    const initialized = this.db.prepare("SELECT 1 FROM revisions WHERE name='meta'").get();
    const meta = initialized ? this.#read('meta') : DEFAULT_META; this.#validateMeta(meta);
    const receipt = value => {
      if (!value) return;
      for (const record of [value.record, value.current, value.details?.current, ...(Array.isArray(value.records) ? value.records : [])]) {
        if (record && (['type', 'content', 'content_version'].some(key => key in record) || ['id', 'version', 'title', 'deleted', 'updated_at'].every(key => key in record))) validateRecord(record);
      }
    };
    for (const entry of queue.entries) receipt(entry.receipt);
    for (const operation of meta.operations) {
      receipt(operation.receipt);
      for (const mutation of operation.body?.mutations ?? []) validatePayload(mutation.payload, { action: mutation.action });
    }
    for (const proposal of meta.proposals) for (const mutation of proposal.mutations ?? []) validatePayload(mutation.payload, { action: mutation.action });
  }
  async #migrate(beforeCommit, beforeGuardWrite) {
    const imported = this.db.prepare("SELECT value FROM local_metadata WHERE key='legacy_json_import'").get();
    if (imported) { await this.#finishGuards(JSON.parse(imported.value), beforeGuardWrite); return; }
    if (this.db.prepare("SELECT 1 FROM local_metadata WHERE key='legacy_json_migrated'").get()) fail('LEGACY_MIGRATION_FORMAT_UNSUPPORTED');
    const sources = [], migrationId = randomUUID(), backupDirectory = join(this.directory, 'legacy-v1', migrationId);
    const load = async (filename, fallback) => {
      let bytes;
      try { bytes = await readFile(join(this.directory, filename)); }
      catch (error) { if (error.code === 'ENOENT') { sources.push({ filename, present: false }); return structuredClone(fallback); } throw error; }
      const value = JSON.parse(bytes.toString('utf8'));
      sources.push({ filename, present: true, sha256: createHash('sha256').update(bytes).digest('hex'), bytes: bytes.length, originalBytes: bytes }); return value;
    };
    let queue = await load('outbox.json', { schema_version: 1, entries: [] });
    const cache = await load('server-cache.json', { schema_version: 1, epoch: null, cursor: 0, records: [] });
    const meta = await load('desktop.json', DEFAULT_META);
    // Validate in memory before publishing any migrated row; legacy files are never modified.
    await OfflineQueue.open({ storage: { load: async () => structuredClone(queue), save: async next => { queue = structuredClone(next); } } });
    await ServerCache.open({ storage: { load: async () => structuredClone(cache), save: async () => fail('UNEXPECTED_MIGRATION_WRITE') } });
    this.#validateMeta(meta);
    await mkdir(backupDirectory, { recursive: true });
    for (const source of sources) if (source.present) {
      const path = join(backupDirectory, source.filename), handle = await open(path, 'wx', 0o600);
      try { await handle.writeFile(source.originalBytes); await handle.sync(); } finally { await handle.close(); }
      await chmod(path, 0o400);
    }
    const manifest = { id: migrationId, imported_at: Date.now(), files: sources.map(({ originalBytes, ...source }) => source) };
    this.#tx(() => {
      this.#ownsLock();
      this.#write('queue', queue); this.#write('cache', cache); this.#write('meta', meta);
      for (const name of ['queue', 'cache', 'meta']) this.db.prepare('INSERT INTO revisions VALUES(?,0)').run(name);
      for (const source of sources) if (source.present) this.db.prepare('INSERT INTO migration_sources VALUES(?,?,?,?)').run(source.filename, source.sha256, source.bytes, Date.now());
      this.db.prepare('INSERT INTO local_metadata VALUES(?,?)').run('legacy_json_import', JSON.stringify(manifest));
      beforeCommit?.();
    });
    await this.#finishGuards(manifest, beforeGuardWrite);
  }
  async #finishGuards(manifest, beforeGuardWrite) {
    if (!/^[a-f0-9-]{36}$/.test(manifest.id) || !Array.isArray(manifest.files) || manifest.files.length !== 3 || new Set(manifest.files.map(source => source.filename)).size !== 3) fail('INVALID_MIGRATION_MANIFEST');
    for (const source of manifest.files) {
      if (!['outbox.json', 'server-cache.json', 'desktop.json'].includes(source.filename)) fail('INVALID_MIGRATION_MANIFEST');
      if (source.present) {
        const backupPath = join(this.directory, 'legacy-v1', manifest.id, source.filename), backupBytes = await readFile(backupPath);
        if (backupBytes.length !== source.bytes || createHash('sha256').update(backupBytes).digest('hex') !== source.sha256) fail('LEGACY_BACKUP_CHECKSUM_MISMATCH');
        await chmod(backupPath, 0o400);
      }
      let bytes, current;
      try { bytes = await readFile(join(this.directory, source.filename)); } catch (error) { if (error.code !== 'ENOENT') throw error; }
      if (bytes) { try { current = JSON.parse(bytes.toString('utf8')); } catch { /* A changed legacy file must never be overwritten. */ } }
      if (current?.migration_id === manifest.id && current.schema_version === 2147483647 && current.version === 2147483647) continue;
      const unchanged = source.present ? bytes && createHash('sha256').update(bytes).digest('hex') === source.sha256 : !bytes;
      if (!unchanged) fail('LEGACY_CHANGED_AFTER_MIGRATION');
      try {
        beforeGuardWrite?.(source.filename);
        await new AtomicJsonStorage(join(this.directory, source.filename)).save({ schema_version: 2147483647, version: 2147483647, migration_id: manifest.id,
          message: '此设备的数据已迁移至 desktop.sqlite。旧版客户端不可继续读写；原始文件保存在 legacy-v1 只读备份。' });
      } catch { fail('MIGRATION_GUARD_INCOMPLETE'); }
    }
    this.#tx(() => {
      this.#ownsLock(); this.db.prepare('INSERT OR IGNORE INTO local_metadata VALUES(?,?)').run('legacy_json_migrated', JSON.stringify({ status: 'complete', completed_at: Date.now(), migration_id: manifest.id }));
    });
  }
  #validateMeta(meta) {
    if (!meta || meta.version !== 1 || !meta.settings || !Array.isArray(meta.operations) || !Array.isArray(meta.resolutions) || !Array.isArray(meta.proposals)) fail('INVALID_DESKTOP_FILE');
    validateBaseUrl(meta.settings.baseUrl);
    if (meta.operations.some(row => !row || typeof row.id !== 'string' || typeof row.kind !== 'string' || typeof row.status !== 'string')) fail('INVALID_DESKTOP_FILE');
    if (meta.proposals.some(row => !row || typeof row.id !== 'string') || meta.resolutions.some(id => typeof id !== 'string')) fail('INVALID_DESKTOP_FILE');
  }
  #read(name) {
    if (name === 'queue') return { schema_version: 1, entries: this.db.prepare('SELECT * FROM outbox ORDER BY ordinal').all().map(row => ({
      command: this.#readCommand(row),
      state: row.state, attempts: row.attempts, created_at: row.created_at, updated_at: row.updated_at, last_error: parse(row.error_json) ?? null, receipt: parse(row.receipt_json) ?? null
    })) };
    if (name === 'cache') {
      const state = this.db.prepare('SELECT epoch,cursor FROM sync_state WHERE id=1').get();
      return { schema_version: 1, ...state, records: this.db.prepare('SELECT * FROM cache_records ORDER BY id').all().map(row => JSON.parse(row.record_json)) };
    }
    if (name === 'meta') return {
      ...Object.fromEntries(this.db.prepare('SELECT * FROM desktop_extras').all().map(row => [row.key, parse(row.value_json)])), version: 1,
      settings: Object.fromEntries(this.db.prepare('SELECT * FROM settings').all().map(row => [row.key, parse(row.value_json)])),
      operations: this.db.prepare('SELECT operation_json FROM online_operations ORDER BY ordinal').all().map(row => parse(row.operation_json)),
      resolutions: this.db.prepare('SELECT command_id FROM resolutions').all().map(row => row.command_id),
      proposals: this.db.prepare('SELECT proposal_json FROM proposals ORDER BY ordinal').all().map(row => parse(row.proposal_json))
    };
    fail('INVALID_LOCAL_STORE');
  }
  #write(name, document) {
    if (name === 'queue') {
      const originals = new Map(this.db.prepare('SELECT command_id,command_json,command_hash FROM outbox').all().map(row => [row.command_id, row]));
      for (const row of document.entries) {
        const original = originals.get(row.command.command_id);
        if (original && original.command_hash !== commandChecksum(row.command)) fail('IMMUTABLE_COMMAND_CHANGED');
      }
      this.db.exec('DELETE FROM outbox');
      const insert = this.db.prepare('INSERT INTO outbox VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)');
      document.entries.forEach((row, index) => insert.run(row.command.command_id, index, row.command.entity_id, row.command.epoch, row.command.base_version, row.command.action,
        row.command.payload.title ?? null, json(row.command.payload.event), row.state, row.attempts, row.created_at, row.updated_at, json(row.last_error), json(row.receipt), originals.get(row.command.command_id)?.command_json ?? JSON.stringify(row.command), commandChecksum(row.command)));
    } else if (name === 'cache') {
      this.db.exec('DELETE FROM cache_records');
      const insert = this.db.prepare('INSERT INTO cache_records VALUES(?,?,?,?,?,?,?,?)');
      for (const row of document.records) insert.run(row.id, row.version, row.title, row.deleted ? 1 : 0, row.updated_at, json(row.event), JSON.stringify(row), row.type ?? (row.event ? 'event' : 'basic'));
      this.db.prepare('INSERT OR REPLACE INTO sync_state VALUES(1,?,?)').run(document.epoch, document.cursor);
    } else if (name === 'meta') {
      this.#validateMeta(document);
      this.db.exec('DELETE FROM settings; DELETE FROM online_operations; DELETE FROM resolutions; DELETE FROM proposals; DELETE FROM desktop_extras;');
      for (const [key, value] of Object.entries(document.settings)) this.db.prepare('INSERT INTO settings VALUES(?,?)').run(key, json(value));
      document.operations.forEach((row, index) => this.db.prepare('INSERT INTO online_operations VALUES(?,?,?,?,?)').run(row.id, index, row.kind, row.status, json(row)));
      for (const id of new Set(document.resolutions)) this.db.prepare('INSERT INTO resolutions VALUES(?)').run(id);
      document.proposals.forEach((row, index) => this.db.prepare('INSERT INTO proposals VALUES(?,?,?)').run(row.id, index, json(row)));
      for (const [key, value] of Object.entries(document)) if (!['version', 'settings', 'operations', 'resolutions', 'proposals'].includes(key)) this.db.prepare('INSERT INTO desktop_extras VALUES(?,?)').run(key, json(value));
    } else fail('INVALID_LOCAL_STORE');
  }
  #readCommand(row) {
    const command = JSON.parse(row.command_json);
    if (commandChecksum(command) !== row.command_hash || command.command_id !== row.command_id || command.entity_id !== row.entity_id || command.epoch !== row.epoch || command.base_version !== row.base_version || command.action !== row.action) fail('LOCAL_COMMAND_CHECKSUM_MISMATCH');
    return command;
  }
  adapter(name) {
    let revision;
    return {
      load: async () => {
        this.#ownsLock();
        return this.#tx(() => { revision = this.db.prepare('SELECT revision FROM revisions WHERE name=?').get(name)?.revision; if (revision === undefined) fail('INVALID_LOCAL_STORE'); return this.#read(name); });
      },
      ...(name === 'cache' ? {saveDelta: async (delta, expected) => {
        if (revision === undefined) fail('LOCAL_STORE_NOT_LOADED');
        if (!delta || typeof delta.epoch !== 'string' || !delta.epoch || !Number.isSafeInteger(delta.cursor) || delta.cursor < expected.cursor || !Array.isArray(delta.records)) fail('INVALID_LOCAL_CACHE_DELTA');
        const ids=new Set();for(const row of delta.records){validateRecord(row);if(ids.has(row.id))fail('INVALID_LOCAL_CACHE_DELTA');ids.add(row.id);}
        this.#tx(() => {
          this.#ownsLock();
          const current=this.db.prepare('SELECT epoch,cursor FROM sync_state WHERE id=1').get();
          if(current.epoch!==expected.epoch||current.cursor!==expected.cursor||(current.epoch!==null&&delta.epoch!==current.epoch))fail('LOCAL_STATE_STALE');
          const changed=this.db.prepare('UPDATE revisions SET revision=revision+1 WHERE name=? AND revision=?').run(name,revision);
          if(changed.changes!==1)fail('LOCAL_STATE_STALE');
          const insert=this.db.prepare('INSERT INTO cache_records(id,version,title,deleted,updated_at,event_json,record_json,record_type) VALUES(?,?,?,?,?,?,?,?) ON CONFLICT(id) DO UPDATE SET version=excluded.version,title=excluded.title,deleted=excluded.deleted,updated_at=excluded.updated_at,event_json=excluded.event_json,record_json=excluded.record_json,record_type=excluded.record_type');
          for(const row of delta.records)insert.run(row.id,row.version,row.title,Number(row.deleted),row.updated_at,json(row.event),json(row),row.type??(row.event?'event':'basic'));
          this.db.prepare('UPDATE sync_state SET epoch=?,cursor=? WHERE id=1').run(delta.epoch,delta.cursor);
        });revision++;
      }} : {}),
      save: async document => {
        if (revision === undefined) fail('LOCAL_STORE_NOT_LOADED');
        this.#tx(() => {
          this.#ownsLock();
          const changed = this.db.prepare('UPDATE revisions SET revision=revision+1 WHERE name=? AND revision=?').run(name, revision);
          if (changed.changes !== 1) fail('LOCAL_STATE_STALE');
          this.#write(name, document);
        });
        revision++;
      }
    };
  }
  migrationInfo() { return { schema: this.db.prepare('PRAGMA user_version').get().user_version, completed: Boolean(this.db.prepare("SELECT 1 FROM local_metadata WHERE key='legacy_json_migrated'").get()), manifest: JSON.parse(this.db.prepare("SELECT value FROM local_metadata WHERE key='legacy_json_import'").get().value), sources: this.db.prepare('SELECT * FROM migration_sources').all() }; }
  getDraft(id) { const row = this.db.prepare('SELECT * FROM drafts WHERE entity_id=?').get(id); return row ? { id: row.entity_id, storageRevision: row.storage_revision, updatedAt: row.updated_at, document: JSON.parse(row.document_json) } : null; }
  listDrafts() { return this.db.prepare('SELECT entity_id FROM drafts ORDER BY updated_at DESC,entity_id').all().map(row => this.getDraft(row.entity_id)); }
  lifeDraftStorage() {
    const getDraft = id => { const row = this.db.prepare('SELECT * FROM life_drafts WHERE entity_id=?').get(id); return row ? { id: row.entity_id, storageRevision: row.storage_revision, updatedAt: row.updated_at, document: JSON.parse(row.document_json) } : null; };
    return { getDraft, listDrafts: () => this.db.prepare('SELECT entity_id FROM life_drafts ORDER BY updated_at DESC,entity_id').all().map(row => getDraft(row.entity_id)),
      writeDraft: (id, document, expectedRevision) => {
        this.#tx(() => {
          this.#ownsLock(); const existing = this.db.prepare('SELECT storage_revision FROM life_drafts WHERE entity_id=?').get(id);
          if ((existing?.storage_revision ?? 0) !== expectedRevision) fail('LOCAL_DRAFT_STALE');
          this.db.prepare('INSERT INTO life_drafts VALUES(?,?,?,?) ON CONFLICT(entity_id) DO UPDATE SET storage_revision=excluded.storage_revision,document_json=excluded.document_json,updated_at=excluded.updated_at').run(id, expectedRevision + 1, JSON.stringify(document), Date.now());
        }); return getDraft(id);
      } };
  }
  billDraftStorage() {
    const getDraft = id => { const row = this.db.prepare('SELECT * FROM bill_drafts WHERE entity_id=?').get(id); return row ? { id: row.entity_id, storageRevision: row.storage_revision, updatedAt: row.updated_at, document: JSON.parse(row.document_json) } : null; };
    return { getDraft, listDrafts: () => this.db.prepare('SELECT entity_id FROM bill_drafts ORDER BY updated_at DESC,entity_id').all().map(row => getDraft(row.entity_id)),
      writeDraft: (id, document, expectedRevision) => {
        this.#tx(() => {
          this.#ownsLock(); const existing = this.db.prepare('SELECT storage_revision FROM bill_drafts WHERE entity_id=?').get(id);
          if ((existing?.storage_revision ?? 0) !== expectedRevision) fail('LOCAL_DRAFT_STALE');
          this.db.prepare('INSERT INTO bill_drafts VALUES(?,?,?,?) ON CONFLICT(entity_id) DO UPDATE SET storage_revision=excluded.storage_revision,document_json=excluded.document_json,updated_at=excluded.updated_at').run(id, expectedRevision + 1, JSON.stringify(document), Date.now());
        }); return getDraft(id);
      } };
  }
  writeDraft(id, document, expectedRevision) {
    this.#tx(() => {
      this.#ownsLock(); const existing = this.db.prepare('SELECT storage_revision FROM drafts WHERE entity_id=?').get(id);
      if ((existing?.storage_revision ?? 0) !== expectedRevision) fail('LOCAL_DRAFT_STALE');
      this.db.prepare('INSERT INTO drafts VALUES(?,?,?,?) ON CONFLICT(entity_id) DO UPDATE SET storage_revision=excluded.storage_revision,document_json=excluded.document_json,updated_at=excluded.updated_at').run(id, expectedRevision + 1, JSON.stringify(document), Date.now());
    });
    return this.getDraft(id);
  }
  claimReminder(alarm, status = 'sending') {
    return this.#tx(() => { this.#ownsLock(); return this.db.prepare('INSERT OR IGNORE INTO reminder_delivery VALUES(?,?,?,?,?,?,?)')
      .run(alarm.id, alarm.entity_id, alarm.fire_at, status, alarm.version, null, null).changes === 1; });
  }
  finishReminder(key, status, detail = null) {
    this.#tx(() => { this.#ownsLock(); this.db.prepare('UPDATE reminder_delivery SET status=?,delivered_at=?,detail=? WHERE key=?').run(status, status === 'shown' ? Date.now() : null, detail, key); });
  }
  recentReminders(limit = 50) { return this.db.prepare('SELECT * FROM reminder_delivery ORDER BY fire_at DESC LIMIT ?').all(limit); }
  pendingReminders() { return this.db.prepare("SELECT * FROM reminder_delivery WHERE status='pending' ORDER BY fire_at,key LIMIT 5000").all(); }
  pendingReminderCount() { return this.db.prepare("SELECT COUNT(*) AS n FROM reminder_delivery WHERE status='pending'").get().n; }
  takeReminder(key) { return this.#tx(() => { this.#ownsLock(); return this.db.prepare("UPDATE reminder_delivery SET status='sending' WHERE key=? AND status='pending'").run(key).changes === 1; }); }
  recoverReminderClaims() { this.#tx(() => { this.#ownsLock(); this.db.exec("UPDATE reminder_delivery SET status='uncertain',detail='PROCESS_INTERRUPTED' WHERE status='sending'"); }); }
  retryReminder(key, allowUncertain = false) {
    this.#tx(() => {
      this.#ownsLock(); const row = this.db.prepare('SELECT status FROM reminder_delivery WHERE key=?').get(key);
      if (!row || !(row.status === 'failed' || (allowUncertain && row.status === 'uncertain'))) fail('REMINDER_RETRY_CONFIRM_REQUIRED');
      this.db.prepare("UPDATE reminder_delivery SET status='pending',detail=NULL WHERE key=?").run(key);
    });
  }
  close() {
    if (this.closed || !this.db) return;
    try { this.db.prepare('DELETE FROM writer_lock WHERE id=1 AND nonce=?').run(this.nonce); } catch { /* A newer schema or failed open may not have a lock table. */ }
    this.db.close(); this.closed = true;
  }
}
