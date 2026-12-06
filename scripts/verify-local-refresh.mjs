/** Verify a row-preserving backend compatibility upgrade against its snapshot. */
import assert from 'node:assert/strict';
import { DatabaseSync } from 'node:sqlite';
import { createHash } from 'node:crypto';
import { existsSync, mkdirSync, readFileSync, writeFileSync } from 'node:fs';
import { join, resolve } from 'node:path';

const [manifestFile, expectedVersion = '0.5.0-alpha.1'] = process.argv.slice(2);
const isChat = expectedVersion === '0.6.0-alpha.1', isAgent=expectedVersion==='0.6.0-alpha.2', isMemory=expectedVersion==='0.6.0-alpha.3', isIntegration=expectedVersion==='0.6.0-alpha.4', isVoice=expectedVersion==='0.7.0-alpha.1', oldSchema = isVoice?9:isIntegration?8:isMemory?7:isAgent?6:isChat ? 5 : 4, newSchema = isVoice?10:isIntegration?9:isMemory?8:isAgent?7:isChat ? 6 : 5;
assert(manifestFile, 'Usage: node scripts/verify-local-refresh.mjs <snapshot-manifest> [expected-version]');
assert.match(expectedVersion, /^\d+\.\d+\.\d+(?:-[a-z0-9.]+)?$/);
const data = resolve('foundation/data'), before = JSON.parse(readFileSync(resolve(manifestFile), 'utf8'));
assert.equal(before.kind, 'jingjing-preupgrade-snapshot');
assert(!existsSync(join(before.destination, '.snapshot-incomplete')));
const backupPath = join(before.destination, before.database.file);
assert.equal(createHash('sha256').update(readFileSync(backupPath)).digest('hex'), before.database.sha256);
const old = new DatabaseSync(backupPath, { readOnly: true }), current = new DatabaseSync(join(data, 'jingjing.sqlite'), { readOnly: true });
let checks, tables;
try {
  assert.equal(old.prepare('PRAGMA user_version').get().user_version, oldSchema);
  assert.equal(current.prepare('PRAGMA user_version').get().user_version, newSchema);
  assert.equal(current.prepare('PRAGMA integrity_check').get().integrity_check, 'ok');
  const inventory = db => db.prepare("SELECT name,sql FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%' ORDER BY name").all();
  const oldNames = new Set(inventory(old).map(row => row.name));
  assert.deepEqual(inventory(current).filter(row => oldNames.has(row.name)), inventory(old));
  const added = inventory(current).filter(row => !oldNames.has(row.name)).map(row => row.name);
  assert.deepEqual(added, isVoice?['voice_requests','voice_tasks']:isIntegration?[]:isMemory?['memory_changes','memory_entities','memory_jobs','memory_requests']:isAgent?['agent_changes','agent_entities','agent_requests']:isChat ? ['chat_changes','chat_conversations','chat_events','chat_messages','chat_requests','chat_runs'] : ['bill_batch_refs','bill_decisions','bill_effects','bill_imports','bill_links','bill_requests','bill_revisions','bill_rows']);
  for (const table of added) if(!isMemory||['memory_jobs','memory_requests'].includes(table)) assert.equal(current.prepare(`SELECT COUNT(*) AS n FROM ${table}`).get().n, 0);
  if(isMemory){const entities=current.prepare('SELECT kind,json FROM memory_entities').all();assert.equal(entities.length,4);assert.deepEqual(entities.map(e=>e.kind).sort(),['persona','settings','skill','skill']);assert(entities.filter(e=>e.kind==='skill').every(e=>!JSON.parse(e.json).enabled));assert.equal(current.prepare('SELECT COUNT(*) n FROM memory_changes').get().n,4);}
  tables = inventory(old).map(row => row.name);
  for (const table of tables) {
    assert.match(table, /^[a-z_]+$/);
    const rows = db => db.prepare(`SELECT * FROM ${table}${table === 'metadata' && !isIntegration && !isVoice ? (isMemory?" WHERE key<>'memory_sequence'":isAgent?" WHERE key<>'agent_sequence'":isChat ? " WHERE key<>'chat_sequence'" : " WHERE key<>'bill_ledger_revision'") : ''}`).all().map(row => JSON.stringify(row)).sort();
    assert.deepEqual(rows(current), rows(old), `${table} changed during refresh`);
  }
  for (const file of before.attachments) {
    const contents = readFileSync(join(data, 'attachments/objects', file.id));
    assert.equal(contents.length, file.size);
    assert.equal(createHash('sha256').update(contents).digest('hex'), file.id);
  }
  if(!isMemory&&!isIntegration&&!isVoice)assert.equal(current.prepare(isAgent?"SELECT value FROM metadata WHERE key='agent_sequence'":isChat ? "SELECT value FROM metadata WHERE key='chat_sequence'" : "SELECT value FROM metadata WHERE key='bill_ledger_revision'").get().value,'0');
  checks = { snapshot_integrity: true, database_integrity: true, legacy_rows_unchanged: true, [isVoice?'two_empty_voice_tables_added':isIntegration?'no_tables_added_or_removed':isMemory?'four_memory_tables_with_default_persona_settings_disabled_skills':isAgent?'three_empty_agent_tables_added':isChat ? 'six_empty_chat_tables_added' : 'eight_empty_billing_tables_added']: true, [isVoice||isIntegration?'all_existing_sequences_preserved':isMemory?'no_memory_jobs_or_owner_requests_generated':isAgent?'new_agent_sequence_zero':isChat ? 'new_chat_sequence_zero' : 'new_ledger_revision_zero']: true, attachments_unchanged: true };
} finally { old.close(); current.close(); }
const credentials = JSON.parse(readFileSync(join(data, 'owner.credentials.local.json'), 'utf8'));
const baseUrl = 'http://127.0.0.1:4180', signal = () => AbortSignal.timeout(10000);
const response = await fetch(baseUrl + '/v1/records', { signal: signal(), headers: { Authorization: `Bearer ${credentials.token}`, 'X-Jingjing-Protocol': '4' } });
assert.equal(response.status, 200); await response.json();
const rejected = await fetch(baseUrl + '/v1/records', { signal: signal(), headers: { Authorization: `Bearer ${credentials.token}` } });
assert.equal(rejected.status, 426); assert.equal((await rejected.json()).error, 'CLIENT_UPGRADE_REQUIRED');
const protocol2 = await fetch(baseUrl + '/v1/records', { signal: signal(), headers: { Authorization: `Bearer ${credentials.token}`, 'X-Jingjing-Protocol': '3' } });
assert.equal(protocol2.status, 426); assert.equal((await protocol2.json()).error, 'CLIENT_UPGRADE_REQUIRED');
const health = await (await fetch(baseUrl + '/health', { signal: signal() })).json();
assert.equal(health.version, expectedVersion); assert.equal(health.schema, newSchema); assert.equal(health.protocol_version, 4);
if(isChat){const capabilities=await (await fetch(baseUrl+'/v1/capabilities',{signal:signal(),headers:{Authorization:`Bearer ${credentials.token}`,'X-Jingjing-Protocol':'4'}})).json();assert.equal(capabilities.chat.version,1);const providers=await (await fetch(baseUrl+'/v1/chat/providers?epoch='+before.source_epoch,{signal:signal(),headers:{Authorization:`Bearer ${credentials.token}`,'X-Jingjing-Protocol':'4'}})).json();assert.deepEqual(providers.providers,[]);checks.chat_capability_and_unconfigured_providers=true;}
if(isAgent){const capabilities=await (await fetch(baseUrl+'/v1/capabilities',{signal:signal(),headers:{Authorization:`Bearer ${credentials.token}`,'X-Jingjing-Protocol':'4'}})).json();assert.equal(capabilities.chat.version,2);assert.equal(capabilities.agent.version,1);assert.equal(capabilities.chat.tools,true);checks.chat2_agent1_capabilities=true;}
if(isMemory){const c=await (await fetch(baseUrl+'/v1/capabilities',{signal:signal()})).json();assert.equal(c.chat.version,2);assert.equal(c.agent.version,2);assert.equal(c.memory.version,1);checks.chat2_agent2_memory1_capabilities=true;}
if(isIntegration||isVoice){const c=await (await fetch(baseUrl+'/v1/capabilities',{signal:signal()})).json();assert.equal(c.chat.version,2);assert.equal(c.agent.version,3);assert.equal(c.memory.version,1);checks.chat2_agent3_memory1_capabilities=true;if(isVoice){assert.equal(c.voice.version,1);checks.voice1_capability=true;}}
const report = { verified_at: new Date().toISOString(), version: expectedVersion, from_schema: oldSchema, to_schema: newSchema,
  checks: { ...checks, existing_credentials_work: true, old_protocol_rejected: true }, tables,
  source_counts: before.counts, backup: before.destination,
  scope: isVoice?'Actual schema9-to10 with two empty voice tables; all prior tables, rows, metadata, sequences, devices, epoch and attachments unchanged. No audio or automatic ASR task created. Populated history migrations separately verified.':isIntegration?'Actual schema8-to9 compatibility fence with all existing tables, rows, sequences, epoch, devices and attachments unchanged. Rich history migrations are separately tested.':isMemory?'Actual local schema7-to8; all old rows and attachment bytes retained. Memory tables contain only package metadata/settings; no extracted facts or jobs. Old Agent clients need agent2 support. Synthetic populated-history migration tested separately.':isAgent?'Actual local backend schema6-to7; existing business/chat rows and attachment bytes retained. Three empty Agent tables plus agent_sequence=0 added; HTTP4 business remains compatible, Agent chat requires chat2/agent1. Populated synthetic histories are tested separately.':isChat ? 'Actual local backend schema5-to6; HTTP protocol4 remains compatible for old business. All old rows/attachment bytes preserved; six empty chat tables plus chat_sequence=0 added. Empty business data is not populated migration proof; synthetic histories covered separately.' : 'Actual local backend schema4-to5 / protocol3-to4 upgrade; all legacy rows and attachment bytes match the pre-start snapshot. Exactly eight empty billing tables and bill_ledger_revision=0 were added. Populated synthetic migration histories are tested separately.' };
const output = resolve('foundation/evidence', expectedVersion); mkdirSync(output, { recursive: true });
writeFileSync(join(output, 'local-refresh.json'), JSON.stringify(report, null, 2) + '\n');
console.log(JSON.stringify(report));
