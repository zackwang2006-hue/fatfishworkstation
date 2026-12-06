import test from 'node:test';
import assert from 'node:assert/strict';
import { once } from 'node:events';
import { Store } from '../store.mjs';
import { createServer } from '../server.mjs';
import { ServerCache } from '../client/server-cache.mjs';

const MIB = 1024 * 1024;
const size = value => Buffer.byteLength(JSON.stringify(value), 'utf8');
const note = (title, text = '鲸'.repeat(169000)) => ({ title, type: 'note', content_version: 1, content: { blocks: [
  { id: 'paragraph', type: 'paragraph', runs: [{ text, marks: { bold: false, color: null, font_size: null, href: null } }] }
] } });
function fixture(t) {
  const store = new Store(':memory:', { clock: () => 1000 }); t.after(() => store.close());
  const device = store.issueDevice('page-reader'), actor = store.authenticate(device.token);
  const write = (id, payload = note(id)) => store.manual(actor, { epoch: store.epoch, command_id: id, entity_id: id, base_version: 0, action: 'create', payload });
  const propose = (id, count, payload = note) => store.propose(actor, { epoch: store.epoch, request_id: id, mutations: Array.from({ length: count }, (_, index) => ({ entity_id: `${id}-${index}`, base_version: 0, action: 'create', payload: payload(`${id}-${index}`) })) });
  return { store, device, actor, write, propose };
}

test('five valid large UTF-8 notes paginate below one MiB and keep every complete record and cursor', async t => {
  const f = fixture(t); for (let i = 0; i < 5; i++) f.write(`note-${i}`);
  const storage = { async load() { return null; }, async save() {} }, cache = await ServerCache.open({ storage });
  let cursor = 0, pages = [], seen = [];
  do {
    const page = f.store.pull(f.actor, cursor, 100, cursor ? f.store.epoch : undefined);
    assert.ok(size(page) <= MIB); assert.ok(page.changes.length > 0); assert.ok(page.cursor > cursor);
    await cache.applyPage(page); pages.push(page.changes.length); seen.push(...page.changes.map(change => change.cursor)); cursor = page.cursor;
    if (!page.has_more) break;
  } while (pages.length < 10);
  assert.deepEqual(pages, [2, 2, 1]); assert.deepEqual(seen, [1, 2, 3, 4, 5]);
  assert.equal(cache.cursor, 5); assert.equal(cache.list().length, 5);
  for (const record of cache.list()) assert.deepEqual(record.content, note(record.title).content);
  assert.deepEqual(f.store.pull(f.actor, cursor, 100, f.store.epoch), { epoch: f.store.epoch, cursor: 5, has_more: false, changes: [] });
});

test('sync byte budget includes envelope and has an exact inclusive UTF-8 boundary', t => {
  for (const over of [0, 1]) {
    const f = fixture(t); f.write('one'); f.write('two');
    const first = f.store.pull(f.actor), third = { cursor: 3, command_id: 'third', record: { ...note('third', ''), id: 'third', version: 1, deleted: false, updated_at: 1000 } };
    const envelope = { epoch: f.store.epoch, cursor: 3, has_more: false, changes: [...first.changes, third] };
    const filler = MIB - size(envelope) + over; assert.ok(filler > 0 && filler < 200000);
    f.write('third', note('third', 'x'.repeat(filler)));
    const page = f.store.pull(f.actor); assert.equal(page.changes.length, over ? 2 : 3); assert.equal(page.has_more, Boolean(over)); assert.ok(size(page) <= MIB);
    if (!over) assert.equal(size(page), MIB);
    else assert.equal(f.store.pull(f.actor, page.cursor, 100, f.store.epoch).changes[0].record.content.blocks[0].runs[0].text.length, filler);
  }
});

test('proposal pagination returns a complete oversized single proposal with mutations and result up to three MiB', t => {
  const f = fixture(t), large = f.propose('large', 2);
  f.store.decide(f.actor, large.id, { epoch: f.store.epoch, command_id: 'confirm-large', decision: 'confirm' });
  const small = f.propose('small', 1, title => ({ title }));
  const first = f.store.proposalPage(f.actor);
  assert.equal(first.proposals.length, 1); assert.equal(first.cursor, 1); assert.equal(first.has_more, true);
  assert.ok(size(first) > MIB && size(first) <= 3 * MIB);
  assert.deepEqual(first.proposals[0], f.store.proposals(f.actor).find(row => row.id === large.id));
  assert.equal(first.proposals[0].mutations.length, 2); assert.equal(first.proposals[0].result.records.length, 2);
  const next = f.store.proposalPage(f.actor, first.cursor, 100, first.epoch);
  assert.equal(next.proposals.length, 1); assert.equal(next.proposals[0].id, small.id); assert.equal(next.cursor, 2); assert.equal(next.has_more, false);
});

test('over-three-MiB proposal fails explicitly at its cursor without truncation, skipping or mutation', t => {
  const f = fixture(t), small = f.propose('small', 1, title => ({ title })), huge = f.propose('huge', 4);
  f.store.decide(f.actor, huge.id, { epoch: f.store.epoch, command_id: 'confirm-huge', decision: 'confirm' });
  const first = f.store.proposalPage(f.actor); assert.equal(first.proposals.length, 1); assert.equal(first.proposals[0].id, small.id); assert.equal(first.has_more, true);
  const before = f.store.db.prepare('SELECT COUNT(*) AS n FROM changes').get().n;
  assert.throws(() => f.store.proposalPage(f.actor, first.cursor, 100, first.epoch), error => {
    assert.equal(error.code, 'PROPOSAL_RESPONSE_TOO_LARGE'); assert.equal(error.status, 413);
    assert.deepEqual(error.details, { maximum_bytes: 3 * MIB, cursor: first.cursor, proposal_id: huge.id }); return true;
  });
  assert.equal(f.store.db.prepare('SELECT COUNT(*) AS n FROM changes').get().n, before);
  assert.equal(f.store.proposals(f.actor).find(row => row.id === huge.id).result.records.length, 4);
  // Throwing during row iteration must release its statement and permit later writes.
  f.write('after-error', { title: '仍可写入' });
});

test('proposal pages use ascending stable rowids, explicit epoch and pull-compatible cursor errors', t => {
  const f = fixture(t);
  assert.deepEqual(f.store.proposalPage(f.actor), { epoch: f.store.epoch, cursor: 0, has_more: false, proposals: [] });
  const one = f.propose('one', 1, title => ({ title })); const two = f.propose('two', 1, title => ({ title }));
  const first = f.store.proposalPage(f.actor, 0, 1); assert.equal(first.cursor, 1); assert.equal(first.proposals[0].id, one.id); assert.equal(first.has_more, true);
  for (const [cursor, limit, epoch, code] of [[-1, 100, undefined, 'INVALID_CURSOR'], [0.5, 100, undefined, 'INVALID_CURSOR'], [0, 0, undefined, 'INVALID_CURSOR'], [0, 101, undefined, 'INVALID_CURSOR'], [1, 100, undefined, 'EPOCH_REQUIRED'], [0, 100, 'wrong', 'SYNC_RESET_REQUIRED'], [3, 100, f.store.epoch, 'CURSOR_AHEAD']])
    assert.throws(() => f.store.proposalPage(f.actor, cursor, limit, epoch), { code });
  f.store.decide(f.actor, one.id, { epoch: f.store.epoch, command_id: 'cancel-one', decision: 'cancel' });
  const next = f.store.proposalPage(f.actor, 1, 1, f.store.epoch); assert.equal(next.cursor, 2); assert.equal(next.proposals[0].id, two.id); assert.equal(next.has_more, false);
  assert.equal(f.store.proposalPage(f.actor, 0, 1).proposals[0].status, 'cancelled');
  const oldEpoch = f.store.epoch; f.store.invalidateAllDevices();
  const actor = f.store.authenticate(f.store.issueDevice('after-restore').token);
  assert.throws(() => f.store.proposalPage(actor, 1, 100, oldEpoch), { code: 'SYNC_RESET_REQUIRED' });
});

test('real HTTP byte-bounded sync and proposal envelopes can be drained without losing large content', async t => {
  const f = fixture(t), server = createServer(f.store, { logger: () => {} });
  server.listen(0, '127.0.0.1'); await once(server, 'listening');
  // Close explicitly in finally before the fixture closes its Store.
  const origin = `http://127.0.0.1:${server.address().port}`, headers = { Authorization: `Bearer ${f.device.token}`, 'X-Jingjing-Protocol': '4' };
  try {
    for (let i = 0; i < 5; i++) f.write(`http-note-${i}`);
    for (let i = 0; i < 5; i++) f.propose(`http-proposal-${i}`, 1);
    for (const [path, key] of [['/v1/sync/pull', 'changes'], ['/v1/proposals', 'proposals']]) {
      let cursor = 0, count = 0, pages = 0;
      while (pages++ < 10) {
        const response = await fetch(origin + path + '?' + new URLSearchParams({ cursor, limit: 100, ...(cursor ? { epoch: f.store.epoch } : {}) }), { headers });
        assert.equal(response.status, 200); const bytes = Buffer.from(await response.arrayBuffer()); assert.ok(bytes.length <= MIB);
        const page = JSON.parse(bytes); assert.equal(page.epoch, f.store.epoch); assert.ok(page.cursor > cursor); count += page[key].length; cursor = page.cursor;
        if (!page.has_more) break;
      }
      assert.equal(count, 5); assert.equal(cursor, 5); assert.equal(pages, 3);
    }
    const missingEpoch = await fetch(origin + '/v1/proposals?cursor=1', { headers }); assert.equal(missingEpoch.status, 400); assert.equal((await missingEpoch.json()).error, 'EPOCH_REQUIRED');
    const huge = f.propose('http-huge', 4); f.store.decide(f.actor, huge.id, { epoch: f.store.epoch, command_id: 'confirm-http-huge', decision: 'confirm' });
    const rejected = await fetch(origin + '/v1/proposals?cursor=5&epoch=' + f.store.epoch, { headers });
    assert.equal(rejected.status, 413); assert.equal((await rejected.json()).error, 'PROPOSAL_RESPONSE_TOO_LARGE');
  } finally { await new Promise(resolve => server.close(resolve)); }
});
