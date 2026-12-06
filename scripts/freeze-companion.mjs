import {readdir,readFile,writeFile,mkdir} from 'node:fs/promises';
import {join,relative} from 'node:path';
import {fileURLToPath} from 'node:url';
import {createHash} from 'node:crypto';
import assert from 'node:assert/strict';
const root=fileURLToPath(new URL('..',import.meta.url)),project=join(root,'apps/windows'),base=join(project,'dist/WhaleWorkbench-win32-x64/resources/app'),version=JSON.parse(await readFile(join(project,'package.json'),'utf8')).version;
const files=[],digest=b=>createHash('sha256').update(b).digest('hex');
async function walk(p){for(const e of await readdir(p,{withFileTypes:true})){const f=join(p,e.name);if(e.isDirectory())await walk(f);else{const b=await readFile(f),path=relative(base,f).replaceAll('\\','/');const source=path.startsWith('vendor/foundation/')?join(root,path.slice(7)):join(project,path);assert.equal(digest(await readFile(source)),digest(b),path);files.push({path,bytes:b.length,sha256:digest(b)});}}}
await walk(base);files.sort((a,b)=>a.path.localeCompare(b.path,'en'));const evidence=join(project,'evidence',version),target=join(evidence,'source-freeze.json');await mkdir(evidence,{recursive:true});
try{const previous=await readFile(target,'utf8'),old=JSON.parse(previous);await mkdir(join(evidence,'previous-freezes'),{recursive:true});await writeFile(join(evidence,'previous-freezes',old.aggregateSha256+'.json'),previous);}catch(e){if(e.code!=='ENOENT')throw e;}
const aggregateSha256=digest(JSON.stringify(files));await writeFile(target,JSON.stringify({version,files,aggregateSha256},null,2));console.log(JSON.stringify({version,files:files.length,aggregateSha256}));
