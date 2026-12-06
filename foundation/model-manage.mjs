import {writeFileSync,existsSync,mkdirSync,readFileSync} from 'node:fs';
import {resolve,dirname} from 'node:path';
import {fileURLToPath} from 'node:url';
import {spawn} from 'node:child_process';
import {createProviderRegistry,validateProviderConfig} from './providers/index.mjs';
import {initializeCodexHome,codexEnvironment,checkCodexHome} from './providers/codex.mjs';

/** Local server-admin utility. No secret values in argv, stdout or remote APIs. */
const [action,arg1,arg2]=process.argv.slice(2),defaultFile=fileURLToPath(new URL('./data/providers.local.json',import.meta.url));
try{
  if(action==='init'){
    const path=resolve(arg1??defaultFile);if(existsSync(path))throw Error('文件已存在，未覆盖。');mkdirSync(dirname(path),{recursive:true,mode:0o700});writeFileSync(path,JSON.stringify({version:1,providers:[]},null,2)+'\n',{flag:'wx',mode:0o600});console.log('已创建空的服务器模型配置：'+path);
  }else if(action==='init-codex-home'){
    if(!arg1)throw Error('需要一个全新专用目录；不要指定个人Codex目录。');console.log(JSON.stringify(initializeCodexHome(resolve(arg1))));
  }else if(['validate','probe','login'].includes(action)){
    const file=resolve((action==='validate'?arg1:arg2)??process.env.JINGJING_PROVIDERS_FILE??defaultFile),registry=createProviderRegistry({configPath:file});
    if(action==='validate')console.log(JSON.stringify({ok:true,providers:registry.catalog()}));
    if(action==='probe'){if(!arg1)throw Error('需要提供方ID。');console.log(JSON.stringify(await registry.probe(arg1)));}
    if(action==='login'){
      const c=validateProviderConfig(JSON.parse(readFileSync(file,'utf8'))).find(c=>c.id===arg1&&c.kind==='codex_app_server');if(!c)throw Error('未找到Codex提供方。');checkCodexHome(c.home);
      // The administrator runs this in an interactive server terminal. The app
      // does not receive the login code, browser cookies or credential file.
      const child=spawn(c.executable,['login','--device-auth'],{cwd:c.home,env:codexEnvironment(c.home),shell:false,stdio:'inherit'});child.on('error',()=>{console.error('无法启动服务器Codex登录。');process.exitCode=1;});child.on('exit',code=>{process.exitCode=code??1;});
    }
  }else throw Error('用法：node model-manage.mjs init [配置文件] | init-codex-home <新目录> | validate [配置文件] | probe <ID> [配置文件] | login <ID> [配置文件]');
}catch(error){console.error(error?.code?.startsWith('PROVIDER_')?error.code:error.message?.startsWith('用法：')||['文件已存在，未覆盖。','需要一个全新专用目录；不要指定个人Codex目录。','需要提供方ID。','未找到Codex提供方。'].includes(error.message)?error.message:'模型配置操作失败，请检查本机路径、配置格式与权限。');process.exitCode=1;}
