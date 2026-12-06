import { createHash, randomUUID } from 'node:crypto';
import { mkdir, readFile, stat, open, rename, unlink } from 'node:fs/promises';
import { basename, join, extname } from 'node:path';
import { AtomicJsonStorage } from './shared.mjs';
import { validateBaseUrl } from './vault.mjs';

const MAX = 20 * 1024 * 1024;
const TYPES = { 'image/png': 'png', 'image/jpeg': 'jpg', 'image/gif': 'gif', 'image/webp': 'webp', 'application/pdf': 'pdf', 'text/csv':'csv', 'text/tab-separated-values':'tsv', 'application/vnd.ms-excel':'xls', 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet':'xlsx' };
const hash = bytes => createHash('sha256').update(bytes).digest('hex');
function sniff(bytes) {
  if (bytes.subarray(0, 8).equals(Buffer.from([137, 80, 78, 71, 13, 10, 26, 10]))) return 'image/png';
  if (bytes[0] === 255 && bytes[1] === 216 && bytes[2] === 255) return 'image/jpeg';
  if (['GIF87a', 'GIF89a'].includes(bytes.subarray(0, 6).toString())) return 'image/gif';
  if (bytes.subarray(0, 4).toString() === 'RIFF' && bytes.subarray(8, 12).toString() === 'WEBP') return 'image/webp';
  if (bytes.subarray(0, 5).toString() === '%PDF-') return 'application/pdf';
  throw Error('UNSUPPORTED_ATTACHMENT');
}
function sniffBill(bytes, filename) {
  const extension=extname(filename).toLowerCase();
  if(extension==='.pdf' && bytes.subarray(0,5).toString()==='%PDF-')return 'application/pdf';
  if(extension==='.xlsx' && bytes.subarray(0,4).equals(Buffer.from([80,75,3,4])) && bytes.includes(Buffer.from('[Content_Types].xml')) && bytes.includes(Buffer.from('xl/workbook.xml')))return 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet';
  if(extension==='.xls' && bytes.subarray(0,8).equals(Buffer.from([208,207,17,224,161,177,26,225])))return 'application/vnd.ms-excel';
  if(['.csv','.tsv'].includes(extension)){
    let text; for(const encoding of ['utf-8','gb18030'])try{text=new TextDecoder(encoding,{fatal:true}).decode(bytes);break;}catch{}
    if(text===undefined || /[\x00-\x08\x0b\x0c\x0e-\x1f]/.test(text) || /^\s*<(?:!doctype|html|script|svg)/i.test(text))throw Error('UNSUPPORTED_BILL_FILE');
    return extension==='.csv'?'text/csv':'text/tab-separated-values';
  }
  throw Error('UNSUPPORTED_BILL_FILE');
}
const verifiedMime=(bytes,file)=>['csv','tsv','xlsx','xls'].includes(TYPES[file.mime])?sniffBill(bytes,file.filename):sniff(bytes);
function metadata(value) {
  if (!value || !/^[a-f0-9]{64}$/.test(value.id) || !TYPES[value.mime] || !Number.isSafeInteger(value.size) || value.size < 0 || value.size > MAX || typeof value.filename !== 'string') throw Error('INVALID_ATTACHMENT');
  return value;
}

export class AttachmentLibrary {
  #serial = Promise.resolve();
  static async open({ directory, context, fetcher = fetch }) {
    const self = new AttachmentLibrary(); self.directory = directory; self.context = context; self.fetcher = fetcher;
    self.storage = new AtomicJsonStorage(join(directory, 'index.json'));
    self.document = await self.storage.load() ?? { version: 2, files: [] };
    if (![1,2].includes(self.document.version) || !Array.isArray(self.document.files)) throw Error('INVALID_ATTACHMENT_CACHE');
    for (const file of self.document.files) metadata(file);
    if(self.document.version===1){
      const backup=new AtomicJsonStorage(join(directory,'index-v1.backup.json')),oldBackup=await backup.load();
      if(oldBackup&&JSON.stringify(oldBackup)!==JSON.stringify(self.document))throw Error('ATTACHMENT_MIGRATION_CHANGED');
      if(!oldBackup)await backup.save(self.document);
      const migrated={version:2,files:self.document.files.map(file=>({...file,local_id:randomUUID(),server_scope:null}))};
      await self.storage.save(migrated);self.document=migrated;
    }
    const ids=new Set();for(const file of self.document.files){if(typeof file.local_id!=='string'||!file.local_id||ids.has(file.local_id)||!(file.server_scope===null||typeof file.server_scope==='string'&&validateBaseUrl(file.server_scope)===file.server_scope))throw Error('INVALID_ATTACHMENT_CACHE');ids.add(file.local_id);}
    return self;
  }
  snapshot() { return structuredClone(this.document.files); }
  async drain() { await this.#serial; }
  #run(fn) { const result = this.#serial.then(fn); this.#serial = result.catch(() => {}); return result; }
  async #remember(file) {
    const next = structuredClone(this.document), index = next.files.findIndex(row => row.local_id === file.local_id);
    if (index < 0) next.files.push(file); else next.files[index] = file;
    await this.storage.save(next); this.document = next;
  }
  #path(file) { metadata(file); return join(this.directory, `${file.id}.${TYPES[file.mime]}`); }
  async #verified(file) {
    const path = this.#path(file), size = (await stat(path)).size;
    if (size !== file.size || size > MAX) throw Error('ATTACHMENT_CACHE_CORRUPT');
    const bytes = await readFile(path);
    if (hash(bytes) !== file.id || verifiedMime(bytes,file) !== file.mime) throw Error('ATTACHMENT_CACHE_CORRUPT');
    return { path, bytes };
  }
  async #saveBytes(file, bytes) {
    await mkdir(this.directory, { recursive: true });
    const path = this.#path(file), temp = `${path}.${randomUUID()}.tmp`; let handle;
    try {
      handle = await open(temp, 'wx', 0o600); await handle.writeFile(bytes); await handle.sync(); await handle.close(); handle = null;
      await rename(temp, path);
    } catch (error) { await handle?.close().catch(() => {}); await unlink(temp).catch(() => {}); throw error; }
  }
  #capture() { try {const value=this.context();return {context:{baseUrl:validateBaseUrl(value.baseUrl),epoch:value.epoch,token:value.token}};}catch(error){return {error};} }
  #context(binding){if(binding.error)throw binding.error;return binding.context;}
  #find(id,binding){const exact=this.document.files.find(row=>row.local_id===id);if(exact)return exact;const rows=this.document.files.filter(row=>row.id===id),context=binding?.context;return rows.find(row=>row.server_scope===context?.baseUrl&&row.epoch===context?.epoch)??(rows.length===1?rows[0]:null);}
  #requireBinding(file,context){if(!file.server_scope)throw Error('ATTACHMENT_ORIGIN_UNKNOWN');if(file.server_scope!==context.baseUrl)throw Error('ATTACHMENT_SCOPE_CHANGED');if(file.epoch!==context.epoch)throw Error('SYNC_RESET_REQUIRED');}
  async #request(context,path, options = {}) {
    const { baseUrl, token } = context;
    const response = await this.fetcher(baseUrl + path, { ...options, redirect: 'error', signal: AbortSignal.timeout(20000), headers: { Authorization: `Bearer ${token}`, ...options.headers, 'X-Jingjing-Protocol': '4' } });
    if (!response.ok) { const error = await response.json().catch(() => ({})); throw Object.assign(new Error(error.error ?? 'ATTACHMENT_HTTP_ERROR'), { code: error.error }); }
    return response;
  }
  refresh() { const binding=this.#capture();return this.#run(async () => {
    const context=this.#context(binding);if(!context.epoch)throw Error('INITIAL_SYNC_REQUIRED');
    const response = await this.#request(context,'/v1/attachments'), result = await response.json();
    if (!Array.isArray(result.attachments)) throw Error('INVALID_ATTACHMENT_RESPONSE');
    for (const item of result.attachments) {
      if (!TYPES[item.mime] || item.status !== 'complete') continue;
      const current = this.document.files.find(row => row.id === item.id&&row.server_scope===context.baseUrl&&row.epoch===context.epoch);
      const cached=this.document.files.some(row=>row.id===item.id&&row.mime===item.mime&&row.size===item.size&&row.cached);
      await this.#remember({ ...metadata(item), local_id:current?.local_id??randomUUID(), server_scope:context.baseUrl,cached, uploadState: current?.uploadState === 'pending' ? 'pending' : 'complete', epoch:context.epoch });
    }
    return this.snapshot();
  }); }
  stageBillFile(path) { return this.stageFile(path,{bill:true}); }
  stageFile(path,{bill=false}={}) { const binding=this.#capture(); return this.#run(async()=>{
    const info=await stat(path); if(!info.isFile()||info.size>MAX)throw Error('ATTACHMENT_TOO_LARGE');
    const bytes=await readFile(path); if(bytes.length>MAX)throw Error('ATTACHMENT_TOO_LARGE');
    const context=binding.context,epoch=context?.epoch??null,scope=epoch?context?.baseUrl??null:null,id=hash(bytes);
    const existing=this.document.files.find(f=>f.id===id&&f.epoch===epoch&&f.server_scope===scope);
    const file={id,local_id:existing?.local_id??randomUUID(),server_scope:scope,epoch,filename:basename(path),mime:bill?sniffBill(bytes,basename(path)):sniff(bytes),size:bytes.length,status:'complete',cached:true,uploadState:existing?.uploadState==='complete'?'complete':'pending',local_stage:true};
    await this.#saveBytes(file,bytes);await this.#remember(file);return structuredClone(file);
  }); }
  bindLocal(id) { const binding=this.#capture(); return this.#run(async()=>{
    const context=this.#context(binding);if(!context.epoch)throw Error('INITIAL_SYNC_REQUIRED');
    const file=this.#find(id,binding);if(!file?.local_stage||file.server_scope!==null||file.epoch!==null)throw Error('ATTACHMENT_ORIGIN_UNKNOWN');
    await this.#verified(file);await this.#remember({...file,server_scope:context.baseUrl,epoch:context.epoch});return this.snapshot();
  }); }
  ready(id) { const binding=this.#capture(),context=binding.context;return Boolean(context&&this.document.files.some(f=>f.id===id&&f.server_scope===context.baseUrl&&f.epoch===context.epoch&&f.uploadState==='complete')); }
  async uploadPending() { const context=this.#capture().context;if(!context?.epoch)return; const failures=[];
    for(const file of this.snapshot().filter(f=>f.uploadState==='pending'&&f.server_scope===context.baseUrl&&f.epoch===context.epoch))try{await this.retry(file.local_id);}catch(error){failures.push({id:file.id,error:error.message});}
    return failures;
  }
  async cacheReferences(ids) { const errors=[];for(const id of [...new Set(ids)])try{await this.cache(id);}catch(error){errors.push({id,error:error.message});}return errors; }
  async cachedIds(ids) { const good=[];for(const id of [...new Set(ids)]){const file=this.#find(id,this.#capture());if(file?.cached)try{await this.#verified(file);good.push(id);}catch{}}return good; }
  async imageData(id) { const path=await this.cache(id),file=this.#find(id,this.#capture());if(!file?.mime.startsWith('image/'))throw Error('UNSUPPORTED_ATTACHMENT');const bytes=await readFile(path);return `data:${file.mime};base64,${bytes.toString('base64')}`; }
  uploadFile(path) { const binding=this.#capture();return this.#run(async () => {
    const context=this.#context(binding),{epoch,baseUrl}=context;if (!epoch) throw Error('INITIAL_SYNC_REQUIRED');
    const info = await stat(path); if (!info.isFile() || info.size > MAX) throw Error('ATTACHMENT_TOO_LARGE');
    const bytes = await readFile(path); if (bytes.length > MAX) throw Error('ATTACHMENT_TOO_LARGE');
    const id=hash(bytes),current=this.document.files.find(row=>row.id===id&&row.server_scope===baseUrl&&row.epoch===epoch);
    const file = { id,local_id:current?.local_id??randomUUID(),server_scope:baseUrl, filename: basename(path), mime: sniff(bytes), size: bytes.length, status: 'complete', cached: true, uploadState: 'pending', epoch };
    await this.#saveBytes(file, bytes); await this.#remember(file);
    return this.#upload(file, bytes,context);
  }); }
  async #upload(file, bytes,context) {
    this.#requireBinding(file,context);
    const response = await this.#request(context,`/v1/attachments/${file.id}?${new URLSearchParams({ filename: file.filename, epoch: file.epoch })}`,
      { method: 'PUT', headers: { 'Content-Type': file.mime }, body: bytes });
    const result = metadata(await response.json());
    if (result.id !== file.id || result.size !== file.size || result.mime !== file.mime || result.status !== 'complete') throw Error('INVALID_ATTACHMENT_RESPONSE');
    await this.#remember({ ...result,local_id:file.local_id,server_scope:file.server_scope, cached: true, uploadState: 'complete', epoch: file.epoch }); return this.snapshot();
  }
  retry(id) { const binding=this.#capture();return this.#run(async () => {
    const file = this.#find(id,binding); if (!file||file.uploadState!=='pending') throw Error('ATTACHMENT_NOT_FOUND');
    const context=this.#context(binding);this.#requireBinding(file,context);
    return this.#upload(file, (await this.#verified(file)).bytes,context);
  }); }
  cache(id, { force = false } = {}) { const binding=this.#capture();return this.#run(async () => {
    const file = this.#find(id,binding); if (!file) throw Error('ATTACHMENT_NOT_FOUND'); metadata(file);
    if (file.cached && !force) return (await this.#verified(file)).path;
    const context=this.#context(binding);this.#requireBinding(file,context);
    const response = await this.#request(context,`/v1/attachments/${file.id}/content`);
    const mime = response.headers.get('content-type')?.split(';')[0];
    if (mime !== file.mime || Number(response.headers.get('content-length')) !== file.size) throw Error('ATTACHMENT_INTEGRITY_ERROR');
    const reader = response.body.getReader(), chunks = []; let size = 0;
    try { for (;;) { const part = await reader.read(); if (part.done) break; size += part.value.length; if (size > MAX || size > file.size) throw Error('ATTACHMENT_TOO_LARGE'); chunks.push(Buffer.from(part.value)); } }
    catch (error) { await reader.cancel().catch(() => {}); throw error; }
    const bytes = Buffer.concat(chunks);
    if (size !== file.size || hash(bytes) !== file.id || verifiedMime(bytes,file) !== file.mime) throw Error('ATTACHMENT_INTEGRITY_ERROR');
    await this.#saveBytes(file, bytes); await this.#remember({ ...file, cached: true }); return this.#path(file);
  }); }
}
