import {mkdir,mkdtemp,writeFile,readFile,copyFile,readdir} from 'node:fs/promises';
import {join,relative} from 'node:path';
import {fileURLToPath} from 'node:url';
import {spawn} from 'node:child_process';
import {once} from 'node:events';
import {createHash} from 'node:crypto';
import assert from 'node:assert/strict';
import {Attachments} from '../../../foundation/attachments.mjs';
import {Store} from '../../../foundation/store.mjs';
import {createServer} from '../../../foundation/server.mjs';
const root=fileURLToPath(new URL('..',import.meta.url)),version=JSON.parse(await readFile(join(root,'package.json'),'utf8')).version;
const parent=join(root,'.smoke-data');await mkdir(parent,{recursive:true});const run=await mkdtemp(join(parent,'wake-')),outputPath=join(root,'evidence',version,'wake-runs',Date.now().toString());await mkdir(outputPath,{recursive:true});
const fakeAudioPath=join(run,'explicit-sapi-synthetic.wav');await copyFile(join(root,'../../research/wake/hello-whale-chromium.wav'),fakeAudioPath);
const store=new Store(join(run,'server.sqlite')),device=store.issueDevice('Synthetic wake acceptance');let asrCalls=0;
const server=createServer(store,{attachments:new Attachments(store,{directory:join(run,'files')}),voiceProviders:{catalog:()=>({providers:[],configuration_error:null}),transcribe:async()=>{asrCalls++;throw Error('UNEXPECTED_ASR');}},logger(){}});server.listen(0,'127.0.0.1');await once(server,'listening');
const credentialsPath=join(run,'credentials.json'),configPath=join(run,'config.json');await writeFile(credentialsPath,JSON.stringify(device));
const config={phase:'wake-ui',baseUrl:'http://127.0.0.1:'+server.address().port,credentialsPath,fakeAudioPath,outputPath};
async function inventory(){const dir=join(root,'dist/WhaleWorkbench-win32-x64/resources/app'),files={};async function visit(p){for(const e of await readdir(p,{withFileTypes:true})){const f=join(p,e.name);if(e.isDirectory())await visit(f);else files[relative(dir,f).replaceAll('\\','/')]=createHash('sha256').update(await readFile(f)).digest('hex');}}await visit(dir);return files;}
const before=await inventory();
async function launch(){await writeFile(configPath,JSON.stringify(config));const env={...process.env,JINGJING_SMOKE_CONFIG:configPath};delete env.ELECTRON_RUN_AS_NODE;const child=spawn(join(root,'dist/WhaleWorkbench-win32-x64/WhaleWorkbench.exe'),[],{env,stdio:['ignore','pipe','pipe'],windowsHide:true});let log='';child.stdout.on('data',x=>log+=x);child.stderr.on('data',x=>log+=x);const timeout=setTimeout(()=>child.kill(),180000);const [code]=await once(child,'exit');clearTimeout(timeout);await writeFile(join(outputPath,config.phase+'.log'),log);if(code!==0){let failure;try{failure=await readFile(join(run,'smoke-failure.json'),'utf8');}catch{failure=log;}throw Error(failure);}}
try{await launch();config.phase='wake-reopen';await launch();assert.equal(asrCalls,0);assert.deepEqual(await inventory(),before);const report={passed:true,version,at:new Date().toISOString(),runtime_hashes:before,source_hashes:await inventory(),native:JSON.parse(await readFile(join(outputPath,'wake-native.json'),'utf8')),reopen:JSON.parse(await readFile(join(outputPath,'wake-reopen.json'),'utf8')),asr_calls:asrCalls,real_microphone_tested:false,input_sha256:createHash('sha256').update(await readFile(fakeAudioPath)).digest('hex'),private_run:run,output:outputPath};await writeFile(join(outputPath,'verification.json'),JSON.stringify(report,null,2));await writeFile(join(root,'evidence',version,'wake-native.json'),JSON.stringify(report,null,2));console.log(JSON.stringify({passed:true,checks:report.native.checks,timings_ms:report.native.timings_ms,outputPath}));}
finally{server.chatRuntime.close();server.closeAllConnections();await new Promise(r=>server.close(r));store.close();}
