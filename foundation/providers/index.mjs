import {readFileSync,existsSync,lstatSync} from 'node:fs';
import {resolve,isAbsolute} from 'node:path';
import {fileURLToPath} from 'node:url';
import {OpenAIChatProvider} from './openai-chat.mjs';
import {CodexProvider,checkCodexHome} from './codex.mjs';
import {fail,normalizeFailure} from './common.mjs';
export {ProviderError} from './common.mjs';

const DEFAULT_PATH=fileURLToPath(new URL('../data/providers.local.json',import.meta.url));
const allowed=new Set(['id','name','kind','enabled','enable_tools','base_url','model','api_key_env','api_key_file','timeout_ms','include_usage','max_completion_tokens','executable','home']);
const capabilities=c=>({text:true,attachments:false,tools:c?.enable_tools!==false});
export function validateProviderConfig(input) {
  if(!input||typeof input!=='object'||Array.isArray(input)||Object.keys(input).some(k=>!['version','providers'].includes(k))||input.version!==1||!Array.isArray(input.providers)||input.providers.length>16)fail('PROVIDER_INVALID_CONFIG');
  const ids=new Set();return input.providers.map(value=>{
    if(!value||typeof value!=='object'||Array.isArray(value)||Object.keys(value).some(k=>!allowed.has(k)))fail('PROVIDER_INVALID_CONFIG');
    const c={...value,enabled:value.enabled??true,timeout_ms:value.timeout_ms??120000};
    if(c.enable_tools!==undefined&&typeof c.enable_tools!=='boolean')fail('PROVIDER_INVALID_CONFIG');
    if(typeof c.id!=='string'||!(/^[A-Za-z0-9_-]{1,100}$/).test(c.id)||ids.has(c.id)||typeof c.name!=='string'||!c.name.trim()||c.name.length>100||/[\u0000-\u001f\u007f]/.test(c.name)||typeof c.enabled!=='boolean'||!Number.isSafeInteger(c.timeout_ms)||c.timeout_ms<1000||c.timeout_ms>180000)fail('PROVIDER_INVALID_CONFIG');ids.add(c.id);
    if(c.model!==undefined&&(typeof c.model!=='string'||!c.model.trim()||c.model.length>200||/[\u0000-\u001f\u007f]/.test(c.model)))fail('PROVIDER_INVALID_CONFIG');
    if(c.kind==='openai_chat'){
      let u;try{u=new URL(c.base_url);}catch{fail('PROVIDER_INVALID_CONFIG');}
      if(u.username||u.password||u.hash||u.search||!['http:','https:'].includes(u.protocol)||(u.protocol==='http:'&&!['127.0.0.1','localhost','[::1]'].includes(u.hostname)))fail('PROVIDER_INVALID_CONFIG');
      if(!c.model||!!c.api_key_env===!!c.api_key_file||c.executable!==undefined||c.home!==undefined)fail('PROVIDER_INVALID_CONFIG');
      if(c.api_key_env&&!/^[A-Za-z_][A-Za-z0-9_]{0,100}$/.test(c.api_key_env))fail('PROVIDER_INVALID_CONFIG');
      if(c.api_key_file&&(typeof c.api_key_file!=='string'||!isAbsolute(c.api_key_file)))fail('PROVIDER_INVALID_CONFIG');
      if(c.include_usage!==undefined&&typeof c.include_usage!=='boolean')fail('PROVIDER_INVALID_CONFIG');
      if(c.max_completion_tokens!==undefined&&(!Number.isSafeInteger(c.max_completion_tokens)||c.max_completion_tokens<1||c.max_completion_tokens>32768))fail('PROVIDER_INVALID_CONFIG');
      c.base_url=u.href.replace(/\/+$/,'');
    }else if(c.kind==='codex_app_server'){
      if(typeof c.executable!=='string'||!isAbsolute(c.executable)||typeof c.home!=='string'||!isAbsolute(c.home)||['base_url','api_key_env','api_key_file','include_usage','max_completion_tokens'].some(k=>c[k]!==undefined))fail('PROVIDER_INVALID_CONFIG');
      if(process.platform==='win32'&&!/\.exe$/i.test(c.executable))fail('PROVIDER_INVALID_CONFIG');
    }else fail('PROVIDER_INVALID_CONFIG');
    return c;
  });
}
function readConfig(path){if(!existsSync(path))return {version:1,providers:[]};try{if(lstatSync(path).size>65536)fail('PROVIDER_INVALID_CONFIG');return JSON.parse(readFileSync(path,'utf8'));}catch{fail('PROVIDER_INVALID_CONFIG');}}
export function createProviderRegistry({configPath,config,env=process.env,fetchImpl,spawnImpl}={}) {
  const path=resolve(configPath??env.JINGJING_PROVIDERS_FILE??DEFAULT_PATH);
  // Read afresh before every operation so a server-local credential rotation works.
  const configs=()=>validateProviderConfig(config??readConfig(path));
  const secret=c=>{
    let key='';try{if(c.api_key_env)key=env[c.api_key_env]??'';else if(c.api_key_file){if(lstatSync(c.api_key_file).size>8192)fail('PROVIDER_INVALID_CONFIG');key=readFileSync(c.api_key_file,'utf8').trim();}}catch{return '';}
    return typeof key==='string'&&key.length<=8192&&!/[\r\n]/.test(key)?key.trim():'';
  };
  const configured=c=>{if(!c.enabled)return false;if(c.kind==='openai_chat')return !!secret(c);try{checkCodexHome(c.home);return existsSync(c.executable);}catch{return false;}};
  const entry=id=>{const c=configs().find(c=>c.id===id);if(!c)fail('PROVIDER_NOT_FOUND');if(!c.enabled)fail('PROVIDER_NOT_CONFIGURED');return c;};
  const adapter=c=>c.kind==='openai_chat'?new OpenAIChatProvider(c,{fetchImpl,secret:()=>secret(c)}):new CodexProvider(c,{spawnImpl,env});
  return {
    catalog(){return configs().map(c=>({id:c.id,name:c.name,kind:c.kind,configured:configured(c),capabilities:capabilities(c),...(c.model?{model:c.model}:{})}));},
    async probe(id,{signal}={}){let result,c;try{c=entry(id);result=await adapter(c).probe({signal});}catch(error){result={ok:false,status:'unavailable',code:normalizeFailure(error,signal).code};}return {provider_id:id,...result,checked_at:Date.now(),capabilities:capabilities(c)};},
    async *stream(input){const c=entry(input.provider_id);if(!configured(c))fail('PROVIDER_NOT_CONFIGURED');if(c.enable_tools===false&&input.tools?.length)fail('PROVIDER_TOOLS_UNSUPPORTED');yield* adapter(c).stream(input);}
  };
}
