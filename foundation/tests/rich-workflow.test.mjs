import test from 'node:test';
import assert from 'node:assert/strict';
import http from 'node:http';
import { once } from 'node:events';
import { mkdtempSync, readFileSync, rmSync, mkdirSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join, resolve, sep, basename } from 'node:path';
import { Readable } from 'node:stream';
import { Store } from '../store.mjs';
import { Attachments } from '../attachments.mjs';
import { createServer } from '../server.mjs';
import { backupBundle, restoreBundle } from '../bundle.mjs';
import { relationIsVisible } from '../contracts/rich-editor.mjs';
import { createDraft, prepareDraft, editDraft, ackDraft } from '../contracts/draft.mjs';
import { ServerCache } from '../client/server-cache.mjs';
import { AtomicJsonStorage } from '../client/offline-queue.mjs';

const fixtures = JSON.parse(readFileSync(new URL('../contracts/rich-editor-fixtures.json', import.meta.url), 'utf8'));
const png = Buffer.from(fixtures.attachment.base64, 'base64'), imageId = fixtures.attachment.sha256;
const clone = value => structuredClone(value);
const relation = (source, id, kind = 'record') => ({ title: '资料关联', type: 'relation', content_version: 1,
  content: { source_id: source, target: { kind, id }, relation: 'reference' } });
async function fixture(t, clock = () => Date.now()) {
  const privateRoot = resolve('evidence/private'); mkdirSync(privateRoot,{recursive:true});
  const root = mkdtempSync(join(privateRoot, 'jingjing-rich-')), store = new Store(join(root, 'db.sqlite'), { clock });
  const device = store.issueDevice('rich-workflow'), actor = store.authenticate(device.token), files = new Attachments(store, { directory: join(root, 'files') });
  let server; for(;;){server=createServer(store,{attachments:files,logger:()=>{}});server.listen(0,'127.0.0.1');await once(server,'listening');if(![6000,6665,6666,6667,6668,6669,6697,10080].includes(server.address().port))break;await new Promise(r=>server.close(r));}
  // Each fixture owns a short-lived listener; do not reuse HTTP pooled sockets
  // after the previous fixture has closed and the OS may reuse its port.
  const origin = `http://127.0.0.1:${server.address().port}`, headers = { 'X-Jingjing-Protocol': '4', Authorization: `Bearer ${device.token}`, Connection: 'close' };
  t.after(async () => { await new Promise(r => server.close(r)); store.close();
    assert.ok(resolve(root).startsWith(privateRoot + sep) && basename(root).startsWith('jingjing-rich-')); /* Retain this run's fixture for transport-failure diagnosis. */ });
  const localFetch=async(...args)=>{try{return await fetch(...args);}catch(error){throw new Error('rich fixture '+origin+': '+(error.cause?.code??error.cause?.message??error.message),{cause:error});}};
  const request = async (path, body) => {
    const response = await localFetch(origin + path, { method: body === undefined ? 'GET' : 'POST', headers: { ...headers, ...(body === undefined ? {} : { 'Content-Type': 'application/json' }) }, body: body === undefined ? undefined : JSON.stringify(body) });
    return { status: response.status, body: await response.json() };
  };
  const cmd = (id, entity, payload, base = 0, action = base ? 'update' : 'create') => ({ command_id: id, entity_id: entity, epoch: store.epoch, base_version: base, action, payload });
  const upload = async () => {
    const response = await localFetch(`${origin}/v1/attachments/${imageId}?epoch=${store.epoch}&filename=fixture.png`, { method: 'PUT', headers: { ...headers, 'Content-Type': 'image/png' }, body: png });
    assert.equal(response.status, 200); return response.json();
  };
  const write = async command => { const r = await request('/v1/records', command); assert.equal(r.status, 200, JSON.stringify(r)); return r.body; };
  const undo = async (target, id) => { const r = await request(`/v1/commands/${target}/undo`, { epoch: store.epoch, command_id: id }); assert.equal(r.status, 200, JSON.stringify(r)); return r.body; };
  return { root, store, actor, files, server, origin, headers, request, cmd, upload, write, undo };
}

for (const sample of fixtures.cases) test(`rich HTTP ${sample.id}: all formats/images survive create, edit, delete, undo and cache reopen`, async t => {
  const f = await fixture(t); await f.upload();
  const created = await f.write(f.cmd('create', sample.id, sample.payload)); assert.deepEqual(created.record.content, sample.payload.content);
  const edited = clone(sample.payload); edited.content.blocks[1].runs[0].text += '\n后续本机修订'; edited.content.blocks[2].runs[0].marks.bold = !edited.content.blocks[2].runs[0].marks.bold;
  await f.write(f.cmd('edit', sample.id, edited, 1)); const removed = await f.write(f.cmd('remove', sample.id, {}, 2, 'delete'));
  assert.equal(removed.record.deleted, true); assert.deepEqual(removed.record.content, edited.content);
  const restored = await f.undo('remove', 'restore'); assert.deepEqual(restored.records[0].content, edited.content); assert.equal(restored.records[0].deleted, false);
  const cachePath = join(f.root, 'cache.json'); let cache = await ServerCache.open({ storage: new AtomicJsonStorage(cachePath) });
  await cache.pull(async ({ epoch, cursor, limit }) => (await f.request('/v1/sync/pull?' + new URLSearchParams({ cursor, limit, ...(epoch ? { epoch } : {}) }))).body);
  cache = await ServerCache.open({ storage: new AtomicJsonStorage(cachePath) }); assert.deepEqual(cache.get(sample.id), f.store.record(sample.id));
  assert.deepEqual(readFileSync(f.files.get(f.actor, imageId).path), png);
});

test('interrupted image upload leaves draft full and cannot commit a note until complete retry', async t => {
  const f = await fixture(t), payload = fixtures.cases[0].payload;
  async function* cut() { yield png.subarray(0, 20); throw Error('connection lost'); }
  await assert.rejects(f.files.upload(f.actor, Readable.from(cut()), { expectedSha256: imageId, filename: 'a.png', mime: 'image/png', epoch: f.store.epoch }), { code: 'UPLOAD_INTERRUPTED' });
  assert.equal(f.files.list(f.actor)[0].status, 'incomplete');
  let draft = createDraft({ entity_id: 'note', payload, epoch: f.store.epoch, server_scope: f.origin, now: 1 });
  const before = clone(draft), command = f.cmd('create', 'note', payload), rejected = await f.request('/v1/records', command);
  assert.equal(rejected.status, 409); assert.equal(rejected.body.error, 'ATTACHMENT_REFERENCE_UNAVAILABLE');
  assert.deepEqual(draft, before); assert.equal(f.store.record('note'), null); assert.equal(f.store.pull(f.actor).cursor, 0);
  await f.upload(); draft = prepareDraft(draft, { command_id: 'create', epoch: f.store.epoch, server_scope: f.origin, now: 2 });
  draft = ackDraft(draft, { receipt: await f.write(command), now: 3 }); assert.equal(draft.ack_revision, draft.revision); assert.deepEqual(draft.payload, payload);
});

test('lost HTTP reply retries original rich command while newer local formatting survives acknowledgement', async t => {
  const f = await fixture(t); await f.upload(); const payload = fixtures.cases[1].payload;
  let draft = createDraft({ entity_id: 'note', payload, epoch: f.store.epoch, server_scope: f.origin, now: 1 });
  draft = prepareDraft(draft, { command_id: 'original', epoch: f.store.epoch, server_scope: f.origin, now: 2 }); const original = clone(draft.inflight.command);
  await new Promise((resolvePromise, reject) => {
    const req = http.request(f.origin + '/v1/records', { method: 'POST', headers: { ...f.headers, 'Content-Type': 'application/json' } }, res => { assert.equal(res.statusCode, 200); res.destroy(); resolvePromise(); });
    req.on('error', reject); req.end(JSON.stringify(original));
  });
  const newer = clone(payload); newer.content.blocks[0].runs[0].marks.color = '#AA33FF'; newer.content.blocks[1].runs[0].text += '我还在继续写 🐳';
  draft = editDraft(draft, { payload: newer, now: 3 });
  draft = prepareDraft(draft, { command_id: 'must-not-replace', epoch: f.store.epoch, server_scope: f.origin, now: 4 }); assert.deepEqual(draft.inflight.command, original);
  const replay = await f.write(original); draft = ackDraft(draft, { receipt: replay, now: 5 });
  assert.deepEqual(draft.payload, newer); assert.ok(draft.revision > draft.ack_revision); assert.equal(f.store.record('note').version, 1);
  assert.equal(f.store.db.prepare('SELECT COUNT(*) AS count FROM commands').get().count, 1);
});

test('duplicate image retry and removal of one of several references never remove shared bytes', async t => {
  const f = await fixture(t); const first = await f.upload(), replay = await f.upload(); assert.deepEqual(replay, first); assert.equal(f.files.list(f.actor).length, 1);
  await f.write(f.cmd('a', 'a', fixtures.cases[0].payload)); await f.write(f.cmd('b', 'b', fixtures.cases[1].payload));
  const without = clone(fixtures.cases[0].payload); without.content.blocks = without.content.blocks.filter(block => block.type !== 'image');
  await f.write(f.cmd('unreference', 'a', without, 1)); await f.write(f.cmd('delete-a', 'a', {}, 2, 'delete'));
  const response = await fetch(`${f.origin}/v1/attachments/${imageId}/content`, { headers: f.headers }); assert.equal(response.status, 200); assert.deepEqual(Buffer.from(await response.arrayBuffer()), png);
  assert.deepEqual(f.store.record('b').content, fixtures.cases[1].payload.content);
});

test('typed proposal remains pending after missing image and confirms full batch only after upload', async t => {
  const f = await fixture(t), mutations = [f.cmd('edge', 'edge', relation('note', imageId, 'attachment')), f.cmd('note', 'note', fixtures.cases[3].payload)];
  const proposal = (await f.request('/v1/proposals', { epoch: f.store.epoch, request_id: 'proposal', mutations })).body;
  const decision = { epoch: f.store.epoch, command_id: 'decision', decision: 'confirm' };
  const failed = await f.request(`/v1/proposals/${proposal.id}/decision`, decision); assert.equal(failed.status, 409); assert.equal(failed.body.error, 'ATTACHMENT_REFERENCE_UNAVAILABLE');
  assert.equal(f.store.record('note'), null); assert.equal(f.store.record('edge'), null); assert.equal(f.store.proposals(f.actor)[0].status, 'pending');
  const preview = (await f.request('/v1/proposals')).body.proposals[0]; assert.deepEqual(preview.mutations[1].payload, fixtures.cases[3].payload);
  await f.upload(); const confirmed = await f.request(`/v1/proposals/${proposal.id}/decision`, decision); assert.equal(confirmed.status, 200); assert.equal(confirmed.body.records.length, 2);
  const repeated = await f.request(`/v1/proposals/${proposal.id}/decision`, decision); assert.deepEqual(repeated.body, confirmed.body);
});

test('rich note/relations/image bundle restores exact content and endpoint undo cannot resurrect independently removed edge', async t => {
  const f = await fixture(t); await f.upload();
  await f.write(f.cmd('source', 'source', { title: '日程资料入口' })); await f.write(f.cmd('note', 'note', fixtures.cases[5].payload));
  await f.write(f.cmd('edge', 'edge', relation('source', 'note'))); await f.write(f.cmd('file-edge', 'file-edge', relation('source', imageId, 'attachment')));
  await f.write(f.cmd('remove-note', 'note', {}, 1, 'delete')); assert.equal(relationIsVisible(f.store.record('edge'), f.store.list(f.actor)), false);
  await f.write(f.cmd('unlink', 'edge', {}, 1, 'delete')); await f.undo('remove-note', 'restore-note');
  assert.equal(relationIsVisible(f.store.record('edge'), f.store.list(f.actor)), false); assert.equal(f.store.record('edge').deleted, true);
  const bundle = join(f.root, 'bundle'); backupBundle(f.store, f.actor, f.files, bundle); const restored = restoreBundle(bundle, join(f.root, 'restored')), copy = new Store(restored.database);
  try { const actor = copy.authenticate(copy.issueDevice('restored').token), files = new Attachments(copy, { directory: join(restored.path, 'attachments') });
    for (const id of ['source', 'note', 'edge', 'file-edge']) assert.deepEqual(copy.record(id), f.store.record(id));
    assert.deepEqual(readFileSync(files.get(actor, imageId).path), png); assert.notEqual(copy.epoch, f.store.epoch);
    copy.undo(actor, 'unlink', { epoch: copy.epoch, command_id: 'restore-edge' }); assert.equal(relationIsVisible(copy.record('edge'), copy.list(actor)), true);
  } finally { copy.close(); }
});

test('rich undo permits exactly 72 hours and later edits cannot be overwritten', async t => {
  let now = 1700000000000; const f = await fixture(t, () => now); await f.upload();
  await f.write(f.cmd('create', 'note', fixtures.cases[0].payload)); now += 72 * 3600000;
  const exact = await f.undo('create', 'boundary'); assert.equal(exact.records[0].deleted, true);
  await f.write(f.cmd('second', 'second', fixtures.cases[1].payload)); now += 72 * 3600000 + 1;
  const expired = await f.request('/v1/commands/second/undo', { epoch: f.store.epoch, command_id: 'expired' }); assert.equal(expired.status, 409); assert.equal(expired.body.error, 'UNDO_EXPIRED'); assert.equal(f.store.record('second').deleted, false);
  await f.write(f.cmd('third', 'third', fixtures.cases[2].payload)); await f.write(f.cmd('later', 'third', fixtures.cases[3].payload, 1));
  const conflict = await f.request('/v1/commands/third/undo', { epoch: f.store.epoch, command_id: 'cannot-overwrite' }); assert.equal(conflict.status, 409); assert.equal(conflict.body.status, 'conflict'); assert.deepEqual(f.store.record('third').content, fixtures.cases[3].payload.content);
});
