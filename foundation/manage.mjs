import {writeFileSync,mkdirSync,existsSync} from 'node:fs';
import {resolve,dirname} from 'node:path';
import {fileURLToPath} from 'node:url';
import {Store} from './store.mjs';
import {backup,restore} from './backup.mjs';
import {Attachments} from './attachments.mjs';
import {backupBundle,restoreBundle} from './bundle.mjs';
const root=dirname(fileURLToPath(import.meta.url));
const [operation,arg1,arg2,arg3]=process.argv.slice(2);
const dbPath=process.env.JINGJING_DB??resolve(root,'data/jingjing.sqlite');

// Local administrator utility only; no unauthenticated device registration endpoint.
try{
  if(operation==='restore-bundle'){
    if(!arg1||!arg2)throw new Error('用法：node manage.mjs restore-bundle <备份目录> <全新数据目录>');
    console.log(JSON.stringify(restoreBundle(arg1,arg2)));
  }else if(operation==='restore'){
    if(!arg1||!arg2)throw new Error('用法：node manage.mjs restore <备份路径> <全新数据库路径>');
    console.log(JSON.stringify(restore(arg1,arg2)));
  }else{
    const store=new Store(dbPath);
    try{
      if(operation==='device'){
        const name=arg1??'本机开发',role=arg2??'owner',label=arg3??role;
        if(!/^[a-zA-Z0-9_-]{1,64}$/.test(label))throw new Error('凭据文件别名只能包含字母、数字、下划线与短横线');
        const file=resolve(root,`data/${label}.credentials.local.json`);
        if(existsSync(file))throw new Error('凭据文件已存在；使用不同受控路径配置或先人工处理旧凭据，未覆盖。');
        const device=store.issueDevice(name,role);
        mkdirSync(dirname(file),{recursive:true});writeFileSync(file,JSON.stringify(device,null,2),{flag:'wx',mode:0o600});
        console.log(`设备已创建。凭据只保存在 ${file}，未打印令牌。`);
      }else if(operation==='backup'||operation==='backup-bundle'){
        if(!arg1)throw new Error('用法：node manage.mjs backup <全新备份路径>');
        // The OS account operating this CLI already controls the local database.
        const temporary=store.issueDevice('本机备份任务'),actor=store.authenticate(temporary.token);
        try{if(operation==='backup-bundle')backupBundle(store,actor,new Attachments(store,{directory:resolve(dirname(dbPath),'attachments')}),arg1);else backup(store,actor,arg1);}
        finally{store.db.prepare('DELETE FROM devices WHERE id=?').run(temporary.id);}
        console.log(operation==='backup-bundle'?'已生成数据库与附件备份包及 SHA-256 清单。':'已生成仅数据库备份与 SHA-256 清单。');
      }else throw new Error('用法：node manage.mjs device [名称] [owner|agent] [文件别名] | backup-bundle <新目录> | restore-bundle <备份目录> <新数据目录> | backup <新文件> | restore <备份> <新库>');
    }finally{store.close();}
  }
}catch(e){console.error(e.code??e.message);process.exitCode=1;}
