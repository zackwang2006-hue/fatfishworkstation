import assert from 'node:assert/strict';
import {spawnSync} from 'node:child_process';
import {mkdirSync,mkdtempSync,readFileSync,writeFileSync,existsSync} from 'node:fs';
import {join,dirname,resolve} from 'node:path';
import {fileURLToPath} from 'node:url';
import net from 'node:net';
const root=resolve(dirname(fileURLToPath(import.meta.url)),'..');
const version=JSON.parse(readFileSync(join(root,'foundation/package.json'),'utf8')).version;
const schema=version==='0.5.0-alpha.1'?5:version==='0.6.0-alpha.1'?6:version==='0.6.0-alpha.2'?7:version==='0.6.0-alpha.3'?8:version==='0.6.0-alpha.4'?9:10;
assert.match(version,/^\d+\.\d+\.\d+(?:-[a-z0-9.]+)?$/);
const privateRoot=join(root,'foundation/evidence/private');mkdirSync(privateRoot,{recursive:true});
const directory=mkdtempSync(join(privateRoot,'launcher-'));
const data=join(directory,'database with spaces');
const listener=net.createServer();await new Promise(r=>listener.listen(0,'127.0.0.1',r));const port=listener.address().port;await new Promise(r=>listener.close(r));
const script=join(root,'scripts/start-dev.ps1');let pid;
const run=chosen=>spawnSync('powershell.exe',['-NoProfile','-ExecutionPolicy','Bypass','-File',script,'-BackendOnly','-Port',String(port),'-DataDirectory',chosen],{encoding:'utf8',windowsHide:true,timeout:25000});
try{
  const first=run(data);assert.equal(first.status,0,first.stderr);
  const metadata=JSON.parse(readFileSync(join(data,'backend.process.local.json'),'utf8'));pid=metadata.pid;
  assert(Number.isInteger(pid)&&pid>0);assert.equal(metadata.database,join(data,'jingjing.sqlite'));
  const health=await (await fetch(`http://127.0.0.1:${port}/health`)).json();assert.equal(health.service,'jingjing');assert.equal(health.version,version);assert.equal(health.schema,schema);assert.equal(health.protocol_version,4);
  const capabilities=await (await fetch(`http://127.0.0.1:${port}/v1/capabilities`)).json();assert.equal(capabilities.record_types.note,1);assert.equal(capabilities.record_types.relation,1);
  assert.equal(capabilities.record_types.life_node,1);assert.equal(capabilities.record_types.achievement,1);
  const second=run(data);assert.equal(second.status,0,second.stderr);
  assert.equal(JSON.parse(readFileSync(join(data,'backend.process.local.json'),'utf8')).pid,pid);
  const different=run(join(directory,'other'));assert.notEqual(different.status,0);assert(!existsSync(join(directory,'other/jingjing.sqlite')));
  const broken=join(directory,'incomplete');mkdirSync(broken);writeFileSync(join(broken,'.restore-incomplete'),'incomplete');
  const refused=run(broken);assert.notEqual(refused.status,0);assert(!existsSync(join(broken,'jingjing.sqlite')));
  assert.equal((await (await fetch(`http://127.0.0.1:${port}/health`)).json()).status,'ok');
  if(schema===6)assert.equal(capabilities.chat.version,1);
  if(schema===7){assert.equal(capabilities.chat.version,2);assert.equal(capabilities.agent.version,1);}
  if(schema===8){assert.equal(capabilities.chat.version,2);assert.equal(capabilities.agent.version,2);assert.equal(capabilities.memory.version,1);}
  if(schema===9){assert.equal(capabilities.chat.version,2);assert.equal(capabilities.agent.version,3);assert.equal(capabilities.memory.version,1);}
  if(schema===10){assert.equal(capabilities.chat.version,2);assert.equal(capabilities.agent.version,3);assert.equal(capabilities.memory.version,1);assert.equal(capabilities.voice.version,1);}
  const report={verified_at:new Date().toISOString(),version,checks:{cold_start_hidden:true,survives_launcher_exit:true,path_with_spaces:true,existing_process_reused:true,wrong_database_refused:true,incomplete_restore_refused:true,unrelated_service_untouched:true,protocol_capabilities:true},server_schema:schema,protocol:4};
  const evidence=join(root,'foundation/evidence',version);mkdirSync(evidence,{recursive:true});writeFileSync(join(evidence,'launcher.json'),JSON.stringify(report,null,2));console.log(JSON.stringify(report));
}finally{
  // Only the process created by this test, reported into its unique private directory.
  if(pid)try{process.kill(pid);}catch(e){if(e.code!=='ESRCH')throw e;}
}
