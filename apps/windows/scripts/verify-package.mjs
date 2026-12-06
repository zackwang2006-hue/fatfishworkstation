import assert from 'node:assert/strict';
import { readFile, writeFile, stat, mkdir } from 'node:fs/promises';
import { createReadStream } from 'node:fs';
import { createHash } from 'node:crypto';
import { spawnSync } from 'node:child_process';
import { join } from 'node:path';
import { fileURLToPath } from 'node:url';

const root = fileURLToPath(new URL('..', import.meta.url));
const { version } = JSON.parse(await readFile(join(root, 'package.json'), 'utf8'));
const sevenZip = join(process.env.LOCALAPPDATA, 'electron-builder/Cache/7zip@1.0.0/7zip-win-x64-a34pt/bin/7za.exe');
const zip = join(root, 'dist', `WhaleWorkbench-${version}-win-x64-portable.zip`);
const digest = bytes => createHash('sha256').update(bytes).digest('hex');
const files = ['package.json', 'main.mjs', 'preload.cjs', 'controller.mjs', 'vault.mjs', 'attachment-library.mjs', 'shared.mjs', 'local-database.mjs', 'reminders.mjs', 'note-drafts.mjs', 'auto-sync.mjs', 'rich-note.mjs', 'ui/rich.js', 'ui/index.html', 'ui/styles.css', 'ui/app.js', 'ui/schedule.js', 'ui/notes.js', 'scripts/electron-smoke.mjs'];
const sourceHashes={};
for (const name of files) {
  const result = spawnSync(sevenZip, ['e', zip, `resources/app/${name}`, '-so'], { windowsHide: true, maxBuffer: 1024 * 1024 });
  assert.equal(result.status, 0, result.stderr.toString());
  assert.equal(digest(result.stdout), digest(await readFile(join(root, name))), `Packaged file differs: ${name}`);
  sourceHashes[name]=digest(result.stdout);
}
for (const name of ['client/offline-queue.mjs', 'client/server-cache.mjs', 'contracts/event.mjs', 'contracts/record.mjs', 'contracts/draft.mjs']) {
  const result = spawnSync(sevenZip, ['e', zip, `resources/app/vendor/foundation/${name}`, '-so'], { windowsHide: true, maxBuffer: 1024 * 1024 });
  assert.equal(result.status, 0); assert.equal(digest(result.stdout), digest(await readFile(join(root, '../../foundation', name))), `Shared contract mismatch: ${name}`);
  sourceHashes['vendor/foundation/'+name]=digest(result.stdout);
}
const listing = spawnSync(sevenZip, ['l', '-slt', zip], { windowsHide: true, encoding: 'utf8', maxBuffer: 2 * 1024 * 1024 });
assert.equal(listing.status, 0);
for (const forbidden of ['.credentials.json', '.sqlite', '.smoke-data', 'electron-profile', 'outbox.json']) assert.equal(listing.stdout.includes(forbidden), false, `Private/test data in package: ${forbidden}`);
const artifacts = [];
for (const name of [`WhaleWorkbench-${version}-win-x64-portable.zip`, `WhaleWorkbench-${version}-setup.exe`]) {
  const path = join(root, 'dist', name), hash = createHash('sha256');
  for await (const bytes of createReadStream(path)) hash.update(bytes);
  artifacts.push({ name, bytes: (await stat(path)).size, sha256: hash.digest('hex') });
}
const evidenceDirectory = join(root, 'evidence', version); await mkdir(evidenceDirectory, { recursive: true });
await writeFile(join(evidenceDirectory, 'artifacts.json'), JSON.stringify({ verifiedAt: new Date().toISOString(), version, packagedSourceFilesMatched: files.length, sharedModulesMatched: 5, sourceHashes, excludedTestAndCredentialData: true, artifacts }, null, 2));
console.log(JSON.stringify({ ok: true, matched: files.length, artifacts }));

