import { readFile, stat, open } from 'node:fs/promises';
import { setTimeout as delay } from 'node:timers/promises';
import { AtomicJsonStorage } from './shared.mjs';

export function validateBaseUrl(value) {
  let url;
  try { url = new URL(value); } catch { throw Error('INVALID_SERVER_URL'); }
  if (url.username || url.password || url.search || url.hash || url.pathname !== '/' ||
      !(url.protocol === 'https:' || (url.protocol === 'http:' && ['localhost', '127.0.0.1', '[::1]'].includes(url.hostname)))) throw Error('INVALID_SERVER_URL');
  return url.origin;
}

/** Only instantiated in the Electron main process; the encryption API is injected for tests. */
export class CredentialVault {
  constructor(path, crypto) { this.storage = new AtomicJsonStorage(path); this.crypto = crypto; this.value = null; }
  async open() {
    const file = await this.storage.load();
    if (!file) return this;
    if (!(await this.crypto.isAvailable()) || file.version !== 1 || typeof file.encrypted !== 'string') throw Error('CREDENTIALS_LOCKED');
    try { this.value = JSON.parse(await this.crypto.decrypt(Buffer.from(file.encrypted, 'base64'))); }
    catch { throw Error('CREDENTIALS_LOCKED'); }
    return this;
  }
  info(baseUrl) {
    return { configured: Boolean(this.value?.token && this.value.baseUrl === baseUrl), name: this.value?.name ?? '', id: this.value?.id ?? '', expires_at: this.value?.expires_at ?? null, boundElsewhere: Boolean(this.value && this.value.baseUrl !== baseUrl) };
  }
  token(baseUrl) {
    if (!this.info(baseUrl).configured) throw Error('IMPORT_CREDENTIALS');
    return this.value.token;
  }
  async importFile(path, baseUrl, beforeSave) {
    if ((await stat(path)).size > 16384) throw Error('INVALID_CREDENTIAL_FILE');
    let value;
    try { value = JSON.parse(await readFile(path, 'utf8')); } catch { throw Error('INVALID_CREDENTIAL_FILE'); }
    return this.save(value, baseUrl, beforeSave);
  }
  async pending(pending) { await this.persist({...this.value,pending}); }
  async persist(next) {
    if (!(await this.crypto.isAvailable())) throw Error('SECURE_STORAGE_UNAVAILABLE');
    const encrypted = await this.crypto.encrypt(JSON.stringify(next));
    await this.crypto.ensureDurable?.();
    await this.storage.save({version:1,encrypted:encrypted.toString('base64')});
    this.value=next;
  }
  async save(value, baseUrl, beforeSave) {
    baseUrl = validateBaseUrl(baseUrl);
    if (!value || !/^[A-Za-z0-9_-]{20,200}$/.test(value.token ?? '') || value.role !== 'owner' ||
        typeof value.name !== 'string' || value.name.length > 100) throw Error('OWNER_CREDENTIALS_REQUIRED');
    if (!(await this.crypto.isAvailable())) throw Error('SECURE_STORAGE_UNAVAILABLE');
    const next = { token: value.token, name: value.name, id: value.id, role: value.role, expires_at: value.expires_at, baseUrl, ...(this.value?.pending && this.value.pending.token !== value.token ? {pending:this.value.pending} : {}) };
    await beforeSave?.(next);
    await this.persist(next);
    return this.info(baseUrl);
  }
}

/** Electron 45 Windows may defer its first profile key write. Never acknowledge a
 * saved credential until that OS-wrapped key exists durably; never rewrite it.
 * https://github.com/electron/electron/issues/55978 */
export async function waitForWindowsProfileKey(path,{timeoutMs=30000,pollMs=100}={}) {
  const deadline=Date.now()+timeoutMs;
  do {
    let handle;
    try { handle=await open(path,'r+');const state=JSON.parse(await handle.readFile('utf8'));if(typeof state.os_crypt?.encrypted_key==='string'&&state.os_crypt.encrypted_key.length>32){await handle.sync();return;} }
    catch(error){if(!['ENOENT','EBUSY','EPERM'].includes(error.code)&&!(error instanceof SyntaxError))throw error;}
    finally{await handle?.close();}
    if(Date.now()>=deadline)throw Error('SECURE_STORAGE_PENDING');
    await delay(pollMs);
  }while(true);
}
