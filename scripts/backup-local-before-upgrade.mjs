import { DatabaseSync } from 'node:sqlite';
import { mkdirSync, writeFileSync, readFileSync } from 'node:fs';
import { resolve, dirname, join } from 'node:path';
import { fileURLToPath } from 'node:url';
import { createHash, randomUUID } from 'node:crypto';

// Database-only snapshot of this workspace's existing development backend.
// Attachments remain in the original data directory and are not changed by schema migration.
const root = resolve(dirname(fileURLToPath(import.meta.url)), '..');
const data = join(root, 'foundation/data');
const directory = join(data, 'upgrade-backups', randomUUID());
mkdirSync(directory, { recursive: true });
const destination = join(directory, 'before-upgrade.sqlite');
const db = new DatabaseSync(join(data, 'jingjing.sqlite'), { readOnly: true });
try {
  const schema = db.prepare('PRAGMA user_version').get().user_version;
  db.prepare('VACUUM INTO ?').run(destination);
  const copy = new DatabaseSync(destination, { readOnly: true });
  try {
    if (copy.prepare('PRAGMA integrity_check').get().integrity_check !== 'ok') throw Error('BACKUP_INTEGRITY_FAILED');
    if (copy.prepare('PRAGMA user_version').get().user_version !== schema) throw Error('BACKUP_SCHEMA_CHANGED');
  } finally { copy.close(); }
  const manifest = { created_at: new Date().toISOString(), kind: 'database-only-before-upgrade', schema,
    sha256: createHash('sha256').update(readFileSync(destination)).digest('hex'), original_database: join(data, 'jingjing.sqlite') };
  writeFileSync(join(directory, 'manifest.json'), JSON.stringify(manifest, null, 2), { flag: 'wx', mode: 0o600 });
  console.log(JSON.stringify({ snapshot: destination, schema, integrity: 'ok' }));
} finally { db.close(); }
