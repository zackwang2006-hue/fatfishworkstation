import {lstatSync,openSync,fstatSync,readFileSync,closeSync,readdirSync,constants} from 'node:fs';
import {join,resolve} from 'node:path';
import {fileURLToPath} from 'node:url';
import {createHash} from 'node:crypto';

const root=fileURLToPath(new URL('./',import.meta.url));
export const COMPANION_LIMITS=Object.freeze({fileBytes:16384,promptBytes:8192,totalPromptBytes:32768,skills:16});
const fail=()=>{throw Object.assign(new Error('COMPANION_PACKAGE_INVALID'),{code:'COMPANION_PACKAGE_INVALID'});};
const bytes=s=>Buffer.byteLength(s,'utf8');
const validString=(s,max)=>typeof s==='string'&&s.trim().length>0&&bytes(s)<=max&&!s.includes('\0')&&!/[\uD800-\uDBFF](?![\uDC00-\uDFFF])|(?<![\uD800-\uDBFF])[\uDC00-\uDFFF]/u.test(s);
function directory(path){const s=lstatSync(path);if(s.isSymbolicLink()||!s.isDirectory())fail();}
function jsonFile(path){
 const before=lstatSync(path);if(before.isSymbolicLink()||!before.isFile()||before.size>COMPANION_LIMITS.fileBytes)fail();
 const fd=openSync(path,constants.O_RDONLY|(constants.O_NOFOLLOW??0));
 try{const opened=fstatSync(fd);if(!opened.isFile()||opened.size>COMPANION_LIMITS.fileBytes||opened.ino!==before.ino||opened.dev!==before.dev)fail();const raw=readFileSync(fd);if(raw.length>COMPANION_LIMITS.fileBytes)fail();const text=new TextDecoder('utf-8',{fatal:true}).decode(raw);return {value:JSON.parse(text),sha256:createHash('sha256').update(raw).digest('hex')};}finally{closeSync(fd);}
}
function validate(value,kind,known){
 const fields=['schema_version','id','version','name','description',...(kind==='persona'?['owner_address','prompt']:['instructions','allowed_tools'])];
 if(!value||Array.isArray(value)||typeof value!=='object'||Object.keys(value).length!==fields.length||fields.some(k=>!Object.hasOwn(value,k))||value.schema_version!==1)fail();
 if(typeof value.id!=='string'||typeof value.version!=='string'||!/^[a-z][a-z0-9-]{0,47}$/.test(value.id)||!/^[0-9]+\.[0-9]+\.[0-9]+$/.test(value.version)||!validString(value.name,160)||!validString(value.description,1024))fail();
 if(!validString(value[kind==='persona'?'prompt':'instructions'],COMPANION_LIMITS.promptBytes))fail();
 if(kind==='persona'&&!validString(value.owner_address,200))fail();
 if(kind==='skill'&&(!Array.isArray(value.allowed_tools)||!value.allowed_tools.length||value.allowed_tools.length>32||new Set(value.allowed_tools).size!==value.allowed_tools.length||value.allowed_tools.some(t=>typeof t!=='string'||t==='run_skill_tool'||!known.has(t))))fail();
 const {schema_version,...out}=value;return out;
}
function freeze(value){if(value&&typeof value==='object'){Object.values(value).forEach(freeze);Object.freeze(value);}return value;}

/** Server-local declarative JSON only: no module imports, commands or network. */
export function loadCompanionPackages({directory:base=root,knownTools=[]}={}){
 try{
  if(!Array.isArray(knownTools)||knownTools.some(t=>typeof t!=='string')||new Set(knownTools).size!==knownTools.length)fail();
  base=resolve(base);directory(base);directory(join(base,'companion'));directory(join(base,'skills'));
  const known=new Set(knownTools),p=jsonFile(join(base,'companion','persona.json'));
  const persona={...validate(p.value,'persona',known),sha256:p.sha256};
  const entries=readdirSync(join(base,'skills'),{withFileTypes:true});if(entries.length>COMPANION_LIMITS.skills)fail();
  const skills=[];let total=bytes(persona.prompt);
  for(const entry of entries.sort((a,b)=>a.name.localeCompare(b.name))){
   if(!/^[a-z][a-z0-9-]{0,47}$/.test(entry.name)||!entry.isDirectory()||entry.isSymbolicLink())fail();
   const dir=join(base,'skills',entry.name);directory(dir);
   if(readdirSync(dir).some(n=>n!=='skill.json'))fail();
   const f=jsonFile(join(dir,'skill.json')),skill={...validate(f.value,'skill',known),sha256:f.sha256};
   if(skill.id!==entry.name||skills.some(s=>s.id===skill.id))fail();
   total+=bytes(skill.instructions);if(total>COMPANION_LIMITS.totalPromptBytes)fail();skills.push(skill);
  }
  return freeze({persona,skills});
 }catch{fail();}
}
