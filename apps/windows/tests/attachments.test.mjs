import test from 'node:test';
import assert from 'node:assert/strict';
import { mkdir, mkdtemp, readFile, writeFile, rm } from 'node:fs/promises';
import { join, resolve, sep } from 'node:path';
import { fileURLToPath } from 'node:url';
import { once } from 'node:events';
import { Store } from '../../../foundation/store.mjs';
import { Attachments } from '../../../foundation/attachments.mjs';
import { createServer } from '../../../foundation/server.mjs';
import { AttachmentLibrary } from '../attachment-library.mjs';

const testRoot = fileURLToPath(new URL('../.test-data/', import.meta.url));
const png = fileURLToPath(new URL('../assets/icon.png', import.meta.url));
async function fixture(t) {
  await mkdir(testRoot, { recursive: true }); const root = await mkdtemp(join(testRoot, 'attachments-'));
  const store = new Store(join(root, 'server.sqlite')), device = store.issueDevice('Attachments test');
  const attachments = new Attachments(store, { directory: join(root, 'server-files') });
  const server = createServer(store, { attachments, logger() {} }); server.listen(0, '127.0.0.1'); await once(server, 'listening');
  t.after(async () => { await new Promise(done => server.close(done)); store.close(); assert.ok(resolve(root).startsWith(resolve(testRoot) + sep)); await rm(root, { recursive: true, force: true }); });
  const context = () => ({ baseUrl: `http://127.0.0.1:${server.address().port}`, epoch: store.epoch, token: device.token });
  const one = await AttachmentLibrary.open({ directory: join(root, 'client-one'), context });
  const two = await AttachmentLibrary.open({ directory: join(root, 'client-two'), context });
  return { root, store, device, one, two, context };
}

test('real HTTP image upload/download validates hash and persists a file that opens offline after restart', async t => {
  const f = await fixture(t); await f.one.uploadFile(png); const uploaded = f.one.snapshot()[0];
  assert.equal(uploaded.uploadState, 'complete'); assert.equal(uploaded.cached, true);
  await f.two.refresh(); assert.equal(f.two.snapshot()[0].cached, false);
  const path = await f.two.cache(uploaded.id); assert.deepEqual(await readFile(path), await readFile(png));
  const reopened = await AttachmentLibrary.open({ directory: join(f.root, 'client-two'), context: f.context, fetcher: async () => { throw Error('offline'); } });
  assert.equal(await reopened.cache(uploaded.id), path); assert.equal(reopened.snapshot()[0].cached, true);
});

test('interrupted upload retains the staged file and original epoch for retry', async t => {
  const f = await fixture(t); f.one.fetcher = async () => { throw Error('offline'); };
  await assert.rejects(f.one.uploadFile(png), /offline/);
  const staged = f.one.snapshot()[0]; assert.equal(staged.uploadState, 'pending'); assert.equal(staged.epoch, f.store.epoch);
  const reopened = await AttachmentLibrary.open({ directory: join(f.root, 'client-one'), context: f.context });
  await reopened.retry(staged.id); assert.equal(reopened.snapshot()[0].uploadState, 'complete');
});

test('tampered download and corrupted local cache cannot become openable files', async t => {
  const f = await fixture(t); await f.one.uploadFile(png); const id = f.one.snapshot()[0].id; await f.two.refresh();
  f.two.fetcher = async (...args) => {
    const response = await fetch(...args);
    if (!String(args[0]).endsWith('/content')) return response;
    const bytes = Buffer.from(await response.arrayBuffer()); bytes[bytes.length - 1] ^= 1;
    return new Response(bytes, { headers: response.headers });
  };
  await assert.rejects(f.two.cache(id), /ATTACHMENT_INTEGRITY_ERROR/); assert.equal(f.two.snapshot()[0].cached, false);
  f.two.fetcher = fetch; const path = await f.two.cache(id);
  const bytes = await readFile(path); bytes[bytes.length - 1] ^= 1; await writeFile(path, bytes);
  await assert.rejects(f.two.cache(id), /ATTACHMENT_CACHE_CORRUPT/);
  await f.two.cache(id, { force: true }); assert.deepEqual(await readFile(path), await readFile(png));
});

test('HTML disguised as a PNG and oversized attachments are rejected before upload', async t => {
  const f = await fixture(t), fake = join(f.root, 'fake.png'), large = join(f.root, 'large.pdf');
  await writeFile(fake, '<html><script>alert(1)</script></html>');
  await assert.rejects(f.one.uploadFile(fake), /UNSUPPORTED_ATTACHMENT/);
  await writeFile(large, Buffer.alloc(20 * 1024 * 1024 + 1));
  await assert.rejects(f.one.uploadFile(large), /ATTACHMENT_TOO_LARGE/);
  assert.equal(f.one.snapshot().length, 0);
});

test('pending upload preserves original scope and epoch, blocks a same-epoch clone, and still opens cached bytes',async t=>{
  const f=await fixture(t),original=f.context();let context=original,calls=0;f.one.context=()=>context;f.one.fetcher=async()=>{throw Error('offline');};
  await assert.rejects(f.one.uploadFile(png),/offline/);const file=f.one.snapshot()[0];assert.equal(file.server_scope,original.baseUrl);
  f.one.fetcher=async(...args)=>{calls++;return fetch(...args);};context={...original,baseUrl:'http://127.0.0.1:48999',token:'another-token'};
  await assert.rejects(f.one.retry(file.local_id),/ATTACHMENT_SCOPE_CHANGED/);assert.equal(calls,0);assert.deepEqual(await readFile(await f.one.cache(file.local_id)),await readFile(png));
  context={...original,epoch:'restored-history'};await assert.rejects(f.one.retry(file.local_id),/SYNC_RESET_REQUIRED/);assert.equal(calls,0);
  context=original;await f.one.retry(file.local_id);assert.equal(calls,1);assert.equal(f.one.snapshot()[0].server_scope,original.baseUrl);
});

test('queued and in-flight attachment operations keep their captured URL token and epoch when settings change',async t=>{
  const f=await fixture(t),original=f.context();let context=original,release,entered;const started=new Promise(resolve=>entered=resolve),gate=new Promise(resolve=>release=resolve),requests=[];
  f.one.context=()=>context;f.one.fetcher=async(url,options)=>{requests.push({url,authorization:options.headers.Authorization});if(options.method==='PUT'){entered();await gate;}return fetch(url,options);};
  const upload=f.one.uploadFile(png);await started;const refresh=f.one.refresh();context={baseUrl:'http://127.0.0.1:48999',epoch:'new-epoch',token:'new-token'};release();await upload;await refresh;
  assert.equal(requests.length,2);assert.ok(requests.every(row=>row.url.startsWith(original.baseUrl)&&row.authorization===`Bearer ${original.token}`));assert.equal(f.one.snapshot()[0].server_scope,original.baseUrl);assert.equal(f.one.snapshot()[0].epoch,original.epoch);
});

test('legacy pending attachment provenance is unknown after migration and refresh cannot silently rebind it',async t=>{
  const f=await fixture(t);f.one.fetcher=async()=>{throw Error('offline');};await assert.rejects(f.one.uploadFile(png),/offline/);const staged=f.one.snapshot()[0];
  const legacy={version:1,files:[{...staged}]};delete legacy.files[0].local_id;delete legacy.files[0].server_scope;
  await writeFile(join(f.root,'client-one','index.json'),JSON.stringify(legacy));
  const reopened=await AttachmentLibrary.open({directory:join(f.root,'client-one'),context:f.context});const unknown=reopened.snapshot()[0];
  assert.equal(unknown.server_scope,null);await assert.rejects(reopened.retry(unknown.local_id),/ATTACHMENT_ORIGIN_UNKNOWN/);
  assert.deepEqual(JSON.parse(await readFile(join(f.root,'client-one','index-v1.backup.json'),'utf8')),legacy);
  await f.two.uploadFile(png);await reopened.refresh();assert.equal(reopened.snapshot().length,2);
  assert.equal(reopened.snapshot().find(row=>row.local_id===unknown.local_id).uploadState,'pending');assert.equal(reopened.snapshot().find(row=>row.local_id===unknown.local_id).server_scope,null);
  assert.deepEqual(await readFile(await reopened.cache(unknown.local_id)),await readFile(png));await reopened.uploadFile(png);assert.equal(reopened.snapshot().length,2);assert.equal(reopened.snapshot().find(row=>row.server_scope===f.context().baseUrl).uploadState,'complete');
});

test('uncached attachment from another scope cannot be downloaded with current credentials',async t=>{
  const f=await fixture(t);await f.one.uploadFile(png);await f.two.refresh();const file=f.two.snapshot()[0],old=f.context();let calls=0;
  f.two.context=()=>({...old,baseUrl:'http://127.0.0.1:48999',token:'new-token'});f.two.fetcher=async()=>{calls++;throw Error('must not request');};
  await assert.rejects(f.two.cache(file.local_id),/ATTACHMENT_SCOPE_CHANGED/);assert.equal(calls,0);assert.equal(f.two.snapshot()[0].cached,false);
});
