import { mkdir, mkdtemp, writeFile, readFile, rm, readdir } from 'node:fs/promises';
import { join, dirname, resolve, sep, relative } from 'node:path';
import { fileURLToPath } from 'node:url';
import { spawn } from 'node:child_process';
import { once } from 'node:events';
import assert from 'node:assert/strict';
import { createHash } from 'node:crypto';
import { Store } from '../../../foundation/store.mjs';
import { createServer } from '../../../foundation/server.mjs';
import { Attachments } from '../../../foundation/attachments.mjs';
import { OfflineQueue, AtomicJsonStorage, ServerCache } from '../shared.mjs';
import { LocalDatabase as LegacyDatabase } from '../tests/fixtures/sqlite-v1.mjs';
import { LocalDatabase as SchemaTwoDatabase } from '../tests/fixtures/sqlite-v2.mjs';

const root = fileURLToPath(new URL('..', import.meta.url)), dataRoot = join(root, '.smoke-data');
await mkdir(dataRoot, { recursive: true });
const { version } = JSON.parse(await readFile(join(root, 'package.json'), 'utf8'));
const runPath = await mkdtemp(join(dataRoot, 'run-')), outputPath = join(root, 'evidence', version); await mkdir(outputPath, { recursive: true });
const startedAt=new Date().toISOString(),freeze=JSON.parse(await readFile(join(outputPath,'source-freeze.json'),'utf8')),stage=join(root,'dist/WhaleWorkbench-win32-x64/resources/app');
const hash=bytes=>createHash('sha256').update(bytes).digest('hex');
async function verifyStage(){const files=[];async function walk(path){for(const item of await readdir(path,{withFileTypes:true})){const full=join(path,item.name);if(item.isDirectory())await walk(full);else{assert(item.isFile(),'Unexpected runtime entry');const bytes=await readFile(full);files.push({path:relative(stage,full).replaceAll('\\','/'),bytes:bytes.length,sha256:hash(bytes)});}}}await walk(stage);files.sort((a,b)=>a.path.localeCompare(b.path,'en'));assert.deepEqual(files,freeze.files,'Actual packaged runtime differs from complete frozen inventory');assert.equal(hash(JSON.stringify(files.map(({path,bytes,sha256})=>({bytes,path,sha256})))),freeze.aggregateSha256,'Frozen aggregate invalid');return files;}
const runtimeBefore=await verifyStage();
const store = new Store(join(runPath, 'test.sqlite')), device = store.issueDevice('Windows Electron 验证设备');
const attachments = new Attachments(store, { directory: join(runPath, 'server-attachments') });
const server = createServer(store, { attachments, logger() {} }); server.listen(0, '127.0.0.1'); await once(server, 'listening');
const credentialsPath = join(runPath, 'test.credentials.json'); let configPath = join(runPath, 'config.json');
await writeFile(credentialsPath, JSON.stringify(device), { mode: 0o600 });
const config = { baseUrl: `http://127.0.0.1:${server.address().port}`, credentialsPath, outputPath, phase: 'initial', attachmentPath: join(root, 'assets', 'icon.png') };
const executable = join(root, 'dist', 'WhaleWorkbench-win32-x64', 'WhaleWorkbench.exe');
async function launch() {
  await writeFile(configPath, JSON.stringify(config));
  const environment = { ...process.env, JINGJING_SMOKE_CONFIG: configPath }; delete environment.ELECTRON_RUN_AS_NODE;
  const child = spawn(executable, [], { env: environment, stdio: ['ignore', 'pipe', 'pipe'], windowsHide: true });
  let output = ''; child.stdout.on('data', data => output += data); child.stderr.on('data', data => output += data);
  const timeout = setTimeout(() => child.kill(), 60000);
  let killed=false,checking=false;
  const killWatcher=config.phase==='notes-kill'?setInterval(async()=>{if(checking||killed)return;checking=true;try{const ready=JSON.parse(await readFile(join(dirname(configPath),'kill-ready.json'),'utf8'));if(ready.notes?.length===20)killed=child.kill();}catch{}finally{checking=false;}},100):null;
  const [status,signal] = await once(child, 'exit'); clearTimeout(timeout);clearInterval(killWatcher);
  if(config.phase==='notes-kill'&&killed){await writeFile(join(outputPath,'forced-termination.json'),JSON.stringify({ok:true,pid:child.pid,forcedOwnedChildTermination:true,normalQuitRequested:false,exitStatus:status,signal,savedNotes:20},null,2));return;}
  if (status !== 0) {
    let failure; try { failure = await readFile(join(dirname(configPath), 'smoke-failure.json'), 'utf8'); } catch { failure = output.slice(-4000); }
    throw Error(`Electron smoke failed (${status}): ${failure}`);
  }
}
try {
  await launch(); config.phase = 'reopen'; await launch();
  const initial = JSON.parse(await readFile(join(outputPath, 'smoke.json'), 'utf8'));
  const reopen = JSON.parse(await readFile(join(outputPath, 'reopen.json'), 'utf8'));
  configPath = join(runPath, 'legacy-migration', 'config.json'); config.phase = 'migration';
  const legacyDir = join(dirname(configPath), 'electron-profile', 'state'); await mkdir(legacyDir, { recursive: true });
  const legacyQueue = await OfflineQueue.open({ storage: new AtomicJsonStorage(join(legacyDir, 'outbox.json')) });
  await legacyQueue.enqueue({ command_id: 'legacy-offline-command', entity_id: 'legacy-offline-record', epoch: store.epoch, base_version: 0, action: 'create', payload: { title: '旧版未同步内容' } });
  await writeFile(join(legacyDir, 'server-cache.json'), JSON.stringify({ schema_version: 1, epoch: store.epoch, cursor: 0, records: [] }));
  await writeFile(join(legacyDir, 'desktop.json'), JSON.stringify({ version: 1, settings: { baseUrl: config.baseUrl, theme: 'mist', closeToTray: true }, operations: [], resolutions: [], proposals: [], lastSync: null }));
  await launch(); const migration = JSON.parse(await readFile(join(outputPath, 'migration.json'), 'utf8'));
  configPath = join(runPath, 'schema-migration', 'config.json'); config.phase = 'schema-migration';
  const schemaDirectory = join(dirname(configPath), 'electron-profile', 'state'); await mkdir(schemaDirectory, { recursive: true });
  const oldDatabase = await LegacyDatabase.open({ directory: schemaDirectory });
  config.originalLegacyCommand = { command_id: 'legacy-sqlite-command', entity_id: 'legacy-sqlite-record', epoch: store.epoch, base_version: 0, action: 'create', payload: { title: 'SQLite 升级前的未确认命令' } };
  try {
    const metaStorage = oldDatabase.adapter('meta'), meta = await metaStorage.load(); meta.settings.baseUrl = config.baseUrl; await metaStorage.save(meta);
    const queue = await OfflineQueue.open({ storage: oldDatabase.adapter('queue') }); await queue.enqueue(config.originalLegacyCommand);
    store.manual(store.authenticate(device.token), config.originalLegacyCommand);
  } finally { oldDatabase.close(); }
  await launch(); const schemaMigration = JSON.parse(await readFile(join(outputPath, 'schema-migration.json'), 'utf8'));
  if (store.record('legacy-sqlite-record').version !== 1) throw Error('LEGACY_REPLAY_DUPLICATED');
  configPath=join(runPath,'schema2-migration','config.json');config.phase='schema2-migration';const schemaTwoDirectory=join(dirname(configPath),'electron-profile','state');await mkdir(schemaTwoDirectory,{recursive:true});
  const oldTwo=await SchemaTwoDatabase.open({directory:schemaTwoDirectory});
  config.originalLegacyCommand={command_id:'schema2-original-command',entity_id:'schema2-original-record',epoch:store.epoch,base_version:0,action:'create',payload:{title:'版本0.3A已有数据'}};
  try{const metaStorage=oldTwo.adapter('meta'),meta=await metaStorage.load();meta.settings.baseUrl=config.baseUrl;await metaStorage.save(meta);const queue=await OfflineQueue.open({storage:oldTwo.adapter('queue')}),cache=await ServerCache.open({storage:oldTwo.adapter('cache')});await cache.applyPage(store.pull(store.authenticate(device.token),0,100));await queue.enqueue(config.originalLegacyCommand);store.manual(store.authenticate(device.token),config.originalLegacyCommand);}finally{oldTwo.close();}
  await launch();const schemaTwoMigration=JSON.parse(await readFile(join(outputPath,'schema2-migration.json'),'utf8'));
  configPath = join(runPath, 'compatibility', 'config.json'); await mkdir(dirname(configPath), { recursive: true }); config.phase = 'compatibility';
  config.readonlyPayload = { title: '新类型完整保留，只读展示', type: 'note', content_version: 1, content: { blocks: [{ id: 'intro', type: 'paragraph', runs: [{ text: '文字颜色和内容均完整保存', marks: { bold: true, color: '#2277bb', font_size: 18, href: null } }] }] } };
  store.manual(store.authenticate(device.token), { command_id: 'readonly-note-create', entity_id: 'readonly-note', epoch: store.epoch, base_version: 0, action: 'create', payload: config.readonlyPayload });
  await launch(); const compatibility = JSON.parse(await readFile(join(outputPath, 'compatibility.json'), 'utf8'));
  configPath = join(runPath, 'notes', 'config.json'); await mkdir(dirname(configPath), { recursive: true }); config.phase = 'notes-editor'; await launch();
  const notesEditor = JSON.parse(await readFile(join(outputPath, 'notes-editor.json'), 'utf8')); config.phase = 'notes-reopen'; config.noteId=notesEditor.noteId; await launch();
  const notesReopen = JSON.parse(await readFile(join(outputPath, 'notes-reopen.json'), 'utf8'));
  configPath=join(runPath,'notes-forced-termination','config.json');await mkdir(dirname(configPath),{recursive:true});config.phase='notes-kill';await launch();
  config.killedNotes=JSON.parse(await readFile(join(dirname(configPath),'kill-ready.json'),'utf8')).notes;config.phase='notes-crash-reopen';await launch();
  const forcedTermination=JSON.parse(await readFile(join(outputPath,'forced-termination.json'),'utf8')),forcedReopen=JSON.parse(await readFile(join(outputPath,'forced-termination-reopen.json'),'utf8'));
  const runtimeAfter=await verifyStage();assert.deepEqual(runtimeAfter,runtimeBefore,'Runtime changed during native legacy suite');
  await writeFile(join(outputPath, 'verification.json'), JSON.stringify({ startedAt, checkedAt: new Date().toISOString(), sourceAggregateSha256:freeze.aggregateSha256, inputs_unchanged:true, runtimeFileCount:runtimeBefore.length, runtimeBeforeSha256:hash(JSON.stringify(runtimeBefore)), runtimeAfterSha256:hash(JSON.stringify(runtimeAfter)), version, initial, reopen, migration, schemaMigration, schemaTwoMigration, compatibility, notesEditor, notesReopen, forcedTermination, forcedReopen }, null, 2));
  console.log(JSON.stringify({ ok: true, evidence: outputPath, checks: 'Electron renderer, safeStorage, real HTTP, offline persistence, restart' }));
} finally {
  await new Promise(done => server.close(done)); store.invalidateAllDevices(); store.close();
  if (!resolve(runPath).startsWith(resolve(dataRoot) + sep)) throw Error('UNSAFE_TEST_CLEANUP');
  // Retain this isolated run for diagnostic replay; ignored and never packaged.
  await writeFile(join(outputPath,'private-run.json'),JSON.stringify({privateRun:runPath,retained:true},null,2));
}

