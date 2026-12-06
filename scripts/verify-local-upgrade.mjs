import assert from 'node:assert/strict';
import { DatabaseSync } from 'node:sqlite';
import { createHash } from 'node:crypto';
import { existsSync, mkdirSync, readFileSync, writeFileSync } from 'node:fs';
import { join, resolve } from 'node:path';
const data=resolve('foundation/data'), before=JSON.parse(readFileSync(join(data,'upgrade-backups/latest-v03a.local.json'),'utf8'));
assert(!existsSync(join(before.destination,'.snapshot-incomplete')));
const backupPath=join(before.destination,before.database.file);
assert.equal(createHash('sha256').update(readFileSync(backupPath)).digest('hex'),before.database.sha256);
const old=new DatabaseSync(backupPath,{readOnly:true}), current=new DatabaseSync(join(data,'jingjing.sqlite'),{readOnly:true});
let report;
try{
  assert.equal(old.prepare('PRAGMA user_version').get().user_version,2);assert.equal(current.prepare('PRAGMA user_version').get().user_version,3);
  assert.equal(current.prepare('PRAGMA integrity_check').get().integrity_check,'ok');
  for(const table of ['devices','commands','changes','proposals','conflicts','metadata','attachments'])
    assert.deepEqual(current.prepare(`SELECT * FROM ${table}`).all(),old.prepare(`SELECT * FROM ${table}`).all(),`${table} changed unexpectedly`);
  const columns=old.prepare('PRAGMA table_info(records)').all().map(c=>c.name).join(',');
  assert.deepEqual(current.prepare(`SELECT ${columns} FROM records ORDER BY id`).all(),old.prepare('SELECT * FROM records ORDER BY id').all());
  const credential=JSON.parse(readFileSync(join(data,'owner.credentials.local.json'),'utf8'));
  const response=await fetch('http://127.0.0.1:4180/v1/records',{headers:{Authorization:`Bearer ${credential.token}`,'X-Jingjing-Protocol':'2'}});assert.equal(response.status,200);const records=await response.json();
  const rejected=await fetch('http://127.0.0.1:4180/v1/records',{headers:{Authorization:`Bearer ${credential.token}`}});assert.equal(rejected.status,426);assert.equal((await rejected.json()).error,'CLIENT_UPGRADE_REQUIRED');
  const health=await (await fetch('http://127.0.0.1:4180/health')).json();assert.equal(health.schema,3);assert.equal(health.protocol_version,2);
  report={verified_at:new Date().toISOString(),version:health.version,from_schema:2,to_schema:3,checks:{snapshot_integrity:true,database_integrity:true,legacy_history_unchanged:true,epoch_and_device_tokens_retained:true,records_preserved:true,existing_credentials_work:true,old_protocol_rejected:true},source_counts:before.counts,backup:before.destination,scope:'Actual local development backend upgrade; existing business data was empty. Populated-history migration is covered separately by automated fixtures.'};
}finally{old.close();current.close();}
const output=resolve('foundation/evidence/0.3.0-alpha.1');mkdirSync(output,{recursive:true});writeFileSync(join(output,'local-upgrade.json'),JSON.stringify(report,null,2)+'\n');console.log(JSON.stringify(report));
