import {existsSync,mkdirSync,readFileSync,writeFileSync,unlinkSync} from 'node:fs';import {resolve,join} from 'node:path';import {randomBytes,randomUUID} from 'node:crypto';import https from 'node:https';
import {Store} from '../foundation/store.mjs';import {Lifecycle} from './lifecycle.mjs';import {json,readConfig,lock,recoverLocks} from './common.mjs';import {start} from './runtime.mjs';import {snapshot,restoreSnapshot} from './snapshot.mjs';
import {doctor} from './doctor.mjs';
const [action='help',...args]=process.argv.slice(2),root=resolve(process.env.JINGJING_SERVER_DATA??'server-data');
function request(origin,path,token,value){return new Promise((ok,bad)=>{const u=new URL(path,origin);if(u.protocol!=='https:')throw Error('HTTPS_REQUIRED');const req=https.request(u,{method:value?'POST':'GET',ca:process.env.JINGJING_TLS_CA?readFileSync(process.env.JINGJING_TLS_CA):undefined,headers:{'Content-Type':'application/json','X-Jingjing-Protocol':'4',...(token?{Authorization:'Bearer '+token}:{})},timeout:15000},res=>{const chunks=[];let size=0;res.on('data',c=>{size+=c.length;if(size>1024*1024)req.destroy(Error('RESPONSE_TOO_LARGE'));else chunks.push(c);});res.on('end',()=>{try{const x=JSON.parse(Buffer.concat(chunks).toString('utf8'));if(res.statusCode!==200)throw Error(x.error??'HTTP_ERROR');ok(x);}catch(e){bad(e);}});});req.on('error',bad);req.on('timeout',()=>req.destroy(Error('TIMEOUT')));req.end(value?JSON.stringify(value):undefined);});}
try{
 if(action==='init'){
   if(existsSync(root))throw Error('DESTINATION_EXISTS');for(const name of ['foundation/attachments','secrets/tls','qq','logs'])mkdirSync(join(root,name),{recursive:true});
   json(join(root,'server.config.json'),{version:1,bind:'127.0.0.1',port:8443,backendPort:4180,publicOrigin:'https://localhost:8443',certificate:'secrets/tls/server.crt',privateKey:'secrets/tls/server.key',qqEnabled:false});
   json(join(root,'foundation/providers.local.json'),{version:1,providers:[]});json(join(root,'foundation/voice-providers.local.json'),{providers:[]});const s=new Store(join(root,'foundation/jingjing.sqlite'));s.close();console.log('独立服务器目录已创建；请安装可信TLS证书并配置服务器模型。');
 }else if(action==='serve'){
   const runtime=await start(root);console.log('JINGJING_SERVER_READY');const stop=async()=>{await runtime.stop();process.exit(0);};process.once('SIGINT',()=>void stop());process.once('SIGTERM',()=>void stop());
 }else if(action==='invite'){
   if(!args[0]||!args[1]||existsSync(resolve(args[1])))throw Error('NAME_AND_NEW_INVITE_FILE_REQUIRED');const s=new Store(join(root,'foundation/jingjing.sqlite'));try{const invitation=new Lifecycle(s).invite(args[0]);json(resolve(args[1]),{...invitation,origin:readConfig(root).publicOrigin});console.log('10分钟单次配对邀请已保存到指定本机文件；未打印口令。');}finally{s.close();}
 }else if(action==='pair-client'){
   if(!args[0]||!args[1])throw Error('INVITE_AND_DEVICE_FILE_REQUIRED');const invitation=JSON.parse(readFileSync(resolve(args[0]),'utf8')),path=resolve(args[1]);let device;
   if(existsSync(path)){device=JSON.parse(readFileSync(path,'utf8'));if(device.origin!==invitation.origin||device.epoch!==invitation.epoch)throw Error('DEVICE_FILE_BINDING_MISMATCH');}
   else{device={origin:invitation.origin,epoch:invitation.epoch,request_id:randomUUID(),token:randomBytes(32).toString('base64url'),status:'pending'};json(path,device);}
   const result=await request(device.origin,'/ops/v1/pair',null,{code:invitation.code,request_id:device.request_id,token:device.token});writeFileSync(path,JSON.stringify({...device,...result,status:'paired'},null,2),{mode:0o600});console.log('配对完成；令牌只写入指定设备文件，可在现有客户端设置中导入/填写。');
 }else if(action==='renew'){
   if(!args[0])throw Error('DEVICE_FILE_REQUIRED');const path=resolve(args[0]),d=JSON.parse(readFileSync(path,'utf8'));const state=await request(d.origin,'/ops/v1/device',d.token);if(state.epoch!==d.epoch||state.device.id!==d.device.id)throw Error('DEVICE_BINDING_CHANGED');
   const result=await request(d.origin,'/ops/v1/device/renew',d.token,{epoch:d.epoch,request_id:'renew-'+d.device.expires_at});writeFileSync(path,JSON.stringify({...d,device:result.device},null,2),{mode:0o600});console.log('同设备续期完成；身份与令牌不变。');
 }else if(action==='revoke'){
   if(!/^[A-Za-z0-9_-]{1,100}$/.test(args[0]??''))throw Error('DEVICE_ID_REQUIRED');const s=new Store(join(root,'foundation/jingjing.sqlite'));try{const result=s.db.prepare('UPDATE devices SET revoked=1 WHERE id=?').run(args[0]);if(!result.changes)throw Error('DEVICE_NOT_FOUND');console.log('设备已撤销。');}finally{s.close();}
 }else if(action==='doctor'){console.log(JSON.stringify(doctor(root)));
 }else if(action==='status'){
   const state=JSON.parse(readFileSync(join(root,'health.json'),'utf8'));console.log(JSON.stringify({...state,snapshot_age_ms:Date.now()-state.at,live_probe:false}));
 }else if(action==='backup'){if(!args[0])throw Error('DESTINATION_REQUIRED');console.log(JSON.stringify(snapshot(root,resolve(args[0]))));
 }else if(action==='restore'){if(!args[0])throw Error('SOURCE_REQUIRED');console.log(JSON.stringify(restoreSnapshot(resolve(args[0]),root)));
 }else if(action==='activate-restored'){
   if(args[0]!=='REVIEWED_NEW_EPOCH')throw Error('REVIEW_ACK_REQUIRED');const release=lock(root);try{if(existsSync(join(root,'.restore-incomplete')))throw Error('RESTORE_INCOMPLETE');readConfig(root);unlinkSync(join(root,'recovery-review.required'));console.log('恢复检查已确认；QQ仍关闭，客户端需重新配对。');}finally{release();}
 }else if(action==='recover-dead-locks'){recoverLocks(root);console.log('仅已退出进程的锁已清理；存活或未知PID不会删除。');
 }else console.log('设置 JINGJING_SERVER_DATA 后使用：init | serve | invite <设备名> <新邀请文件> | pair-client <邀请文件> <设备文件> | renew <设备文件> | revoke <设备ID> | status | backup <新备份目录> | restore <备份目录> | activate-restored REVIEWED_NEW_EPOCH | recover-dead-locks');
}catch(error){const code=error.code??error.message;console.error(/^[A-Z0-9_]{1,100}$/.test(code??'')?code:'SERVER_OPERATION_FAILED');process.exitCode=1;}
