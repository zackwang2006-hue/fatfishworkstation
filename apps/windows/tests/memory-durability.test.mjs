import test from 'node:test';
import assert from 'node:assert/strict';
import {DatabaseSync} from 'node:sqlite';
import {createHash} from 'node:crypto';
import {mkdir,mkdtemp,readFile,writeFile} from 'node:fs/promises';
import {join} from 'node:path';
import {LocalDatabase,commandChecksum} from '../local-database.mjs';
import {LocalDatabase as SchemaSeven} from './fixtures/sqlite-v7.mjs';
import {OfflineQueue,createDraft,billAccountPayload} from '../shared.mjs';

const parent=new URL('../.test-data/memory-migration/',import.meta.url);
const rows=db=>{const upgraded=Boolean(db.prepare("SELECT 1 FROM sqlite_master WHERE name='agent_legacy_requests'").get());return Object.fromEntries(db.prepare("SELECT name FROM sqlite_master WHERE type='table' AND name NOT IN ('writer_lock','schema_migrations') ORDER BY name").all().filter(r=>!r.name.startsWith('memory_')&&(!upgraded||!r.name.startsWith('agent_')||r.name.startsWith('agent_legacy_'))).map(({name})=>[name.replace('agent_legacy_','agent_'),db.prepare('SELECT * FROM '+name).all().map(r=>({...r}))]));};

test('schema7 to8 keeps all old business/chat/Agent rows and private files; interruption rolls back with verified read-only backup',async()=>{
 await mkdir(parent,{recursive:true});const root=await mkdtemp(new URL('case-',parent)),old=await SchemaSeven.open({directory:root}),queue=await OfflineQueue.open({storage:old.adapter('queue')});
 const command={command_id:'schema7-frozen-command',entity_id:'original-record',epoch:'epoch7',base_version:0,action:'create',payload:{title:'原有不可变业务命令'}};await queue.enqueue(command);
 old.billDraftStorage().writeDraft('old-account',createDraft({entity_id:'old-account',payload:billAccountPayload('离线现金账户'),epoch:'epoch7',server_scope:'http://127.0.0.1:5000',now:1}),0);
 const body={epoch:'epoch7',request_id:'owner-intent',proposal_version:1,review_hash:'0'.repeat(64),decision:'confirm'},scope='http://127.0.0.1:5000',path='/v1/agent/proposals/old-proposal/decision';
 old.agentTransaction(db=>{db.prepare('INSERT INTO agent_connections VALUES(?,?,?,?)').run(scope,'epoch7',19,'{"chat":2,"agent":1}');db.prepare('INSERT INTO agent_requests VALUES(?,?,?,?,?,?,?,?,?,?,?)').run(scope,'epoch7',body.request_id,'decision',path,JSON.stringify(body),commandChecksum({scope,epoch:'epoch7',path,body}),'uncertain','ACK_LOST',null,1);db.prepare('INSERT INTO agent_reviews VALUES(?,?,?,?,?)').run(scope,'epoch7','old-review',JSON.stringify({proposal:'full retained frozen body'}),1);db.prepare('INSERT INTO chat_drafts VALUES(?,?,?,?,?)').run(scope,'epoch7','old-conversation',JSON.stringify({conversation_id:'old-conversation',text:'旧聊天未发草稿 📚',title:'原草稿',attachments:[],revision:7,provider_id:'provider'}),7);});
 const attachment=join(root,'private-attachment.bin'),bytes=Buffer.from('private preserved bytes');await writeFile(attachment,bytes);const before=rows(old.db);old.close();
 await assert.rejects(LocalDatabase.open({directory:root,beforeMemorySchemaCommit(){throw Error('MEMORY_MIGRATION_INTERRUPTED');}}),/MEMORY_MIGRATION_INTERRUPTED/);const intact=await SchemaSeven.open({directory:root});assert.equal(intact.migrationInfo().schema,7);assert.deepEqual(rows(intact.db),before);intact.close();
 const current=await LocalDatabase.open({directory:root});assert.equal(current.migrationInfo().schema,9);assert.deepEqual(rows(current.db),before);assert.equal(current.db.prepare('SELECT COUNT(*) AS n FROM memory_requests').get().n,0);assert.equal(commandChecksum((await current.adapter('queue').load()).entries[0].command),commandChecksum(command));assert.deepEqual(await readFile(attachment),bytes);
 const backup=JSON.parse(current.db.prepare('SELECT backup_json FROM schema_migrations WHERE version=8').get().backup_json),savedBytes=await readFile(join(root,'schema-backups',backup.name));assert.equal(createHash('sha256').update(savedBytes).digest('hex'),backup.sha256);const saved=new DatabaseSync(join(root,'schema-backups',backup.name),{readOnly:true});assert.equal(saved.prepare('PRAGMA user_version').get().user_version,7);assert.deepEqual(rows(saved),before);saved.close();current.close();await assert.rejects(SchemaSeven.open({directory:root}),/LOCAL_SCHEMA_TOO_NEW/);
});
