import test from 'node:test';
import assert from 'node:assert/strict';
import { mkdtemp, mkdir, rm, readFile } from 'node:fs/promises';
import { join, resolve, sep } from 'node:path';
import { fileURLToPath } from 'node:url';
import { once } from 'node:events';
import { setTimeout as delay } from 'node:timers/promises';
import { Store } from '../../../foundation/store.mjs';
import { createServer } from '../../../foundation/server.mjs';
import { DesktopController } from '../controller.mjs';
import { AutoSync } from '../auto-sync.mjs';
import { plainNotePayload, plainNoteText, OfflineQueue } from '../shared.mjs';
import { LocalDatabase } from '../local-database.mjs';
import { LocalDatabase as SchemaTwo } from './fixtures/sqlite-v2.mjs';
import { DatabaseSync } from 'node:sqlite';

const testRoot = fileURLToPath(new URL('../.test-data/', import.meta.url));
async function fixture(t, paired = true) {
  await mkdir(testRoot, { recursive: true }); const root = await mkdtemp(join(testRoot, 'notes-'));
  const store = new Store(join(root, 'server.sqlite')), device = store.issueDevice('Notes test');
  const server = createServer(store, { logger() {} });
  let baseUrl;
  for (;;) {
    server.listen(0, '127.0.0.1'); await once(server, 'listening'); baseUrl = `http://127.0.0.1:${server.address().port}`;
    try { await fetch(baseUrl + '/health'); break; } catch (error) { if (error.cause?.message !== 'bad port') throw error; await new Promise(done => server.close(done)); }
  }
  const vault = { paired, info: () => ({ configured: vault.paired, name: 'Test' }), token: () => { if (!vault.paired) throw Error('IMPORT_CREDENTIALS'); return device.token; } };
  const profiles = [], open = async (name = 'state') => { const controller = await DesktopController.open({ dataDir: join(root, name), vault }); await controller.settings({ baseUrl }); profiles.push(controller); return controller; };
  const controller = await open();
  t.after(async () => { for (const c of profiles) await c.close(); await new Promise(done => server.close(done)); store.close(); assert.ok(resolve(root).startsWith(resolve(testRoot) + sep)); await rm(root, { recursive: true, force: true }); });
  return { root, store, actor: store.authenticate(device.token), controller, open, vault, baseUrl };
}
function update(f, id, text, title = 'Remote') { const old = f.store.record(id); return f.store.manual(f.actor, { command_id: crypto.randomUUID(), entity_id: id, epoch: f.store.epoch, base_version: old?.version ?? 0, action: old ? 'update' : 'create', payload: plainNotePayload({ title, text }) }); }

test('20 unpaired notes and invalid empty title survive offline reopen and pair later', async t => {
  const f = await fixture(t, false); let c = f.controller;
  for (let i = 0; i < 20; i++) c.saveNote({ id: `offline-${i}`, title: `离线 ${i}`, text: `正文\n第 ${i} 条 🎐` });
  c.saveNote({ id: 'blank', title: '', text: '没有标题也先保存在本机' });
  await assert.rejects(c.sync(), /IMPORT_CREDENTIALS/); await c.close(); c = await f.open();
  assert.equal(c.snapshot().notes.length, 21); assert.equal(c.snapshot().notes.find(n => n.id === 'offline-19').text, '正文\n第 19 条 🎐');
  f.vault.paired = true; await c.sync(); assert.equal(c.cache.list().length, 20);
  assert.equal(c.snapshot().notes.find(n => n.id === 'blank').status, 'invalid');
});

test('100 independent note create/update/delete operations persist exact full text and restore a copy', async t => {
  const f = await fixture(t); let c = f.controller;
  const restart = async () => { await c.sync(); await c.close(); c = await f.open(); };
  for (let i = 0; i < 100; i++) { c.saveNote({ id: `note-${i}`, title: `N${i}`, text: `create-${i}` }); if ((i+1)%25===0) await restart(); }
  for (let i = 0; i < 100; i++) { c.saveNote({ id: `note-${i}`, title: `Updated${i}`, text: `update-${i}\n中文` }); if ((i+1)%25===0) await restart(); }
  for (let i = 0; i < 100; i++) { assert.equal(f.store.record(`note-${i}`).content.blocks[0].runs[0].text, `update-${i}\n中文`); c.deleteNote({ id: `note-${i}` }); if ((i+1)%25===0) await restart(); }
  assert.equal(c.snapshot().notes.filter(n => n.deleted).length, 100);
  const restored = c.copyNote({ id: 'note-0' }); await c.sync(); assert.equal(f.store.record(restored.id).deleted, false); assert.equal(f.store.record('note-0').version, 3);
});

test('ten local revisions save while the previous HTTP acknowledgement is delayed without replacing the frozen command', async t => {
  const f = await fixture(t), c = f.controller; await c.sync(); c.saveNote({ id: 'delayed', title: 'Draft', text: 'sent' });
  let release, entered; const started = new Promise(resolve => entered = resolve), gate = new Promise(resolve => release = resolve);
  c.fetcher = async (...args) => { const response = await fetch(...args); if (String(args[0]).endsWith('/v1/sync/push')) { entered(); await gate; } return response; };
  const pending = c.sync(); await started;
  const frozen = structuredClone(c.notes.get('delayed').inflight.command), start = performance.now();
  for (let i = 0; i < 10; i++) c.saveNote({ id: 'delayed', title: 'Draft', text: `newer ${i}` });
  assert.ok(performance.now() - start < 1000); assert.deepEqual(c.notes.get('delayed').inflight.command, frozen);
  release(); await pending; assert.equal(c.snapshot().notes[0].text, 'newer 9'); assert.equal(c.notes.get('delayed').ack_revision, 1);
  c.fetcher = fetch; await c.sync(); assert.equal(f.store.record('delayed').content.blocks[0].runs[0].text, 'newer 9'); assert.equal(f.store.record('delayed').version, 2);
});

test('draft prepared before queue insert and queue ack before draft ack recover the same immutable command after restart', async t => {
  const f = await fixture(t); let c = f.controller; await c.sync(); c.saveNote({ id: 'crash', title: 'Crash boundary', text: 'complete' });
  const command = c.notes.prepare()[0]; assert.equal(c.queue.list().length, 0);
  await c.close(); c = await f.open();
  const original = c.notes.acknowledge.bind(c.notes); let fail = true;
  c.notes.acknowledge = entries => { if (entries.some(e => e.state === 'acked') && fail) { fail = false; throw Error('DRAFT_STORAGE_FAILURE'); } return original(entries); };
  await assert.rejects(c.sync(), /DRAFT_STORAGE_FAILURE/); assert.equal(c.queue.list()[0].state, 'acked'); assert.deepEqual(c.queue.list()[0].command, command);
  await c.close(); c = await f.open(); await c.sync(); assert.equal(c.notes.get('crash').inflight, null); assert.equal(f.store.record('crash').version, 1); assert.deepEqual(c.queue.list()[0].command, command);
});

test('conflict keeps local text and remote text until explicitly resolved; rich notes require their structured editor', async t => {
  const f = await fixture(t), c = f.controller; update(f, 'shared', 'remote initial'); await c.sync();
  c.saveNote({ id: 'shared', title: 'My copy', text: 'local conflict body' }); update(f, 'shared', 'other device'); await c.sync();
  let note = c.snapshot().notes.find(n => n.id === 'shared'); assert.equal(note.status, 'conflict'); assert.equal(note.text, 'local conflict body'); assert.equal(note.conflict.record.content.blocks[0].runs[0].text, 'other device');
  await c.resolveNote({ id: 'shared', action: 'keep_local', review_token: c.notes.list().find(n=>n.id==='shared').review_token }); await c.sync(); assert.equal(f.store.record('shared').content.blocks[0].runs[0].text, 'local conflict body');
  const rich = plainNotePayload({ title: 'Rich', text: 'Do not flatten' }); rich.content.blocks[0].runs[0].marks.bold = true;
  f.store.manual(f.actor, { command_id: crypto.randomUUID(), entity_id: 'rich', epoch: f.store.epoch, base_version: 0, action: 'create', payload: rich }); await c.sync();
  assert.throws(() => c.saveNote({ id: 'rich', title: 'bad', text: 'flattened' }), /DRAFT_RICH_CONTENT_READONLY/);
  assert.equal(c.snapshot().notes.find(n => n.id === 'rich').editable, true);
});

test('draft epoch rebind is explicit and archives the original uncertain command before resolution', async t => {
  const f = await fixture(t), c = f.controller; await c.sync(); c.saveNote({ id: 'old-branch', title: 'Old branch', text: 'preserve' });
  const frozen = c.notes.prepare()[0];
  await c.cache.reset(); await c.cache.applyPage({ epoch: 'new-history', cursor: 0, has_more: false, changes: [] });
  c.notes.reconcile(); assert.equal(c.notes.get('old-branch').conflict.kind, 'branch_changed');
  await c.resolveNote({ id: 'old-branch', action: 'keep_local', review_token: c.notes.list().find(n=>n.id==='old-branch').review_token });
  assert.deepEqual(c.queue.list()[0].command, frozen); assert.ok(c.meta.resolutions.includes(frozen.command_id));
  assert.equal(c.notes.get('old-branch').epoch, 'new-history'); assert.equal(c.notes.get('old-branch').inflight, null);
});

test('a remote change during the renderer debounce is retained as a reviewable conflict', async t => {
  const f = await fixture(t), c = f.controller; update(f, 'typing', 'opened text'); await c.sync();
  update(f, 'typing', 'new remote'); await c.sync();
  c.saveNote({ id: 'typing', title: 'Local', text: 'typed before poll', expected_base_version: 1, base_title: 'Remote', base_text: 'opened text' });
  assert.equal(c.notes.get('typing').conflict.kind, 'remote_changed'); assert.equal(c.snapshot().notes[0].text, 'typed before poll');
});

test('unknown incoming page does not advance cursor or destroy independent drafts', async t => {
  const f = await fixture(t), c = f.controller; await c.sync(); c.saveNote({ id: 'unknown-page', title: 'Safe', text: 'Keep all' }); const cursor = c.cache.cursor;
  c.fetcher = async (...args) => String(args[0]).includes('/v1/sync/pull?') ? new Response(JSON.stringify({ epoch: c.cache.epoch, cursor: cursor + 1, has_more: false, changes: [{ cursor: cursor + 1, command_id: 'foreign', record: { id: 'future', version: 1, title: 'Future', deleted: false, updated_at: 1, type: 'unknown', content_version: 1, content: {} } }] })) : fetch(...args);
  await assert.rejects(c.sync()); assert.equal(c.cache.cursor, cursor); assert.equal(c.snapshot().notes[0].text, 'Keep all');
});

test('real schema-two migrates transactionally with backup, rollback, future-schema guard and draft CAS', async t => {
  const f = await fixture(t), directory = join(f.root, 'schema-two');
  const old = await SchemaTwo.open({ directory }); const queue = await OfflineQueue.open({ storage: old.adapter('queue') });
  const command = { command_id: 'unchanged', entity_id: 'e', epoch: 'old-epoch', base_version: 0, action: 'create', payload: { title: 'Original' } }; await queue.enqueue(command); old.close();
  await assert.rejects(LocalDatabase.open({ directory, beforeDraftSchemaCommit() { throw Error('migration interruption'); } }), /migration interruption/);
  let raw = new DatabaseSync(join(directory, 'desktop.sqlite')); assert.equal(raw.prepare('PRAGMA user_version').get().user_version, 2); assert.equal(raw.prepare("SELECT name FROM sqlite_master WHERE name='drafts'").get(), undefined); raw.close();
  const upgraded = await LocalDatabase.open({ directory }); assert.equal(upgraded.migrationInfo().schema, 9); assert.deepEqual((await upgraded.adapter('queue').load()).entries[0].command, command);
  const backup = JSON.parse(upgraded.db.prepare('SELECT backup_json FROM schema_migrations WHERE version=3').get().backup_json); assert.equal((await readFile(join(directory, 'schema-backups', backup.name))).length, backup.bytes);
  upgraded.writeDraft('cas', { sample: 1 }, 0); assert.throws(() => upgraded.writeDraft('cas', { sample: 2 }, 0), /LOCAL_DRAFT_STALE/); upgraded.close();
  raw = new DatabaseSync(join(directory, 'desktop.sqlite')); raw.exec('PRAGMA user_version=999'); raw.close(); await assert.rejects(LocalDatabase.open({ directory }), /LOCAL_SCHEMA_TOO_NEW/);
});

test('autosync is single flight, coalesces changes, propagates to a second controller and pauses permanent failure', async t => {
  const f = await fixture(t), a = f.controller, b = await f.open('second'); let concurrent = 0, maximum = 0;
  const scheduler = new AutoSync({ sync: async () => { concurrent++; maximum = Math.max(maximum, concurrent); try { await delay(25); return await a.sync(); } finally { concurrent--; } }, interval: 150 });
  a.onLocalChange = () => scheduler.trigger(); scheduler.start();
  const receiver = new AutoSync({ sync: () => b.sync(), interval: 150 }); receiver.start();
  try {
    a.saveNote({ id: 'automatic', title: 'Auto', text: 'No sync button pressed' }); for (let i = 0; i < 30; i++) scheduler.trigger();
    const start = performance.now(); while (!b.snapshot().notes.some(n => n.id === 'automatic')) { assert.ok(performance.now() - start < 5000); await delay(50); }
    assert.equal(maximum, 1);
    a.fetcher = async () => new Response(JSON.stringify({ error: 'UNAUTHORIZED' }), { status: 401 }); scheduler.trigger('manual');
    for (let i = 0; i < 50 && !scheduler.snapshot().paused; i++) await delay(20);
    assert.equal(scheduler.snapshot().paused, true); a.saveNote({ id: 'automatic', title: 'Auto', text: 'Still locally writable' }); assert.equal(a.snapshot().notes[0].text, 'Still locally writable');
    a.fetcher = fetch; scheduler.trigger('manual');
    for (let i = 0; i < 50 && f.store.record('automatic').content.blocks[0].runs[0].text !== 'Still locally writable'; i++) await delay(30);
    assert.equal(scheduler.snapshot().paused, false);
  } finally { await scheduler.stop(); await receiver.stop(); }
});

test('first unchanged editor save and repeated blur do not create server revisions or commands', async t => {
  const f = await fixture(t), c = f.controller; update(f, 'no-op', 'unchanged'); await c.sync();
  for (let i = 0; i < 10; i++) c.saveNote({ id: 'no-op', title: 'Remote', text: 'unchanged' });
  await c.sync(); assert.equal(f.store.record('no-op').version, 1); assert.equal(c.queue.list().length, 0); assert.equal(c.notes.get('no-op').revision, 1);
});

test('legacy 101-command chain adopts original JSON, rejects wrong-body final receipt before ack, and remains editable after restart', async t => {
  const f = await fixture(t); let c = f.controller; await c.sync(); const commands = [];
  for (let i = 0; i < 101; i++) { const command = { command_id: `legacy-${i}`, entity_id: 'chain', epoch: f.store.epoch, base_version: i, action: i ? 'update' : 'create', payload: plainNotePayload({ title: `Legacy ${i}`, text: `original ${i}` }) }; commands.push(command); await c.queue.enqueue(command); }
  await c.close(); c = await f.open(); assert.equal(c.snapshot().notes[0].text, 'original 100');
  c.saveNote({ id: 'chain', title: 'Newest', text: 'new typing beyond historical chain' });
  c.fetcher = async (...args) => {
    const response = await fetch(...args);
    if (String(args[0]).endsWith('/v1/sync/push') && JSON.parse(args[1].body).commands[0].command_id === 'legacy-100') {
      const receipt = await response.json(); receipt.results[0].record.title = 'WRONG BUT STRUCTURALLY VALID'; return new Response(JSON.stringify(receipt));
    }
    return response;
  };
  await assert.rejects(c.sync(), /INVALID_PUSH_RESPONSE/); assert.equal(c.queue.list().at(-1).state, 'pending');
  await c.close(); c = await f.open(); c.saveNote({ id: 'chain', title: 'After restart', text: 'still writable' }); await c.sync(); await c.sync();
  assert.equal(f.store.record('chain').content.blocks[0].runs[0].text, 'still writable'); assert.deepEqual(c.queue.list().slice(0,101).map(row=>row.command), commands);
});

test('a new local edit during conflict archival cannot be overwritten by the reviewed use-remote decision', async t => {
  const f = await fixture(t); let c = f.controller; update(f, 'review', 'initial'); await c.sync(); c.saveNote({ id:'review', title:'Local', text:'local' }); update(f, 'review','remote'); await c.sync();
  const review_token = c.notes.list().find(n=>n.id==='review').review_token, save = c.metaStorage.save;
  c.metaStorage.save = async data => { await save(data); c.saveNote({ id:'review', title:'New local', text:'NEW INPUT DURING RESOLUTION' }); };
  await assert.rejects(c.resolveNote({ id:'review', action:'use_remote', review_token }), /DRAFT_REVIEW_CHANGED/);
  assert.equal(c.notes.get('review').payload.content.blocks[0].runs[0].text,'NEW INPUT DURING RESOLUTION');
  c.metaStorage.save = save; await c.close(); c=await f.open(); assert.equal(c.notes.get('review').payload.title,'New local');
});

test('archive persisted before draft resolution failure recovers the original conflict and can be explicitly retried', async t => {
  const f = await fixture(t); let c = f.controller; await c.sync(); c.saveNote({ id:'archive',title:'Preserved',text:'archive boundary' }); const original=c.notes.prepare()[0];
  await c.cache.reset(); await c.cache.applyPage({epoch:'new-history',cursor:0,has_more:false,changes:[]}); c.notes.reconcile();
  const review_token=c.notes.list()[0].review_token, resolveDraft=c.notes.resolve.bind(c.notes); c.notes.resolve=()=>{throw Error('DISK_INTERRUPTED');};
  await assert.rejects(c.resolveNote({id:'archive',action:'keep_local',review_token}),/DISK_INTERRUPTED/);
  assert.ok(c.meta.resolutions.includes(original.command_id)); c.notes.resolve=resolveDraft; await c.close(); c=await f.open();
  assert.equal(c.notes.get('archive').conflict.kind,'branch_changed'); assert.deepEqual(c.queue.list()[0].command,original);
  await c.resolveNote({id:'archive',action:'keep_local',review_token:c.notes.list()[0].review_token}); assert.equal(c.notes.get('archive').epoch,'new-history');
});

test('changing server scope waits for in-progress HTTP and does not overlay old same-epoch records or publish old commands', async t => {
  const f=await fixture(t),c=f.controller; await c.sync(); await c.saveRecord({title:'Old synchronized record'}); await c.sync(); await c.saveRecord({title:'Old pending record'});
  let release,entered; const gate=new Promise(resolve=>release=resolve), started=new Promise(resolve=>entered=resolve);
  c.fetcher=async(...args)=>{if(String(args[0]).includes('/sync/pull?')){entered();await gate;}return fetch(...args);};
  const syncing=c.sync();await started; const changed=c.settings({baseUrl:'http://127.0.0.1:48999'}); assert.equal(c.meta.settings.baseUrl,f.baseUrl); release();await syncing;await changed;
  assert.equal(c.cache.epoch,null); await c.cache.applyPage({epoch:f.store.epoch,cursor:0,has_more:false,changes:[]});
  assert.equal(c.snapshot().records.length,0);
  c.fetcher=async(url,options)=>fetch(String(url).replace('http://127.0.0.1:48999',f.baseUrl),options); await c.sync();
  c.saveNote({id:'new-local',title:'New scope',text:'new scope draft'}); assert.equal(c.notes.get('new-local').server_scope,null);
});

test('ten same-event local edits complete while earlier HTTP is blocked and later synchronize in order', async t => {
  const f=await fixture(t),c=f.controller;await c.sync();const start=Date.now()+86400000;
  const event={start_at:start,end_at:start+3600000,timezone:'Asia/Shanghai',all_day:false,description:'',location:'',source_url:'',completed:false,reminder_minutes:[15],checkpoints:[],recurrence:null,exceptions:[]};
  await c.saveEvent({id:undefined,title:'Event',event});const id=c.snapshot().records[0].id;
  let release,entered;const gate=new Promise(resolve=>release=resolve),started=new Promise(resolve=>entered=resolve);
  c.fetcher=async(...args)=>{const response=await fetch(...args);if(String(args[0]).endsWith('/v1/sync/push')){entered();await gate;}return response;};
  const syncing=c.sync();await started;const begin=performance.now();
  for(let i=0;i<10;i++)await c.saveEvent({id,title:`Event ${i}`,event:{...event,description:`changed ${i}`}});
  assert.ok(performance.now()-begin<1000);release();await syncing;c.fetcher=fetch;await c.sync();assert.equal(f.store.record(id).version,11);assert.equal(f.store.record(id).event.description,'changed 9');
});

test('slow online proposal confirmation never occupies the local event editing lane', async t=>{
  const f=await fixture(t),c=f.controller;await c.sync();const start=Date.now()+86400000,event={start_at:start,end_at:start+3600000,timezone:'Asia/Shanghai',all_day:false,description:'',location:'',source_url:'',completed:false,reminder_minutes:[],checkpoints:[],recurrence:null,exceptions:[]};
  await c.saveEvent({title:'During online decision',event});await c.sync();const id=c.snapshot().records[0].id;
  await c.createProposal({title:'Separate confirmed record'});const proposal=c.meta.proposals.find(row=>row.status==='pending');
  let release,entered;const gate=new Promise(resolve=>release=resolve),started=new Promise(resolve=>entered=resolve);
  c.fetcher=async(...args)=>{const response=await fetch(...args);if(String(args[0]).endsWith('/decision')){entered();await gate;}return response;};
  const deciding=c.decide({proposalId:proposal.id,decision:'confirm'});await started;const begin=performance.now();
  for(let i=0;i<10;i++)await c.saveEvent({id,title:`While waiting ${i}`,event:{...event,description:`saved ${i}`}});
  assert.ok(performance.now()-begin<1000);assert.equal(c.snapshot().records.find(row=>row.id===id).event.description,'saved 9');release();await deciding;c.fetcher=fetch;await c.sync();assert.equal(f.store.record(id).version,11);
});

test('transient autosync failures use bounded backoff and online hints do not bypass it',async()=>{
  let requests=0;const scheduler=new AutoSync({sync:async()=>{requests++;throw Error('TEMPORARY_NETWORK');}});scheduler.start();
  try{for(let i=0;i<30&&scheduler.snapshot().failures===0;i++)await delay(10);const first=scheduler.snapshot();assert.equal(first.failures,1);assert.ok(first.next_at-Date.now()<=1000&&first.next_at-Date.now()>500);scheduler.trigger('online');await delay(50);assert.equal(requests,1);
    scheduler.state.failures=6;scheduler.state.next_at=0;scheduler.trigger('local');for(let i=0;i<30&&scheduler.snapshot().failures===6;i++)await delay(10);assert.equal(scheduler.snapshot().failures,7);assert.ok(scheduler.snapshot().next_at-Date.now()<=60000&&scheduler.snapshot().next_at-Date.now()>59000);
  }finally{await scheduler.stop();}
});

test('format added remotely during debounce preserves typed plain text as a conflict without allowing rich formatting to be flattened',async t=>{
  const f=await fixture(t),c=f.controller;update(f,'format-change','plain');await c.sync();const rich=plainNotePayload({title:'Now rich',text:'formatted'});rich.content.blocks[0].runs[0].marks.bold=true;
  f.store.manual(f.actor,{command_id:crypto.randomUUID(),entity_id:'format-change',epoch:f.store.epoch,base_version:1,action:'update',payload:rich});await c.sync();
  c.saveNote({id:'format-change',title:'Typing',text:'preserve typing',expected_base_version:1,base_title:'Remote',base_text:'plain'});
  const note=c.notes.list().find(n=>n.id==='format-change');assert.equal(note.text,'preserve typing');assert.equal(note.remote_editable,true);
  assert.equal(note.status,'conflict');assert.equal(f.store.record(note.id).content.blocks[0].runs[0].marks.bold,true);
  const copy=c.copyNote({id:note.id});await c.sync();assert.equal(f.store.record(copy.id).content.blocks[0].runs[0].text,'preserve typing');
});

