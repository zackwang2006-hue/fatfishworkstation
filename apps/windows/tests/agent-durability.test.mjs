import test from 'node:test';
import assert from 'node:assert/strict';
import {DatabaseSync} from 'node:sqlite';
import {createHash} from 'node:crypto';
import {mkdir,mkdtemp,readFile} from 'node:fs/promises';
import {join} from 'node:path';
import {LocalDatabase,commandChecksum} from '../local-database.mjs';
import {LocalDatabase as SchemaSix} from './fixtures/sqlite-v6.mjs';
import {OfflineQueue,createDraft,billAccountPayload} from '../shared.mjs';

const parent=new URL('../.test-data/agent/',import.meta.url);
async function directory(){await mkdir(parent,{recursive:true});return mkdtemp(new URL('case-',parent));}
const oldTables=['outbox','drafts','life_drafts','bill_drafts','chat_connections','chat_entities','chat_drafts','chat_requests','chat_events','chat_cursors'];
const snapshot=db=>Object.fromEntries(oldTables.map(name=>[name,db.prepare('SELECT * FROM '+name).all().map(r=>({...r}))]));
async function seed(){const root=await directory(),old=await SchemaSix.open({directory:root}),queue=await OfflineQueue.open({storage:old.adapter('queue')});
 const command={command_id:'schema6-frozen-command',entity_id:'original-record',epoch:'epoch6',base_version:0,action:'create',payload:{title:'不可改写的旧业务命令'}};await queue.enqueue(command);
 old.billDraftStorage().writeDraft('old-account',createDraft({entity_id:'old-account',payload:billAccountPayload('离线现金账户'),epoch:'epoch6',server_scope:'http://127.0.0.1:5000',now:1}),0);
 const message={id:'partial-message',version:3,created_at:1,updated_at:3,conversation_id:'old-conversation',seq:2,role:'assistant',text:'持久化的部分回复 📚',attachments:[],run_id:'old-run',status:'streaming'};
 old.chatTransaction(db=>{db.prepare('INSERT INTO chat_connections VALUES(?,?,?,?,?)').run('http://127.0.0.1:5000','epoch6',21,'[]','{"version":1}');db.prepare('INSERT INTO chat_entities VALUES(?,?,?,?,?,?)').run('http://127.0.0.1:5000','epoch6','message',message.id,3,JSON.stringify(message));db.prepare('INSERT INTO chat_drafts VALUES(?,?,?,?,?)').run('http://127.0.0.1:5000','epoch6','old-conversation',JSON.stringify({conversation_id:'old-conversation',title:'旧对话',text:'未发出的原草稿',attachments:[],provider_id:'old-provider',revision:4}),4);db.prepare('INSERT INTO chat_requests VALUES(?,?,?,?,?,?,?,?,?,?)').run('http://127.0.0.1:5000','epoch6','original-request','send','/v1/chat/conversations/old-conversation/messages',JSON.stringify({epoch:'epoch6',request_id:'original-request',message_id:'original-message',run_id:'original-run',provider_id:'old-provider',text:'回执未确定的发送',attachments:[]}), 'uncertain','ACK_LOST',null,5);});
 const before=snapshot(old.db);old.close();return {root,before,command};}

test('schema6 to7 rollback preserves every old chat row and command; success creates a verified consistent backup',async()=>{
 const {root,before,command}=await seed();await assert.rejects(LocalDatabase.open({directory:root,beforeAgentSchemaCommit(){throw Error('AGENT_MIGRATION_INTERRUPTED');}}),/AGENT_MIGRATION_INTERRUPTED/);
 const intact=await SchemaSix.open({directory:root});assert.equal(intact.migrationInfo().schema,6);assert.deepEqual(snapshot(intact.db),before);intact.close();
 const db=await LocalDatabase.open({directory:root});assert.equal(db.migrationInfo().schema,9);assert.deepEqual(snapshot(db.db),before);assert.equal(commandChecksum((await db.adapter('queue').load()).entries[0].command),commandChecksum(command));assert.equal(db.db.prepare('SELECT COUNT(*) AS n FROM agent_requests').get().n,0);
 const backup=JSON.parse(db.db.prepare('SELECT backup_json FROM schema_migrations WHERE version=7').get().backup_json),file=join(root,'schema-backups',backup.name),bytes=await readFile(file);assert.equal(createHash('sha256').update(bytes).digest('hex'),backup.sha256);const saved=new DatabaseSync(file,{readOnly:true});assert.equal(saved.prepare('PRAGMA user_version').get().user_version,6);assert.deepEqual(snapshot(saved),before);saved.close();db.close();await assert.rejects(SchemaSix.open({directory:root}),/LOCAL_SCHEMA_TOO_NEW/);
});
