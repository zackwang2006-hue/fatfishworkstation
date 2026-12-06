import {existsSync,lstatSync,realpathSync,mkdirSync,openSync,writeFileSync,closeSync,unlinkSync,readFileSync,renameSync,statSync} from 'node:fs';
import {resolve,relative,sep,dirname,join,isAbsolute} from 'node:path';
import {createHash} from 'node:crypto';
export const sha=bytes=>createHash('sha256').update(bytes).digest('hex');
export function safePath(root,name){
 if(typeof name!=='string'||!name||isAbsolute(name)||name.includes('\\')||name.split('/').some(x=>!x||x==='.'||x==='..')||/[\x00-\x1f:]/.test(name))throw Error('UNSAFE_PATH');
 const target=resolve(root,...name.split('/')),base=resolve(root);if(!target.startsWith(base+sep))throw Error('UNSAFE_PATH');
 let current=base;if(existsSync(current)&&lstatSync(current).isSymbolicLink())throw Error('SYMLINK_REJECTED');
 for(const part of name.split('/')){current=join(current,part);if(existsSync(current)&&lstatSync(current).isSymbolicLink())throw Error('SYMLINK_REJECTED');}return target;
}
export function lock(root){mkdirSync(root,{recursive:true});if(existsSync(join(root,'.lock-recovery')))throw Error('LOCK_RECOVERY_RUNNING');const path=join(root,'runtime.lock'),fd=openSync(path,'wx',0o600);writeFileSync(fd,String(process.pid));let released=false;return ()=>{if(released)return;released=true;closeSync(fd);unlinkSync(path);};}
export function recoverLocks(root){
 const guard=join(root,'.lock-recovery'),fd=openSync(guard,'wx',0o600);
 try{for(const name of ['runtime.lock','qq/gateway.lock']){const path=safePath(root,name);if(!existsSync(path))continue;const content=readFileSync(path,'utf8');if(!/^[1-9]\d{0,9}$/.test(content))throw Error('INVALID_LOCK');const pid=Number(content);try{process.kill(pid,0);throw Error('LOCK_OWNER_STILL_ALIVE');}catch(error){if(error.code!=='ESRCH')throw error;}unlinkSync(path);}}finally{closeSync(fd);unlinkSync(guard);}
}
export function json(path,value){mkdirSync(dirname(path),{recursive:true});writeFileSync(path,JSON.stringify(value,null,2)+'\n',{flag:'wx',mode:0o600});}
export function readConfig(root){
 const c=JSON.parse(readFileSync(safePath(root,'server.config.json'),'utf8'));
 if(c.version!==1||!['127.0.0.1','0.0.0.0'].includes(c.bind)||!Number.isInteger(c.port)||c.port<1024||c.port>65535||!Number.isInteger(c.backendPort)||c.backendPort<1024||c.backendPort>65535||c.port===c.backendPort||typeof c.qqEnabled!=='boolean')throw Error('INVALID_SERVER_CONFIG');
 const u=new URL(c.publicOrigin);if(u.protocol!=='https:'||u.username||u.password||u.pathname!=='/'||u.search||u.hash||u.port!==String(c.port))throw Error('INVALID_PUBLIC_ORIGIN');
 for(const k of ['certificate','privateKey']){if(!c[k]?.startsWith('secrets/'))throw Error('TLS_PATH_REQUIRED');safePath(root,c[k]);}
 return c;
}
export class RotatingLog {
 constructor(root,{maxBytes=1024*1024,generations=5}={}){this.path=join(root,'logs/server.jsonl');mkdirSync(dirname(this.path),{recursive:true});this.maxBytes=maxBytes;this.generations=generations;}
 write(entry){
   // Strict allowlist: never raw URL, headers, exception strings, account name or body.
   const row={at:new Date().toISOString()};for(const k of ['event','route','status','duration_ms','request_id','code'])if(['string','number'].includes(typeof entry[k]))row[k]=entry[k];
   const data=JSON.stringify(row)+'\n';if(existsSync(this.path)&&statSync(this.path).size+Buffer.byteLength(data)>this.maxBytes){
     const last=this.path+'.'+this.generations;if(existsSync(last))unlinkSync(last);
     for(let n=this.generations-1;n>=1;n--)if(existsSync(this.path+'.'+n))renameSync(this.path+'.'+n,this.path+'.'+(n+1));renameSync(this.path,this.path+'.1');
   }
   writeFileSync(this.path,data,{flag:'a',mode:0o600});
 }
}
