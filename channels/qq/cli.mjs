import {readFileSync,mkdirSync,openSync,closeSync,unlinkSync,writeFileSync,existsSync,copyFileSync,constants} from 'node:fs';
import {resolve,join} from 'node:path';
import {randomBytes} from 'node:crypto';
import {Gateway,hash,bindingHash} from './gateway.mjs';
import {webhook,Backend} from './http.mjs';

const [action='help',...args]=process.argv.slice(2),directory=resolve(process.env.JINGJING_QQ_DATA??'data'),configPath=join(directory,'qq.credentials.local.json');
mkdirSync(directory,{recursive:true});
if(action==='init'){
  if(existsSync(configPath))throw Error('CONFIG_EXISTS');
  const secret=()=>randomBytes(32).toString('base64url');
  writeFileSync(configPath,JSON.stringify({selfQQ:'填写小号QQ',ownerQQ:'填写本人QQ',backendUrl:'http://127.0.0.1:4180',backendToken:'填写专用owner设备令牌',epoch:'填写服务器epoch',providerId:'填写已有模型配置ID',onebotUrl:'http://127.0.0.1:3000',onebotToken:secret(),webhookSecret:secret()},null,2),{mode:0o600,flag:'wx'});
  console.log('已建立配置模板；请在本机编辑配置，不要把密钥发进聊天。');
}else if(['start','status','backup','restore','reconcile','rotate'].includes(action)){
  // One process owns the gateway directory. A stale lock is removed only after checking its PID.
  const lockPath=join(directory,'gateway.lock');let lock;
  try{lock=openSync(lockPath,'wx',0o600);writeFileSync(lock,String(process.pid));}catch{throw Error('GATEWAY_LOCKED_STOP_PROCESS_FIRST');}
  let gateway;
  const release=()=>{gateway?.close();gateway=null;closeSync(lock);unlinkSync(lockPath);};
  try{
    const config=JSON.parse(readFileSync(configPath,'utf8'));
    if(action==='restore'){
      if(!args[0]||existsSync(join(directory,'gateway.sqlite')))throw Error('RESTORE_REQUIRES_BACKUP_AND_EMPTY_DIRECTORY');
      const source=resolve(args[0]),manifest=JSON.parse(readFileSync(source+'.manifest.json','utf8'));if(manifest.sha256!==hash(readFileSync(source)))throw Error('BACKUP_HASH_MISMATCH');
      copyFileSync(source,join(directory,'gateway.sqlite'),constants.COPYFILE_EXCL);
    }
    gateway=new Gateway(join(directory,'gateway.sqlite'),config);
    if(action==='restore'){
      gateway.tx(()=>{
        for(const row of gateway.all('event'))if(!['done','failed'].includes(row.status)){row.status='failed';row.error='RESTORE_REQUIRES_MANUAL_REVIEW';gateway.put('event',row.id,row);}
        for(const row of gateway.all('outbox'))if(['pending','sending'].includes(row.state)){row.state='uncertain';row.error='RESTORED_HISTORY_MAY_BE_OLD';gateway.put('outbox',row.id,row);}
        for(const row of gateway.all('review')){row.used=true;gateway.put('review',row.id,row);}
        gateway.put('meta','rules',{event:{enabled:false,since:Date.now()},checkpoint:{enabled:false,since:Date.now()}});
      });console.log('网关恢复完成；旧任务暂停、待发结果未决、核对编号失效、提醒关闭。先核查后台与QQ历史。');
    }
    if(action==='status')console.log(JSON.stringify({health:gateway.get('meta','health'),rules:gateway.get('meta','rules'),events:gateway.all('event').map(x=>({id:x.id,status:x.status,error:x.error})),outbox:gateway.all('outbox').map(x=>({id:x.id,state:x.state,message_id:x.message_id,error:x.error}))},null,2));
    if(action==='backup'){
      if(!args[0])throw Error('BACKUP_DESTINATION_REQUIRED');const target=resolve(args[0]);if(existsSync(target))throw Error('BACKUP_DESTINATION_EXISTS');
      gateway.db.prepare('VACUUM INTO ?').run(target);
      writeFileSync(target+'.manifest.json',JSON.stringify({version:'0.7.0-alpha.1',sha256:hash(readFileSync(target)),created_at:new Date().toISOString(),note:'Gateway only; back up foundation and protected config separately. Restoring old state may replay previously accepted messages; reconcile before starting.'},null,2));console.log('网关一致性备份完成；配置与主后台需要分别备份。');
    }
    if(action==='reconcile'){
      const [key,mode,value]=args;
      if(mode==='accepted'&&/^-?\d+$/.test(value??''))gateway.reconcile(key,{messageId:Number(value)});
      else if(mode==='retry'&&value==='I_ACCEPT_DUPLICATE_RISK')gateway.reconcile(key,{retry:true});
      else throw Error('USE_accepted_MESSAGE_ID_OR_retry_I_ACCEPT_DUPLICATE_RISK');
      console.log('已记录人工核对结果。');
    }
    if(action==='rotate'){
      if(!args[0])throw Error('NEW_CONFIG_PATH_REQUIRED');const next=JSON.parse(readFileSync(resolve(args[0]),'utf8'));
      for(const key of ['selfQQ','ownerQQ','backendUrl','epoch','providerId','onebotUrl'])if(next[key]!==config[key])throw Error('ROTATION_CANNOT_CHANGE_IDENTITY');
      const {validateConfig}=await import('./gateway.mjs');validateConfig(next);
      if(next.backendToken!==config.backendToken){const actor=await new Backend(next).verify();if(actor!==gateway.get('meta','actor')?.id)throw Error('BACKEND_ACTOR_CHANGED');}
      // Quiesced rotation retains all replay/outbox history. Copy new config after DB update;
      // interruption fails closed until operator installs exactly the same new config.
      gateway.tx(()=>{for(const review of gateway.all('review')){review.used=true;gateway.put('review',review.id,review);}gateway.put('meta','binding',{hash:bindingHash(next)});});
      writeFileSync(configPath,JSON.stringify(next,null,2),{mode:0o600});console.log('凭据轮换完成；未决请求和去重历史保留，旧核对编号已失效。');
    }
    if(action==='start'){
      await gateway.verify();const server=webhook(gateway);await new Promise((ok,bad)=>{server.once('error',bad);server.listen(4192,'127.0.0.1',ok);});
      const timer=setInterval(()=>{void gateway.tick();},1000);void gateway.tick();console.log('QQ 网关监听 127.0.0.1:4192，仅本人私聊；提醒默认关闭。');
      let stopping=false;const stop=async()=>{if(stopping)return;stopping=true;clearInterval(timer);server.closeAllConnections();await new Promise(r=>server.close(r));while(gateway.busy)await new Promise(r=>setTimeout(r,50));release();};
      process.once('SIGINT',()=>void stop());process.once('SIGTERM',()=>void stop());
    }else release();
  }catch(error){release();console.error(error.code??'GATEWAY_COMMAND_FAILED');process.exitCode=1;}
}else console.log('node cli.mjs init|start|status|backup <新路径>|restore <备份路径>|reconcile <发件ID> accepted <message_id>|reconcile <发件ID> retry I_ACCEPT_DUPLICATE_RISK|rotate <新配置路径>\n使用 JINGJING_QQ_DATA 指定独立运行目录。');
