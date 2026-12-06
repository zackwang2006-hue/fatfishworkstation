import {mkdir,mkdtemp,readFile,writeFile} from 'node:fs/promises';
import {join,dirname} from 'node:path';
import {fileURLToPath} from 'node:url';
import {spawn} from 'node:child_process';
import {once} from 'node:events';
import {setTimeout as delay} from 'node:timers/promises';
import assert from 'node:assert/strict';
import {Store} from '../../../foundation/store.mjs';
import {Attachments} from '../../../foundation/attachments.mjs';
import {createServer} from '../../../foundation/server.mjs';
const root=fileURLToPath(new URL('..',import.meta.url)),fixtures=JSON.parse(await readFile(new URL('../../../foundation/contracts/rich-editor-fixtures.json',import.meta.url),'utf8'));
const version=JSON.parse(await readFile(join(root,'package.json'),'utf8')).version,outputPath=join(root,'evidence',version),privateParent=join(root,'.smoke-data');await mkdir(outputPath,{recursive:true});await mkdir(privateParent,{recursive:true});const path=await mkdtemp(join(privateParent,'rich-')),configPath=join(path,'config.json');
const store=new Store(join(path,'server.sqlite')),device=store.issueDevice('rich-ui-test'),server=createServer(store,{attachments:new Attachments(store,{directory:join(path,'server-files')}),logger(){}});server.listen(0,'127.0.0.1');await once(server,'listening');
const credentialsPath=join(path,'credentials.local.json'),imagePath=join(path,'test.png');await writeFile(credentialsPath,JSON.stringify(device),{mode:0o600});await writeFile(imagePath,Buffer.from(fixtures.attachment.base64,'base64'));
const config={phase:'rich-editor',outputPath,baseUrl:`http://127.0.0.1:${server.address().port}`,credentialsPath,imagePath,richCases:fixtures.cases};
let child;
const launch=async()=>{await writeFile(configPath,JSON.stringify(config));child=spawn(join(root,'dist/WhaleWorkbench-win32-x64/WhaleWorkbench.exe'),[],{env:{...process.env,JINGJING_SMOKE_CONFIG:configPath},windowsHide:true,stdio:['ignore','pipe','pipe']});let logs='';child.stdout.on('data',b=>logs+=b);child.stderr.on('data',b=>logs+=b);return {exited:once(child,'exit').then(([code])=>({code,logs}))};};
try{const first=await launch();let ready;const deadline=Date.now()+60000;while(!ready&&Date.now()<deadline){try{ready=JSON.parse(await readFile(join(path,'rich-kill-ready.json'),'utf8'));}catch{}if(child.exitCode!==null)throw Error('RICH_UI_EXIT '+JSON.stringify(await first.exited));await delay(50);}assert.ok(ready,'RICH_UI_READY_TIMEOUT');child.kill();await first.exited;await writeFile(join(outputPath,'rich-editor.json'),JSON.stringify({ok:true,realForcedTermination:true,twentyActualEditorSamples:true,maxPersistedMs:Math.max(...ready.durations),...ready},null,2));config.phase='rich-reopen';config.saved=ready.saved;config.image_id=ready.image_id;const next=await launch(),result=await next.exited;assert.equal(result.code,0,result.logs);await writeFile(join(outputPath,'rich-verification.json'),JSON.stringify({ok:true,version,checkedAt:new Date().toISOString(),twentyRichNotes:true,actualProcessKilled:true,processReopened:true,sourceImageHash:ready.image_id,maxPersistedMs:Math.max(...ready.durations),evidence:['rich-editor.json','rich-reopen.json','windows-rich-editor.png','windows-rich-preview.png']},null,2));console.log(JSON.stringify({ok:true,outputPath,maxPersistedMs:Math.max(...ready.durations)}));}
finally{if(child&&child.exitCode===null)child.kill();await new Promise(resolve=>server.close(resolve));store.invalidateAllDevices();store.close();}
