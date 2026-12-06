import {createHash} from 'node:crypto';
import {copyFileSync,constants,mkdirSync,readFileSync,writeFileSync,existsSync,unlinkSync} from 'node:fs';
import {dirname,resolve} from 'node:path';
import {Store,Fault} from './store.mjs';
const checksum=path=>createHash('sha256').update(readFileSync(path)).digest('hex');

export function backup(store,actor,destination){
  const target=resolve(destination);
  if(existsSync(target)||existsSync(target+'.manifest.json'))throw new Fault('DESTINATION_EXISTS');
  mkdirSync(dirname(target),{recursive:true});
  store.backup(actor,target);
  const manifest={schema:1,kind:'database-only',sha256:checksum(target),source_epoch:store.epoch,created_at:new Date().toISOString()};
  writeFileSync(target+'.manifest.json',JSON.stringify(manifest,null,2),{flag:'wx',mode:0o600});
  return manifest;
}

/** Restore into a NEW database. Never overwrite a running or existing database. */
export function restore(source,destination){
  const src=resolve(source),target=resolve(destination),manifest=JSON.parse(readFileSync(src+'.manifest.json','utf8'));
  if(manifest.schema!==1||manifest.kind!=='database-only'||checksum(src)!==manifest.sha256)throw new Fault('BACKUP_CHECKSUM_MISMATCH');
  const marker=target+'.restore-incomplete';
  if([target,target+'-wal',target+'-shm',marker].some(existsSync))throw new Fault('DESTINATION_EXISTS');
  mkdirSync(dirname(target),{recursive:true});writeFileSync(marker,'incomplete',{flag:'wx'});copyFileSync(src,target,constants.COPYFILE_EXCL);
  const restored=new Store(target);
  let result;
  try{
    if(restored.db.prepare('PRAGMA integrity_check').get().integrity_check!=='ok')throw new Fault('INTEGRITY_CHECK_FAILED');
    prepareRestoredDatabase(restored);
    result={status:'restored',path:target,epoch:restored.epoch,sessions:'revoked'};
  }finally{restored.close();}
  unlinkSync(marker);return result;
}

export function prepareRestoredDatabase(store){
  store.invalidateAllDevices();
  store.tx(()=>store.memory.restored());
  store.voice.recover('VOICE_RESTORED');
}
