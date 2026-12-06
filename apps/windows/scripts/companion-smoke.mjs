import {mkdtemp,mkdir,readFile,writeFile} from 'node:fs/promises';
import {join} from 'node:path';
import {fileURLToPath} from 'node:url';
import {createHash} from 'node:crypto';
import assert from 'node:assert/strict';
import {spawn} from 'node:child_process';
import {once} from 'node:events';
const root=fileURLToPath(new URL('..',import.meta.url)),version=JSON.parse(await readFile(join(root,'package.json'),'utf8')).version;
const run=await mkdtemp(join(root,'.smoke-data/companion-')),outputPath=join(root,'evidence',version,'companion-runs',String(Date.now()));await mkdir(outputPath,{recursive:true});
const configPath=join(run,'config.json');await writeFile(configPath,JSON.stringify({phase:'companion',outputPath}));
const freeze=JSON.parse(await readFile(join(root,'evidence',version,'source-freeze.json'),'utf8'));async function verify(){for(const file of freeze.files)assert.equal(createHash('sha256').update(await readFile(join(root,'dist/WhaleWorkbench-win32-x64/resources/app',file.path))).digest('hex'),file.sha256);}await verify();
const env={...process.env,JINGJING_SMOKE_CONFIG:configPath};delete env.ELECTRON_RUN_AS_NODE;
const child=spawn(join(root,'dist/WhaleWorkbench-win32-x64/WhaleWorkbench.exe'),[],{env,windowsHide:true,stdio:['ignore','pipe','pipe']});let logs='';child.stdout.on('data',d=>logs+=d);child.stderr.on('data',d=>logs+=d);const timer=setTimeout(()=>child.kill(),90000);const [code]=await once(child,'exit');clearTimeout(timer);await writeFile(join(outputPath,'electron.log'),logs);if(code!==0){try{console.error(await readFile(join(run,'smoke-failure.json'),'utf8'));}catch{}throw Error('COMPANION_FAILED '+outputPath);}
await verify();const result=JSON.parse(await readFile(join(outputPath,'companion-native.json'),'utf8'));await writeFile(join(root,'evidence',version,'companion-native.json'),JSON.stringify({...result,outputPath,sourceAggregateSha256:freeze.aggregateSha256},null,2));console.log(JSON.stringify({passed:true,checks:result.checks,outputPath}));
