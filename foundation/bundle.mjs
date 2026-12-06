import {createHash} from 'node:crypto';
import {copyFileSync,constants,mkdirSync,readFileSync,writeFileSync,existsSync,lstatSync,unlinkSync,realpathSync} from 'node:fs';
import {dirname,resolve,join} from 'node:path';
import {Store,Fault} from './store.mjs';
import {Attachments} from './attachments.mjs';
import {prepareRestoredDatabase} from './backup.mjs';
const sha=path=>createHash('sha256').update(readFileSync(path)).digest('hex');
function freshDirectory(path){if(existsSync(path))throw new Fault('DESTINATION_EXISTS');mkdirSync(dirname(path),{recursive:true});mkdirSync(path);}
function regular(path){const info=lstatSync(path);if(!info.isFile()||info.isSymbolicLink())throw new Fault('UNSAFE_BACKUP_PATH');return info;}
function directory(path){const info=lstatSync(path);if(!info.isDirectory()||info.isSymbolicLink())throw new Fault('UNSAFE_BACKUP_PATH');}

/** Snapshot database first; only copy immutable objects referenced by that snapshot. */
export function backupBundle(store,actor,attachments,destination){
  store.owner(actor);const target=resolve(destination);freshDirectory(target);
  const marker=join(target,'.backup-incomplete');writeFileSync(marker,'incomplete',{flag:'wx'});
  const db=join(target,'database.sqlite');store.backup(actor,db);
  const snapshot=new Store(db,{clock:store.clock});let manifest;
  try{
    const source=new Attachments(snapshot,{directory:attachments.directory});
    manifest=source.manifest(actor);mkdirSync(join(target,'attachments','objects'),{recursive:true});
    for(const file of manifest.files){const found=source.get(actor,file.id);copyFileSync(found.path,join(target,'attachments','objects',file.id),constants.COPYFILE_EXCL);}
    new Attachments(snapshot,{directory:join(target,'attachments')}).verifyManifest(actor,manifest);
  }finally{snapshot.close();}
  const receipt={schema:1,kind:'jingjing-bundle',created_at:new Date().toISOString(),source_epoch:store.epoch,database:{file:'database.sqlite',sha256:sha(db)},attachments:manifest};
  writeFileSync(join(target,'manifest.json'),JSON.stringify(receipt,null,2),{flag:'wx',mode:0o600});unlinkSync(marker);return receipt;
}

/** Returns a new isolated data directory; caller chooses if/when to deploy it. */
export function restoreBundle(source,destination){
  const src=realpathSync(resolve(source)),target=resolve(destination);
  if(existsSync(join(src,'.backup-incomplete')))throw new Fault('BACKUP_INCOMPLETE');
  directory(src);regular(join(src,'manifest.json'));directory(join(src,'attachments'));directory(join(src,'attachments','objects'));
  const manifest=JSON.parse(readFileSync(join(src,'manifest.json'),'utf8'));
  if(manifest.schema!==1||manifest.kind!=='jingjing-bundle'||manifest.database?.file!=='database.sqlite'||!Array.isArray(manifest.attachments?.files))throw new Fault('INVALID_BUNDLE');
  regular(join(src,'database.sqlite'));
  if(sha(join(src,'database.sqlite'))!==manifest.database.sha256)throw new Fault('BACKUP_CHECKSUM_MISMATCH');
  // Validate names, sizes and hashes before creating the restoration directory.
  for(const file of manifest.attachments.files){
    if(!file||!/^[a-f0-9]{64}$/.test(file.id)||file.sha256!==file.id||file.relative_path!==`objects/${file.id}`)throw new Fault('INVALID_BUNDLE');
    const path=join(src,'attachments','objects',file.id),info=regular(path);
    if(info.size!==file.size||sha(path)!==file.id)throw new Fault('ATTACHMENT_INTEGRITY_FAILED');
  }
  freshDirectory(target);const marker=join(target,'.restore-incomplete');writeFileSync(marker,'incomplete',{flag:'wx'});
  const db=join(target,'jingjing.sqlite');copyFileSync(join(src,'database.sqlite'),db,constants.COPYFILE_EXCL);
  mkdirSync(join(target,'attachments','objects'),{recursive:true});
  for(const file of manifest.attachments.files)copyFileSync(join(src,'attachments','objects',file.id),join(target,'attachments','objects',file.id),constants.COPYFILE_EXCL);
  const restored=new Store(db);let epoch;
  try{
    if(restored.db.prepare('PRAGMA integrity_check').get().integrity_check!=='ok')throw new Fault('INTEGRITY_CHECK_FAILED');
    // Inspection identity is local to the new isolated database and immediately removed.
    const device=restored.issueDevice('restore-validation');
    try{new Attachments(restored,{directory:join(target,'attachments')}).verifyManifest(restored.authenticate(device.token),manifest.attachments);}
    finally{restored.db.prepare('DELETE FROM devices WHERE id=?').run(device.id);}
    prepareRestoredDatabase(restored);epoch=restored.epoch;
  }finally{restored.close();}
  unlinkSync(marker);return {status:'restored',path:target,database:db,epoch,attachments:manifest.attachments.files.length,sessions:'revoked'};
}
