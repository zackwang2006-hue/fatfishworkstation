import {readFile,writeFile,readdir,mkdir,copyFile,cp} from 'node:fs/promises';
import {join,dirname,relative} from 'node:path';
import {fileURLToPath} from 'node:url';
import {createHash} from 'node:crypto';
const project=fileURLToPath(new URL('..',import.meta.url)),version=JSON.parse(await readFile(join(project,'package.json'),'utf8')).version,stage=join(project,'dist/WhaleWorkbench-win32-x64/resources/app'),evidence=join(project,'evidence',version),files=[];
try{const previous=JSON.parse(await readFile(join(evidence,'source-freeze.json'),'utf8')),target=join(evidence,'candidates',previous.aggregateSha256);await mkdir(target,{recursive:true});await copyFile(join(evidence,'source-freeze.json'),join(target,'source-freeze.json'));await cp(join(evidence,'frozen-app'),join(target,'frozen-app'),{recursive:true,force:false,errorOnExist:false});}catch(error){if(error.code!=='ENOENT')throw error;}
async function visit(directory){for(const item of await readdir(directory,{withFileTypes:true})){const path=join(directory,item.name);if(item.isDirectory())await visit(path);else if(item.isFile()){const bytes=await readFile(path),name=relative(stage,path).replaceAll('\\','/'),target=join(evidence,'frozen-app',name);await mkdir(dirname(target),{recursive:true});await copyFile(path,target);files.push({path:name,bytes:bytes.length,sha256:createHash('sha256').update(bytes).digest('hex')});}}}
await visit(stage);files.sort((a,b)=>a.path.localeCompare(b.path,'en'));const aggregateSha256=createHash('sha256').update(JSON.stringify(files.map(({path,bytes,sha256})=>({bytes,path,sha256})))).digest('hex');
const manifest={version,capturedAt:new Date().toISOString(),stage,files,aggregateSha256};
await writeFile(join(evidence,'source-freeze.json'),JSON.stringify(manifest,null,2));
console.log(JSON.stringify({files:files.length,aggregateSha256}));
