/** Snapshot without importing Store: importing a new Store would migrate BEFORE backup. */
import { DatabaseSync } from 'node:sqlite';
import { createHash, randomUUID } from 'node:crypto';
import { constants, copyFileSync, existsSync, lstatSync, mkdirSync, readFileSync, unlinkSync, writeFileSync } from 'node:fs';
import { dirname, join, resolve } from 'node:path';
import { pathToFileURL } from 'node:url';
const sha = path => createHash('sha256').update(readFileSync(path)).digest('hex');
function regular(path) { const info = lstatSync(path); if (!info.isFile() || info.isSymbolicLink()) throw Error('UNSAFE_SNAPSHOT_FILE'); return info; }

export function snapshotBeforeUpgrade(dataDirectory, destination) {
  const source = resolve(dataDirectory), target = resolve(destination ?? join(source, 'upgrade-backups', randomUUID()));
  const sourceDatabase = join(source, 'jingjing.sqlite'); regular(sourceDatabase);
  if (existsSync(target)) throw Error('DESTINATION_EXISTS');
  mkdirSync(dirname(target), { recursive: true }); mkdirSync(target);
  const marker = join(target, '.snapshot-incomplete'); writeFileSync(marker, 'incomplete', { flag: 'wx' });
  const database = join(target, 'database.sqlite'), active = new DatabaseSync(sourceDatabase);
  try { active.prepare('VACUUM INTO ?').run(database); } finally { active.close(); }
  const db = new DatabaseSync(database, { readOnly: true }); let report;
  try {
    if (db.prepare('PRAGMA integrity_check').get().integrity_check !== 'ok') throw Error('SNAPSHOT_INTEGRITY_FAILED');
    const tables = new Set(db.prepare("SELECT name FROM sqlite_master WHERE type='table'").all().map(row => row.name));
    const counts = Object.fromEntries(['records', 'commands', 'changes', 'proposals', 'conflicts', 'devices'].filter(name => tables.has(name)).map(name => [name, db.prepare(`SELECT COUNT(*) AS n FROM ${name}`).get().n]));
    const files = tables.has('attachments') ? db.prepare("SELECT id,size FROM attachments WHERE status='complete'").all() : [];
    mkdirSync(join(target, 'attachments', 'objects'), { recursive: true });
    for (const file of files) {
      if (!/^[a-f0-9]{64}$/.test(file.id) || !Number.isSafeInteger(file.size) || file.size < 0) throw Error('INVALID_ATTACHMENT_METADATA');
      const from = join(source, 'attachments', 'objects', file.id), to = join(target, 'attachments', 'objects', file.id);
      if (regular(from).size !== file.size || sha(from) !== file.id) throw Error('ATTACHMENT_INTEGRITY_FAILED');
      copyFileSync(from, to, constants.COPYFILE_EXCL);
      if (regular(to).size !== file.size || sha(to) !== file.id) throw Error('ATTACHMENT_INTEGRITY_FAILED');
    }
    report = { kind: 'jingjing-preupgrade-snapshot', created_at: new Date().toISOString(), schema: db.prepare('PRAGMA user_version').get().user_version,
      source_epoch: tables.has('metadata') ? db.prepare("SELECT value FROM metadata WHERE key='epoch'").get()?.value : null,
      database: { file: 'database.sqlite', sha256: sha(database) }, counts, attachments: files, destination: target };
    writeFileSync(join(target, 'manifest.json'), JSON.stringify(report, null, 2) + '\n', { flag: 'wx', mode: 0o600 });
  } finally { db.close(); }
  unlinkSync(marker); return report;
}
if (process.argv[1] && pathToFileURL(resolve(process.argv[1])).href === import.meta.url) {
  if (!process.argv[2]) throw Error('Usage: node scripts/snapshot-before-upgrade.mjs <data-directory> [new-destination]');
  console.log(JSON.stringify(snapshotBeforeUpgrade(process.argv[2], process.argv[3])));
}
