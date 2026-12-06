import test from 'node:test';
import assert from 'node:assert/strict';
import {DatabaseSync} from 'node:sqlite';
import {createHash} from 'node:crypto';
import {mkdir,mkdtemp,readFile} from 'node:fs/promises';
import {join} from 'node:path';
import {LocalDatabase,commandChecksum} from '../local-database.mjs';
import {LocalDatabase as SchemaEight} from './fixtures/sqlite-v8.mjs';

test('schema8 identity migration preserves unbound Agent journals byte-for-byte in isolated legacy tables and rolls back atomically',async()=>{
 const parent=new URL('../.test-data/agent-identity/',import.meta.url);await mkdir(parent,{recursive:true});const root=await mkdtemp(new URL('case-',parent)),old=await SchemaEight.open({directory:root}),scope='http://127.0.0.1:4180',epoch='original-epoch',body={epoch,request_id:'original-intent',proposal_version:1,review_hash:'a'.repeat(64),decision:'confirm'},path='/v1/agent/proposals/original/decision';
 old.db.prepare('INSERT INTO agent_connections VALUES(?,?,?,?)').run(scope,epoch,42,'{"chat":2,"agent":2}');old.db.prepare('INSERT INTO agent_requests VALUES(?,?,?,?,?,?,?,?,?,?,?)').run(scope,epoch,body.request_id,'decision',path,JSON.stringify(body),commandChecksum({scope,epoch,path,body}),'uncertain','ACK_LOST',null,1);old.db.prepare('INSERT INTO agent_reviews VALUES(?,?,?,?,?)').run(scope,epoch,'old-review',JSON.stringify({complete_original_preview:'完整原核对内容'}),1);
 const tables=['agent_connections','agent_entities','agent_requests','agent_reviews'],before=Object.fromEntries(tables.map(name=>[name,old.db.prepare('SELECT * FROM '+name).all().map(r=>({...r}))]));old.close();
 await assert.rejects(LocalDatabase.open({directory:root,beforeAgentIdentitySchemaCommit(){throw Error('IDENTITY_MIGRATION_STOP');}}),/IDENTITY_MIGRATION_STOP/);const rolled=await SchemaEight.open({directory:root});assert.equal(rolled.migrationInfo().schema,8);for(const name of tables)assert.deepEqual(rolled.db.prepare('SELECT * FROM '+name).all().map(r=>({...r})),before[name]);rolled.close();
 const current=await LocalDatabase.open({directory:root});assert.equal(current.migrationInfo().schema,9);for(const name of tables){assert.deepEqual(current.db.prepare('SELECT * FROM '+name.replace('agent_','agent_legacy_')).all().map(r=>({...r})),before[name]);assert.equal(current.db.prepare('SELECT COUNT(*) AS n FROM '+name).get().n,0);}assert.equal(current.db.prepare('SELECT COUNT(*) AS n FROM agent_identities').get().n,0);
 const backup=JSON.parse(current.db.prepare('SELECT backup_json FROM schema_migrations WHERE version=9').get().backup_json),bytes=await readFile(join(root,'schema-backups',backup.name));assert.equal(createHash('sha256').update(bytes).digest('hex'),backup.sha256);const saved=new DatabaseSync(join(root,'schema-backups',backup.name),{readOnly:true});assert.equal(saved.prepare('PRAGMA user_version').get().user_version,8);assert.equal(saved.prepare('SELECT body_json FROM agent_requests').get().body_json,JSON.stringify(body));saved.close();current.close();await assert.rejects(SchemaEight.open({directory:root}),/LOCAL_SCHEMA_TOO_NEW/);
});
