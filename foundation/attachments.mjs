import { createHash, randomUUID } from 'node:crypto';
import {
  closeSync, fstatSync, fsyncSync, linkSync, lstatSync, mkdirSync,
  openSync, readSync, realpathSync, unlinkSync, writeSync
} from 'node:fs';
import { join, resolve } from 'node:path';
import { Fault } from './store.mjs';

export const DEFAULT_ATTACHMENT_LIMIT = 20 * 1024 * 1024;
const SHA256 = /^[a-f0-9]{64}$/;
const MIME = /^[a-zA-Z0-9!#$&^_.+-]+\/[a-zA-Z0-9!#$&^_.+-]+$/;
const fail = (code, status = 409) => { throw new Fault(code, status); };

function requireHash(id) {
  if (typeof id !== 'string' || !SHA256.test(id))
    fail('INVALID_ATTACHMENT_ID', 400);
  return id;
}

function uploadOptions(options) {
  if (!options || typeof options !== 'object' || Array.isArray(options))
    fail('INVALID_ATTACHMENT_OPTIONS', 400);
  const id = requireHash(options.expectedSha256);
  const filename = options.filename ?? 'attachment';
  const mime = options.mime ?? 'application/octet-stream';
  if (
    typeof filename !== 'string' || !filename.trim() || filename.length > 255 ||
    /[\u0000-\u001f\u007f]/.test(filename) ||
    typeof mime !== 'string' || mime.length > 127 || !MIME.test(mime)
  )
    fail('INVALID_ATTACHMENT_METADATA', 400);
  return { id, filename, mime: mime.toLowerCase(), epoch: options.epoch };
}

function safeDirectory(path) {
  mkdirSync(path, { recursive: true, mode: 0o700 });
  const info = lstatSync(path);
  if (!info.isDirectory() || info.isSymbolicLink())
    fail('UNSAFE_ATTACHMENT_PATH', 500);
}

function removeTemporary(path) {
  try { unlinkSync(path); }
  catch (error) { if (error.code !== 'ENOENT') throw error; }
}

function syncDirectory(path) {
  // POSIX needs the new directory entry flushed as well as the file contents.
  // Node does not expose a portable directory fsync on Windows.
  if (process.platform === 'win32') return;
  const descriptor = openSync(path, 'r');
  try { fsyncSync(descriptor); }
  finally { closeSync(descriptor); }
}

/**
 * Immutable binary transfer only. Uploading does not attach a file to a note,
 * schedule or bill and never executes an AI proposal. Business associations must
 * use the owning entity's versioned command and confirmation flow separately.
 *
 * The configured directory is administrator controlled. Client filenames and
 * MIME types are untrusted display metadata; never use them as paths, HTML or raw
 * HTTP headers. A server should serve downloads as attachments with nosniff.
 */
export class Attachments {
  constructor(store, { directory, maxBytes = DEFAULT_ATTACHMENT_LIMIT } = {}) {
    if (typeof directory !== 'string' || !directory.trim())
      fail('ATTACHMENT_DIRECTORY_REQUIRED', 500);
    if (!Number.isSafeInteger(maxBytes) || maxBytes < 1)
      fail('INVALID_ATTACHMENT_LIMIT', 500);
    this.store = store;
    this.maxBytes = maxBytes;
    safeDirectory(resolve(directory));
    this.directory = realpathSync(resolve(directory));
    this.objectsDirectory = join(this.directory, 'objects');
    this.stagingDirectory = join(this.directory, '.staging');
    safeDirectory(this.objectsDirectory);
    safeDirectory(this.stagingDirectory);
    store.db.exec(`
      CREATE TABLE IF NOT EXISTS attachments (
        id TEXT PRIMARY KEY,
        status TEXT NOT NULL CHECK(status IN ('incomplete', 'complete')),
        size INTEGER,
        filename TEXT NOT NULL,
        mime TEXT NOT NULL,
        created_at INTEGER NOT NULL,
        updated_at INTEGER NOT NULL,
        CHECK((status = 'incomplete' AND size IS NULL) OR
              (status = 'complete' AND size IS NOT NULL AND size >= 0))
      );
    `);
  }

  #assertDirectories() {
    for (const path of [this.directory, this.objectsDirectory, this.stagingDirectory]) {
      const info = lstatSync(path);
      if (!info.isDirectory() || info.isSymbolicLink())
        fail('UNSAFE_ATTACHMENT_PATH', 500);
    }
  }

  #path(id) {
    requireHash(id);
    this.#assertDirectories();
    return join(this.objectsDirectory, id);
  }

  #row(id) {
    const row = this.store.db.prepare('SELECT * FROM attachments WHERE id=?').get(id);
    return row ? { ...row } : null;
  }

  #verifyFile(id, size) {
    const path = this.#path(id);
    let descriptor;
    try {
      const info = lstatSync(path);
      if (!info.isFile() || info.isSymbolicLink())
        fail('UNSAFE_ATTACHMENT_PATH', 500);
      if (info.size !== size) fail('ATTACHMENT_INTEGRITY_FAILED');
      descriptor = openSync(path, 'r');
      if (fstatSync(descriptor).size !== size) fail('ATTACHMENT_INTEGRITY_FAILED');
      const buffer = Buffer.allocUnsafe(64 * 1024), hash = createHash('sha256');
      let count, total = 0;
      while ((count = readSync(descriptor, buffer, 0, buffer.length, null)) > 0) {
        total += count;
        hash.update(buffer.subarray(0, count));
      }
      if (total !== size || hash.digest('hex') !== id)
        fail('ATTACHMENT_INTEGRITY_FAILED');
      return path;
    } catch (error) {
      if (error instanceof Fault) throw error;
      if (error.code === 'ENOENT') fail('ATTACHMENT_MISSING');
      fail('ATTACHMENT_IO_ERROR', 500);
    } finally {
      if (descriptor !== undefined) closeSync(descriptor);
    }
  }

  /** Full-stream retry is supported; byte-range resume is deliberately absent. */
  async upload(actor, readable, options) {
    this.store.owner(actor);
    const { id, filename, mime, epoch } = uploadOptions(options);
    this.store.requireEpoch(epoch);
    if (!readable || typeof readable[Symbol.asyncIterator] !== 'function')
      fail('INVALID_ATTACHMENT_STREAM', 400);
    const destination = this.#path(id);
    const temporary = join(this.stagingDirectory, randomUUID() + '.part');
    this.store.tx(() => {
      this.store.db.prepare(`
        INSERT OR IGNORE INTO attachments
          (id,status,size,filename,mime,created_at,updated_at)
        VALUES(?,'incomplete',NULL,?,?,?,?)
      `).run(id, filename, mime, this.store.clock(), this.store.clock());
    });

    let descriptor, size = 0;
    try {
      descriptor = openSync(temporary, 'wx', 0o600);
      const hash = createHash('sha256');
      try {
        for await (const chunk of readable) {
          if (!(chunk instanceof Uint8Array)) fail('INVALID_ATTACHMENT_CHUNK', 400);
          if (size + chunk.byteLength > this.maxBytes) fail('ATTACHMENT_TOO_LARGE', 413);
          const bytes = Buffer.from(chunk.buffer, chunk.byteOffset, chunk.byteLength);
          let offset = 0;
          while (offset < bytes.length) {
            let written;
            try { written = writeSync(descriptor, bytes, offset, bytes.length - offset); }
            catch { fail('ATTACHMENT_IO_ERROR', 500); }
            if (!written) fail('ATTACHMENT_IO_ERROR', 500);
            offset += written;
          }
          size += bytes.length;
          hash.update(bytes);
        }
      } catch (error) {
        if (error instanceof Fault) throw error;
        fail('UPLOAD_INTERRUPTED', 400);
      }
      if (hash.digest('hex') !== id) fail('ATTACHMENT_CHECKSUM_MISMATCH', 422);
      fsyncSync(descriptor);
      closeSync(descriptor);
      descriptor = undefined;

      // No await between final authorization, exclusive publication and commit.
      // A crash after link but before commit leaves an unreadable incomplete row;
      // a complete retry verifies and reuses that already-published object.
      return this.store.tx(() => {
        this.store.owner(actor);
        this.store.requireEpoch(epoch);
        this.#assertDirectories();
        try { linkSync(temporary, destination); }
        catch (error) { if (error.code !== 'EEXIST') throw error; }
        syncDirectory(this.objectsDirectory);
        this.#verifyFile(id, size);
        const previous = this.#row(id);
        if (previous.status === 'complete') return previous;
        this.store.db.prepare(`
          UPDATE attachments SET status='complete',size=?,filename=?,mime=?,updated_at=?
          WHERE id=? AND status='incomplete'
        `).run(size, filename, mime, this.store.clock(), id);
        return this.#row(id);
      });
    } catch (error) {
      if (error instanceof Fault) throw error;
      fail('ATTACHMENT_IO_ERROR', 500);
    } finally {
      if (descriptor !== undefined) closeSync(descriptor);
      removeTemporary(temporary);
    }
  }

  get(actor, id) {
    this.store.active(actor);
    requireHash(id);
    const metadata = this.#row(id);
    if (!metadata) fail('ATTACHMENT_NOT_FOUND', 404);
    if (metadata.status !== 'complete') fail('ATTACHMENT_INCOMPLETE');
    return { metadata, path: this.#verifyFile(id, metadata.size) };
  }

  list(actor) {
    this.store.active(actor);
    return this.store.db.prepare('SELECT * FROM attachments ORDER BY id').all()
      .map(row => ({ ...row }));
  }

  /** Build from the backup database snapshot, then copy exactly these objects. */
  manifest(actor) {
    const files = this.list(actor).filter(row => row.status === 'complete').map(row => {
      this.get(actor, row.id);
      return {
        id: row.id, sha256: row.id, size: row.size,
        filename: row.filename, mime: row.mime,
        relative_path: 'objects/' + row.id
      };
    });
    return { schema: 1, kind: 'attachments', files };
  }

  /** Verify a restored database/file bundle before making the new server live. */
  verifyManifest(actor, manifest) {
    this.store.active(actor);
    if (!manifest || manifest.schema !== 1 || manifest.kind !== 'attachments' ||
        !Array.isArray(manifest.files))
      fail('INVALID_ATTACHMENT_MANIFEST', 400);
    const rows = this.list(actor).filter(row => row.status === 'complete');
    if (manifest.files.length !== rows.length) fail('ATTACHMENT_MANIFEST_MISMATCH');
    const remaining = new Map(rows.map(row => [row.id, row]));
    for (const file of manifest.files) {
      if (!file || typeof file.id !== 'string' || !SHA256.test(file.id) || file.sha256 !== file.id ||
          file.relative_path !== 'objects/' + file.id ||
          !Number.isSafeInteger(file.size) || file.size < 0)
        fail('INVALID_ATTACHMENT_MANIFEST', 400);
      const row = remaining.get(file.id);
      if (!row || row.size !== file.size || row.filename !== file.filename || row.mime !== file.mime)
        fail('ATTACHMENT_MANIFEST_MISMATCH');
      this.get(actor, file.id);
      remaining.delete(file.id);
    }
    return { status: 'verified', count: rows.length };
  }
}
