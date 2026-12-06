import test from 'node:test';
import assert from 'node:assert/strict';
import { DatabaseSync } from 'node:sqlite';
import { once } from 'node:events';
import { randomUUID, createHash } from 'node:crypto';
import { readFileSync, mkdtempSync, rmSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join, resolve, sep } from 'node:path';
import { Store } from '../store.mjs';
import { createServer } from '../server.mjs';
import { Attachments } from '../attachments.mjs';
import { backupBundle, restoreBundle } from '../bundle.mjs';
import { validatePayload, validateRecord } from '../contracts/record.mjs';
import { lifeNodePayload, achievementPayload, lifeTreeFixture } from '../contracts/life.mjs';
import { createDraft, editDraft } from '../contracts/draft.mjs';
const fixtures = JSON.parse(readFileSync(new URL('../contracts/life-fixtures.json', import.meta.url)));
const clone = value => structuredClone(value);

function fixture(t, disk = false) {
  let now = Date.UTC(2026, 11, 2), sequence = 0;
  const directory = disk ? mkdtempSync(join(tmpdir(), 'jingjing-life-')) : null;
  const path = directory ? join(directory, 'data.sqlite') : ':memory:';
  const store = new Store(path, { clock: () => now }), owner = store.issueDevice('life-test'), actor = store.authenticate(owner.token);
  t.after(() => { store.close(); if (directory) { assert(resolve(directory).startsWith(resolve(tmpdir()) + sep)); assert(directory.split(/[\\/]/).at(-1).startsWith('jingjing-life-')); rmSync(directory, { recursive: true, force: true }); } });
  const input = (id, payload, base = 0, action = base ? 'update' : 'create') => ({ epoch: store.epoch, command_id: `life-command-${++sequence}`, entity_id: id, base_version: base, action, payload });
  const write = (id, payload, base, action) => store.manual(actor, input(id, payload, base, action));
  const plan = (id, action = 'archive', archive_command_id) => store.lifeBranch(actor, id, { action, archive_command_id });
  const branchInput = preview => ({ epoch: preview.epoch, command_id: `branch-${++sequence}`, expected: preview.records.map(record => ({ id: record.id, version: record.version })), ...(preview.action === 'restore' ? { archive_command_id: preview.archive_command_id } : {}) });
  const branch = preview => store.changeLifeBranch(actor, preview.root_id, branchInput(preview), preview.action);
  return { store, owner, actor, path, directory, input, write, plan, branchInput, branch, advance: ms => now += ms };
}
function basicTree(f) {
  f.write('root', lifeNodePayload('我'));
  f.write('a', lifeNodePayload('课程', 'root'));
  f.write('b', lifeNodePayload('图形学', 'a', { knowledge: [{ id: 'k', title: '投影', completed: false }] }));
  f.write('c', lifeNodePayload('科研', 'root'));
}
function conflict(result, reason) { assert.equal(result.status, 'conflict'); assert.equal(result.error, 'VERSION_CONFLICT'); if (reason) assert.equal(result.details.reason, reason); }
for (const example of fixtures.valid) test(`life shared valid: ${example.name}`, () => {
  const before = JSON.stringify(example);
  assert.deepEqual(validatePayload(example.payload), example.payload);
  assert.deepEqual(validateRecord(example.record), example.record);
  assert.deepEqual(validateRecord({ ...example.record, deleted: true }).content, example.payload.content);
  assert.equal(JSON.stringify(example), before);
});
for (const example of fixtures.invalid) test(`life shared invalid: ${example.name}`, () => assert.throws(() => validatePayload(example.payload), { code: example.error }));

test('life bounds reject oversized knowledge and descriptions; nullable attention differs from zero', () => {
  assert.throws(() => lifeNodePayload('x', null, { description: 'x'.repeat(20001) }));
  assert.throws(() => lifeNodePayload('x', null, { knowledge: Array.from({ length: 1001 }, (_, i) => ({ id: `k${i}`, title: 'x', completed: false })) }));
  assert.equal(lifeNodePayload('x').content.attention, null); assert.equal(lifeNodePayload('x', null, { attention: 0 }).content.attention, 0);
});

test('500 life nodes retain an eight-level path, order, knowledge, attention and searchable content', t => {
  const f = fixture(t), nodes = lifeTreeFixture();
  for (let offset = 0; offset < nodes.length; offset += 50) {
    const proposal = f.store.propose(f.actor, { epoch: f.store.epoch, request_id: `seed-${offset}`, mutations: nodes.slice(offset, offset + 50).map(row => f.input(row.id, row.payload)) });
    assert.equal(f.store.decide(f.actor, proposal.id, { epoch: f.store.epoch, command_id: `confirm-${offset}`, decision: 'confirm' }).status, 'completed');
  }
  const records = f.store.list(f.actor); assert.equal(records.length, 500);
  for (const expected of nodes) assert.deepEqual(f.store.record(expected.id).content, expected.payload.content);
  let cursor = f.store.record('life-0007'), depth = 0;
  while (cursor) { depth++; cursor = cursor.content.parent_id ? f.store.record(cursor.content.parent_id) : null; }
  assert.equal(depth, 8); assert.equal(records.filter(r => r.title === '节点 499').length, 1);
  f.store.validateLifeTree();
});

test('parent must be an active life node; duplicate root/self-parent produce durable conflicts', t => {
  const f = fixture(t); f.write('root', lifeNodePayload('我')); f.write('note', { title: '笔记' });
  conflict(f.write('other', lifeNodePayload('另一个我')), 'LIFE_MULTIPLE_ROOTS');
  conflict(f.write('bad', lifeNodePayload('无父', 'absent')), 'LIFE_PARENT_UNAVAILABLE');
  conflict(f.write('bad2', lifeNodePayload('错类型父', 'note')), 'LIFE_PARENT_UNAVAILABLE');
  conflict(f.write('self', lifeNodePayload('自己', 'self')), 'LIFE_CYCLE');
  assert.equal(f.store.list(f.actor).length, 2);
});

test('reviewed ordinary node update preserves knowledge and caller chosen attention', t => {
  const f = fixture(t); basicTree(f);
  const input = f.input('b', lifeNodePayload('新标题', 'c', { attention: 99, knowledge: [{ id: 'k', title: '投影', completed: true }], description: '明确手动设置' }), 1);
  const result = f.store.manual(f.actor, input); assert.equal(result.status, 'completed');
  assert.deepEqual(result.record.content, input.payload.content); assert.equal(f.store.record('c').version, 1);
  assert.deepEqual(f.store.manual(f.actor, input), result);
});

test('two individually version-valid concurrent moves cannot produce a cycle and retain the losing request', t => {
  const f = fixture(t); basicTree(f);
  assert.equal(f.write('a', lifeNodePayload('课程', 'c'), 1).status, 'completed');
  const input = f.input('c', lifeNodePayload('科研', 'b'), 1);
  const result = f.store.manual(f.actor, input); conflict(result, 'LIFE_CYCLE');
  assert.equal(f.store.record('c').content.parent_id, 'root');
  assert.deepEqual(f.store.manual(f.actor, input), result);
  assert.deepEqual(f.store.conflicts(f.actor)[0].mutation, input);
});

test('root stays rooted; deleting a branch through a leaf command cannot orphan children', t => {
  const f = fixture(t); basicTree(f);
  conflict(f.write('root', {}, 1, 'delete'), 'LIFE_ROOT_PROTECTED');
  conflict(f.write('root', lifeNodePayload('我', 'a'), 1), 'LIFE_ROOT_PROTECTED');
  conflict(f.write('a', {}, 1, 'delete'), 'LIFE_PARENT_UNAVAILABLE');
  assert.equal(f.store.record('a').deleted, false); assert.equal(f.store.record('root').version, 1);
});

test('proposal final-state check allows forward child-parent dependencies but rolls back an invalid tree', t => {
  const f = fixture(t);
  const p = f.store.propose(f.actor, { epoch: f.store.epoch, request_id: 'forward', mutations: [f.input('child', lifeNodePayload('子', 'root')), f.input('root', lifeNodePayload('我'))] });
  assert.equal(f.store.decide(f.actor, p.id, { epoch: f.store.epoch, command_id: 'confirm-forward', decision: 'confirm' }).status, 'completed');
  const bad = f.store.propose(f.actor, { epoch: f.store.epoch, request_id: 'invalid', mutations: [f.input('a', lifeNodePayload('A', 'b')), f.input('b', lifeNodePayload('B', 'a'))] });
  conflict(f.store.decide(f.actor, bad.id, { epoch: f.store.epoch, command_id: 'confirm-bad', decision: 'confirm' }), 'LIFE_CYCLE');
  assert.equal(f.store.record('a'), null); assert.equal(f.store.record('b'), null); assert.equal(f.store.record('child').version, 1);
});

test('branch preview includes all active descendants and archive writes atomically once after explicit confirmation', t => {
  const f = fixture(t); basicTree(f); const preview = f.plan('a');
  assert.deepEqual(preview.records.map(r => r.id), ['a', 'b']);
  assert.equal(f.store.record('a').deleted, false);
  const input = f.branchInput(preview), result = f.store.changeLifeBranch(f.actor, 'a', input, 'archive');
  assert.equal(result.status, 'completed'); assert.deepEqual(result.records.map(r => r.deleted), [true, true]);
  const cursor = f.store.pull(f.actor).cursor;
  assert.deepEqual(f.store.changeLifeBranch(f.actor, 'a', input, 'archive'), result); assert.equal(f.store.pull(f.actor).cursor, cursor);
  assert.equal(f.store.record('root').deleted, false); assert.equal(f.store.record('c').deleted, false);
});

test('preview membership changes reject the whole old archive and persist its conflict result', t => {
  const f = fixture(t); basicTree(f); const input = f.branchInput(f.plan('a'));
  f.write('new-child', lifeNodePayload('新加入', 'a'));
  const result = f.store.changeLifeBranch(f.actor, 'a', input, 'archive'); conflict(result, 'LIFE_BRANCH_CHANGED');
  assert.equal(f.store.record('a').deleted, false); assert.equal(f.store.record('new-child').deleted, false);
  f.write('new-child', {}, 1, 'delete');
  assert.deepEqual(f.store.changeLifeBranch(f.actor, 'a', input, 'archive'), result);
  assert.equal(f.branch(f.plan('a')).status, 'completed');
});

test('preview versions and moving an existing external node into a branch both invalidate its old review', t => {
  const f = fixture(t); basicTree(f); const input = f.branchInput(f.plan('a'));
  f.write('c', lifeNodePayload('科研', 'a'), 1);
  conflict(f.store.changeLifeBranch(f.actor, 'a', input, 'archive'), 'LIFE_BRANCH_CHANGED');
  const second = f.branchInput(f.plan('a')); f.write('b', lifeNodePayload('修改后的图形学', 'a'), 1);
  conflict(f.store.changeLifeBranch(f.actor, 'a', second, 'archive'), 'LIFE_BRANCH_CHANGED');
  assert(f.store.lifeRecords().every(r => !r.deleted));
});

test('archive restoration beyond 72 hours recovers only original group and leaves independently deleted descendants deleted', t => {
  const f = fixture(t); basicTree(f); f.write('old-leaf', lifeNodePayload('提前删除', 'b')); f.write('old-leaf', {}, 1, 'delete');
  const archived = f.branch(f.plan('a')); f.advance(73 * 3600000);
  const preview = f.plan('a', 'restore'); assert.equal(preview.archive_command_id, archived.command_id); assert.deepEqual(preview.records.map(r => r.id), ['a', 'b']);
  const input = f.branchInput(preview), restored = f.store.changeLifeBranch(f.actor, 'a', input, 'restore');
  assert.equal(restored.status, 'completed'); assert(restored.records.every(r => !r.deleted && r.version === 3));
  assert.equal(f.store.record('old-leaf').deleted, true); assert.deepEqual(f.store.changeLifeBranch(f.actor, 'a', input, 'restore'), restored);
  assert.equal(f.store.undo(f.actor, restored.command_id, { epoch: f.store.epoch, command_id: 'undo-restoration' }).status, 'undone');
  assert.equal(f.store.record('b').deleted, true);
});

test('branch restore checks parent availability and never partially restores an orphaned branch', t => {
  const f = fixture(t); basicTree(f); const archived = f.branch(f.plan('b')); f.write('a', {}, 1, 'delete');
  const input = f.branchInput(f.plan('b', 'restore', archived.command_id));
  conflict(f.store.changeLifeBranch(f.actor, 'b', input, 'restore'), 'LIFE_PARENT_UNAVAILABLE');
  assert.equal(f.store.record('b').deleted, true); assert.equal(f.store.record('b').version, 2);
});

test('archive undo checks every affected version and tree validity before restoring anything', t => {
  const f = fixture(t); basicTree(f); const archived = f.branch(f.plan('a'));
  f.store.restore(f.actor, 'a', { epoch: f.store.epoch, command_id: 'restore-a-alone', base_version: 2 });
  conflict(f.store.undo(f.actor, archived.command_id, { epoch: f.store.epoch, command_id: 'undo-old-archive' }));
  assert.equal(f.store.record('a').version, 3); assert.equal(f.store.record('b').deleted, true);
});

test('ordinary reference cycles remain legal and branch archive does not delete relation or achievement records', t => {
  const f = fixture(t); basicTree(f); f.write('achievement', achievementPayload('成就', { kind: 'record', date: '2026-12-02', achieved: true }));
  for (const [id, source, target] of [['ab', 'a', 'b'], ['ba', 'b', 'a'], ['ca', 'achievement', 'a']])
    f.write(id, { title: id, type: 'relation', content_version: 1, content: { source_id: source, target: { kind: 'record', id: target }, relation: 'reference' } });
  f.branch(f.plan('a'));
  assert.equal(f.store.record('ab').deleted, false); assert.equal(f.store.record('ba').deleted, false); assert.equal(f.store.record('achievement').version, 1);
  f.write('ab', {}, 1, 'delete'); f.branch(f.plan('a', 'restore')); assert.equal(f.store.record('ab').deleted, true);
});

test('goal achievement and cancellation are explicit changes and unrelated event completion cannot unlock it', t => {
  const f = fixture(t); f.write('goal', achievementPayload('目标')); f.write('event', { title: '独立事项' });
  f.write('event', { title: '独立事项已完成' }, 1); assert.equal(f.store.record('goal').content.achieved, false);
  const result = f.write('goal', achievementPayload('目标', { achieved: true, date: '2026-12-02', description: '本人确认' }), 1);
  assert.equal(result.record.content.date, '2026-12-02');
  f.write('goal', achievementPayload('目标', { description: '取消达成但保留目标' }), 2);
  conflict(f.store.undo(f.actor, result.command_id, { epoch: f.store.epoch, command_id: 'late-goal-undo' }));
  assert.equal(f.store.record('goal').content.date, null); assert.equal(f.store.record('event').version, 2);
});

test('achievement photo dependency failure is atomic and full image bundle restores tree, references, achievement and archive history', async t => {
  const f = fixture(t, true), attachments = new Attachments(f.store, { directory: join(f.directory, 'attachments') });
  const rich = JSON.parse(readFileSync(new URL('../contracts/rich-editor-fixtures.json', import.meta.url))), bytes = Buffer.from(rich.attachment.base64, 'base64'), sha = createHash('sha256').update(bytes).digest('hex');
  const photoPayload = achievementPayload('领奖', { kind: 'record', date: '2026-12-02', achieved: true, photos: [{ attachment_id: sha, alt: '照片' }] });
  const input = f.input('award', photoPayload);
  assert.throws(() => f.store.manual(f.actor, input), { code: 'ATTACHMENT_REFERENCE_UNAVAILABLE' }); assert.equal(f.store.record('award'), null);
  await attachments.upload(f.actor, (async function* () { yield bytes; })(), { expectedSha256: sha, filename: 'award.png', mime: 'image/png', epoch: f.store.epoch });
  f.store.manual(f.actor, input); basicTree(f); const archived = f.branch(f.plan('a'));
  const bundle = join(f.directory, 'bundle'), target = join(f.directory, 'restored');
  await backupBundle(f.store, f.actor, attachments, bundle);
  await restoreBundle(bundle, target);
  const restored = new Store(join(target, 'jingjing.sqlite'));
  try { assert.deepEqual(restored.record('award'), f.store.record('award')); assert.deepEqual(restored.record('b'), f.store.record('b')); assert(restored.db.prepare('SELECT 1 FROM commands WHERE id=?').get(archived.command_id)); assert.notEqual(restored.epoch, f.store.epoch); }
  finally { restored.close(); }
});

test('life type cannot be changed into achievement through a draft revision', () => {
  const draft = createDraft({ entity_id: 'node', payload: lifeNodePayload('我'), now: 1 });
  assert.throws(() => editDraft(draft, { payload: achievementPayload('目标'), now: 2 }), { code: 'DRAFT_TYPE_CHANGE_FORBIDDEN' });
});

test('schema3 to7 fence preserves all old history and epoch and rolls back on migration interruption', t => {
  const dir = mkdtempSync(join(tmpdir(), 'jingjing-life-migration-')), path = join(dir, 'db.sqlite');
  t.after(() => { assert(resolve(dir).startsWith(resolve(tmpdir()) + sep)); assert(dir.split(/[\\/]/).at(-1).startsWith('jingjing-life-migration-')); rmSync(dir, { recursive: true, force: true }); });
  let store = new Store(path), device = store.issueDevice('old'), actor = store.authenticate(device.token);
  store.manual(actor, { epoch: store.epoch, command_id: 'old-command', entity_id: 'old', base_version: 0, action: 'create', payload: { title: '已有笔记', type: 'note', content_version: 1, content: { blocks: [] } } });
  const epoch = store.epoch, tables = ['records', 'changes', 'commands', 'devices', 'proposals', 'conflicts', 'metadata'];
  const snapshot = Object.fromEntries(tables.map(name => [name, store.db.prepare(`SELECT * FROM ${name}`).all()]));
  store.db.exec('PRAGMA user_version=3'); store.close();
  assert.throws(() => new Store(path, { beforeMigrationCommit: value => { assert.deepEqual(value, { from: 3, to: 10 }); throw Error('migration interruption'); } }), /migration interruption/);
  const raw = new DatabaseSync(path); assert.equal(raw.prepare('PRAGMA user_version').get().user_version, 3); for (const name of tables) assert.deepEqual(raw.prepare(`SELECT * FROM ${name}`).all(), snapshot[name]); raw.close();
  store = new Store(path); try { assert.equal(store.db.prepare('PRAGMA user_version').get().user_version, 10); assert.equal(store.epoch, epoch); for (const name of tables) assert.deepEqual(store.db.prepare(`SELECT * FROM ${name}`).all(), snapshot[name]); } finally { store.close(); }
});

test('protocol4 HTTP provides exact reviewed branches; protocol2 and agent cannot access mutation paths', async t => {
  const f = fixture(t), agent = f.store.issueDevice('agent', 'agent'); basicTree(f);
  const server = createServer(f.store, { logger: () => {} }); server.listen(0, '127.0.0.1'); await once(server, 'listening'); t.after(() => new Promise(done => { server.close(done); server.closeAllConnections(); }));
  const origin = `http://127.0.0.1:${server.address().port}`;
  async function request(path, body, token = f.owner.token, protocol = '4') { const res = await fetch(origin + path, { method: body ? 'POST' : 'GET', headers: { Authorization: `Bearer ${token}`, 'X-Jingjing-Protocol': protocol, 'Content-Type': 'application/json', Connection: 'close' }, ...(body ? { body: JSON.stringify(body) } : {}) }); return { status: res.status, value: await res.json() }; }
  const preview = await request('/v1/life-nodes/a/branch?action=archive'); assert.equal(preview.status, 200); assert.equal(preview.value.records.length, 2);
  const body = f.branchInput(preview.value);
  assert.equal((await request('/v1/life-nodes/a/archive', body, f.owner.token, '2')).status, 426);
  assert.equal((await request('/v1/life-nodes/a/archive', body, agent.token)).status, 403);
  const result = await request('/v1/life-nodes/a/archive', body); assert.equal(result.status, 200); assert.equal(result.value.records.length, 2);
  assert.deepEqual((await request('/v1/life-nodes/a/archive', body)).value, result.value);
  const restore = await request('/v1/life-nodes/a/branch?action=restore'); assert.equal(restore.value.archive_command_id, body.command_id);
  assert.equal((await request('/v1/life-nodes/a/restore-branch', f.branchInput(restore.value))).status, 200);
  assert.equal(f.store.record('b').deleted, false);
});

test('oversized full branch review and archive refuse before any write instead of producing an unreadable receipt', t => {
  const f = fixture(t); f.write('root', lifeNodePayload('我')); f.write('branch', lifeNodePayload('大型分支', 'root'));
  for (let offset = 0; offset < 200; offset += 50) {
    const mutations = Array.from({ length: 50 }, (_, i) => f.input(`large-${offset + i}`, lifeNodePayload(`大正文 ${offset + i}`, 'branch', { description: 'x'.repeat(20000) })));
    const proposal = f.store.propose(f.actor, { epoch: f.store.epoch, request_id: `large-${offset}`, mutations });
    f.store.decide(f.actor, proposal.id, { epoch: f.store.epoch, command_id: `large-confirm-${offset}`, decision: 'confirm' });
  }
  const cursor = f.store.db.prepare('SELECT MAX(seq) n FROM changes').get().n, commands = f.store.db.prepare('SELECT COUNT(*) n FROM commands').get().n;
  assert.throws(() => f.plan('branch'), { code: 'LIFE_BRANCH_TOO_LARGE', status: 413 });
  const expected = f.store.lifeRecords().filter(r => r.id !== 'root').map(r => ({ id: r.id, version: r.version }));
  assert.throws(() => f.store.changeLifeBranch(f.actor, 'branch', { epoch: f.store.epoch, command_id: 'too-large-archive', expected }, 'archive'), { code: 'LIFE_BRANCH_TOO_LARGE' });
  assert.equal(f.store.db.prepare('SELECT MAX(seq) n FROM changes').get().n, cursor);
  assert.equal(f.store.db.prepare('SELECT COUNT(*) n FROM commands').get().n, commands);
  assert(f.store.lifeRecords().every(r => !r.deleted));
});

test('undoing initial empty root can remove the tree but later children prevent orphaning', t => {
  const f = fixture(t), created = f.write('root', lifeNodePayload('我'));
  assert.equal(f.store.undo(f.actor, created.command_id, { epoch: f.store.epoch, command_id: 'undo-empty-root' }).status, 'undone');
  const restored = f.store.restore(f.actor, 'root', { epoch: f.store.epoch, command_id: 'restore-root', base_version: 2 });
  assert.equal(restored.status, 'completed'); f.write('child', lifeNodePayload('子', 'root'));
  conflict(f.store.undo(f.actor, restored.command_id, { epoch: f.store.epoch, command_id: 'undo-root-with-child' }), 'LIFE_ROOT_REQUIRED');
  assert.equal(f.store.record('root').deleted, false); assert.equal(f.store.record('child').deleted, false);
});

test('a concurrently archived or restored root binds the stale branch request to a permanent conflict', t => {
  const f = fixture(t); basicTree(f); const oldArchive = f.branchInput(f.plan('a'));
  f.branch(f.plan('a'));
  const conflictArchive = f.store.changeLifeBranch(f.actor, 'a', oldArchive, 'archive'); conflict(conflictArchive, 'LIFE_BRANCH_CHANGED');
  const oldRestore = f.branchInput(f.plan('a', 'restore'));
  f.branch(f.plan('a', 'restore'));
  const conflictRestore = f.store.changeLifeBranch(f.actor, 'a', oldRestore, 'restore'); conflict(conflictRestore, 'LIFE_BRANCH_CHANGED');
  f.branch(f.plan('a'));
  assert.deepEqual(f.store.changeLifeBranch(f.actor, 'a', oldArchive, 'archive'), conflictArchive);
  assert.deepEqual(f.store.changeLifeBranch(f.actor, 'a', oldRestore, 'restore'), conflictRestore);
});
