import {existsSync,mkdirSync,readFileSync,writeFileSync,readdirSync,lstatSync,copyFileSync,constants,unlinkSync,openSync,closeSync} from 'node:fs';import {join,resolve,relative,isAbsolute,sep} from 'node:path';import {randomUUID} from 'node:crypto';import {DatabaseSync} from 'node:sqlite';
import {Store} from '../foundation/store.mjs';import {Attachments} from '../foundation/attachments.mjs';import {backupBundle,restoreBundle} from '../foundation/bundle.mjs';import {Gateway,bindingHash} from '../channels/qq/gateway.mjs';import {safePath,sha,json,lock,readConfig} from './common.mjs';
function files(root,prefix=''){const list=[];for(const entry of readdirSync(prefix?safePath(root,prefix):root,{withFileTypes:true})){const name=prefix?prefix+'/'+entry.name:entry.name,p=safePath(root,name),stat=lstatSync(p);if(stat.isSymbolicLink())throw Error('SYMLINK_REJECTED');if(stat.isDirectory())list.push(...files(root,name));else if(stat.isFile())list.push(name);else throw Error('SPECIAL_FILE_REJECTED');}return list;}
function copy(srcRoot,dstRoot,name){const target=safePath(dstRoot,name);mkdirSync(resolve(target,'..'),{recursive:true});copyFileSync(safePath(srcRoot,name),target,constants.COPYFILE_EXCL);}
function verifyQQ(root,epoch){
 const dbPath=safePath(root,'qq/gateway.sqlite');if(!existsSync(dbPath))return;
 const q=JSON.parse(readFileSync(safePath(root,'qq/qq.credentials.local.json'),'utf8'));
 if(q.epoch!==epoch)throw Error('QQ_SNAPSHOT_EPOCH_MISMATCH');
 const db=new DatabaseSync(dbPath,{readOnly:true});try{const row=db.prepare("SELECT json FROM objects WHERE kind='meta' AND id='binding'").get();if(!row||JSON.parse(row.json).hash!==bindingHash(q))throw Error('QQ_SNAPSHOT_BINDING_MISMATCH');}finally{db.close();}
}
function checkDependencies(root){
 const references=[];
 for(const name of ['foundation/providers.local.json','foundation/voice-providers.local.json'])if(existsSync(safePath(root,name))){
   const config=JSON.parse(readFileSync(safePath(root,name),'utf8'));
   for(const [index,p]of (config.providers??[]).entries()){if(p.api_key_env)throw Error('EXTERNAL_ENV_SECRET_NOT_IN_BACKUP');for(const k of ['api_key_file','home'])if(p[k]){const absolute=resolve(p[k]),rel=relative(resolve(root),absolute).replaceAll('\\','/');if(!rel.startsWith('secrets/')||!existsSync(safePath(root,rel)))throw Error('EXTERNAL_SECRET_DEPENDENCY');references.push({config:name,index,key:k,relative:rel});}}
 }return references;
}
export function snapshot(root,destination){
 const nested=relative(resolve(root),resolve(destination));if(!nested||(!isAbsolute(nested)&&nested!=='..'&&!nested.startsWith('..'+sep)))throw Error('BACKUP_MUST_BE_OUTSIDE_RUNTIME');
 const release=lock(root);let store,qqFd;
 try{
  const config=readConfig(root),references=checkDependencies(root);for(const k of ['certificate','privateKey'])if(!lstatSync(safePath(root,config[k])).isFile())throw Error('TLS_FILE_MISSING');if(existsSync(destination))throw Error('DESTINATION_EXISTS');
  if(existsSync(safePath(root,'qq'))){qqFd=openSync(safePath(root,'qq/gateway.lock'),'wx',0o600);writeFileSync(qqFd,String(process.pid));}
  mkdirSync(destination,{recursive:true});writeFileSync(join(destination,'.backup-incomplete'),'incomplete',{flag:'wx'});
  store=new Store(safePath(root,'foundation/jingjing.sqlite'));const device=store.issueDevice('offline unified snapshot');
  try{backupBundle(store,store.authenticate(device.token),new Attachments(store,{directory:safePath(root,'foundation/attachments')}),join(destination,'foundation'));}finally{store.db.prepare('DELETE FROM devices WHERE id=?').run(device.id);}
  copy(root,destination,'server.config.json');
  for(const prefix of ['secrets'])if(existsSync(safePath(root,prefix)))for(const name of files(root,prefix))copy(root,destination,name);
  for(const name of ['foundation/providers.local.json','foundation/voice-providers.local.json','qq/qq.credentials.local.json'])if(existsSync(safePath(root,name)))copy(root,destination,name);
  if(existsSync(safePath(root,'qq/gateway.sqlite'))){mkdirSync(join(destination,'qq'),{recursive:true});const db=new DatabaseSync(safePath(root,'qq/gateway.sqlite'));try{db.prepare('VACUUM INTO ?').run(join(destination,'qq/gateway.sqlite'));}finally{db.close();}}
  verifyQQ(destination,store.epoch);
  const entries=files(destination).filter(n=>n!=='.backup-incomplete').map(name=>({name,size:lstatSync(safePath(destination,name)).size,sha256:sha(readFileSync(safePath(destination,name)))}));
  json(join(destination,'snapshot.json'),{version:1,kind:'jingjing-unified',source_epoch:store.epoch,created_at:new Date().toISOString(),contains_secrets:true,secret_references:references,entries});unlinkSync(join(destination,'.backup-incomplete'));return {files:entries.length,contains_secrets:true};
 }finally{store?.close();if(qqFd!==undefined){closeSync(qqFd);unlinkSync(safePath(root,'qq/gateway.lock'));}release();}
}
export function restoreSnapshot(source,destination){
 if(existsSync(destination))throw Error('DESTINATION_EXISTS');if(existsSync(join(source,'.backup-incomplete')))throw Error('BACKUP_INCOMPLETE');
 const manifest=JSON.parse(readFileSync(safePath(source,'snapshot.json'),'utf8'));if(manifest.version!==1||manifest.kind!=='jingjing-unified'||!Array.isArray(manifest.entries)||manifest.entries.length>100000)throw Error('INVALID_SNAPSHOT');
 const seen=new Set();for(const e of manifest.entries){const p=safePath(source,e.name);if(seen.has(e.name)||!lstatSync(p).isFile()||lstatSync(p).size!==e.size||sha(readFileSync(p))!==e.sha256)throw Error('BACKUP_CHECKSUM_MISMATCH');seen.add(e.name);}
 for(const required of ['server.config.json','foundation/manifest.json','foundation/database.sqlite'])if(!seen.has(required))throw Error('SNAPSHOT_INCOMPLETE');
 if(files(source).some(n=>n!=='snapshot.json'&&!seen.has(n)))throw Error('UNLISTED_BACKUP_FILE');
 verifyQQ(source,manifest.source_epoch);
 mkdirSync(destination,{recursive:true});writeFileSync(join(destination,'.restore-incomplete'),'incomplete',{flag:'wx'});
 const result=restoreBundle(join(source,'foundation'),join(destination,'foundation'));
 for(const e of manifest.entries)if(!e.name.startsWith('foundation/')||['foundation/providers.local.json','foundation/voice-providers.local.json'].includes(e.name))copy(source,destination,e.name);
 const config=readConfig(destination);config.qqEnabled=false;config.bind='127.0.0.1';writeFileSync(join(destination,'server.config.json'),JSON.stringify(config,null,2));
 // Rewrite only known secret references inside the old root to their relocated equivalents.
 for(const ref of manifest.secret_references??[]){if(!['foundation/providers.local.json','foundation/voice-providers.local.json'].includes(ref.config)||!['api_key_file','home'].includes(ref.key)||!Number.isSafeInteger(ref.index)||ref.index<0||!ref.relative.startsWith('secrets/'))throw Error('INVALID_SECRET_REFERENCE');const path=safePath(destination,ref.config),c=JSON.parse(readFileSync(path,'utf8'));if(!c.providers?.[ref.index]?.[ref.key])throw Error('INVALID_SECRET_REFERENCE');c.providers[ref.index][ref.key]=safePath(destination,ref.relative);writeFileSync(path,JSON.stringify(c,null,2));}
 const store=new Store(join(destination,'foundation/jingjing.sqlite'));
 try{
  if(existsSync(safePath(destination,'qq/qq.credentials.local.json'))){
   const path=safePath(destination,'qq/qq.credentials.local.json'),q=JSON.parse(readFileSync(path,'utf8')),device=store.issueDevice('QQ restored dedicated owner');q.epoch=store.epoch;q.backendToken=device.token;q.backendUrl=`http://127.0.0.1:${config.backendPort}`;writeFileSync(path,JSON.stringify(q,null,2),{mode:0o600});
   if(existsSync(safePath(destination,'qq/gateway.sqlite'))){const db=new DatabaseSync(safePath(destination,'qq/gateway.sqlite'));try{db.prepare("UPDATE objects SET json=? WHERE kind='meta' AND id='binding'").run(JSON.stringify({hash:bindingHash(q)}));db.prepare("DELETE FROM objects WHERE kind='meta' AND id='actor'").run();}finally{db.close();}}
   const g=new Gateway(safePath(destination,'qq/gateway.sqlite'),q);try{g.tx(()=>{for(const r of g.all('event'))if(!['done','failed'].includes(r.status)){r.status='failed';r.error='RESTORED_NEW_EPOCH';g.put('event',r.id,r);}for(const r of g.all('review')){r.used=true;g.put('review',r.id,r);}for(const r of g.all('outbox'))if(['pending','sending'].includes(r.state)){r.state='uncertain';r.error='RESTORED_NEW_EPOCH';g.put('outbox',r.id,r);}g.put('meta','rules',{event:{enabled:false,since:Date.now()},checkpoint:{enabled:false,since:Date.now()}});g.put('meta','conversation',{id:'qq-restored-'+randomUUID()});g.put('meta','actor',{id:device.id});});}finally{g.close();}
  }
 }finally{store.close();}
 json(join(destination,'recovery-review.required'),{source_epoch:manifest.source_epoch,new_epoch:result.epoch,qq_disabled:true,requires:'Review certificates, model paths, QQ identity and uncertain sends; pair clients anew.'});unlinkSync(join(destination,'.restore-incomplete'));return {epoch:result.epoch,qq_enabled:false,review_required:true};
}
