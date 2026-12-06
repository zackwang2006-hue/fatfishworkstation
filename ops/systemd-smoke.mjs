// Reversible Linux user-unit check. Never installs/enables a persistent system service.
import {spawnSync} from 'node:child_process';import {setTimeout as delay} from 'node:timers/promises';import {randomUUID} from 'node:crypto';import {mkdirSync,writeFileSync,readFileSync} from 'node:fs';import {join} from 'node:path';
import {init,request,ops} from './tests/helpers.mjs';
import {sha} from './common.mjs';
if(process.platform!=='linux')throw Error('LINUX_REQUIRED');
const f=await init(),unit='jingjing-ops-test-'+randomUUID(),cli=join(ops,'cli.mjs');
const command=(file,args,required=true)=>{const r=spawnSync(file,args,{encoding:'utf8'});if(required&&r.status!==0)throw Error('SYSTEMD_COMMAND_FAILED '+r.stderr);return r;};
const state=()=>Object.fromEntries(command('systemctl',['--user','show',unit,'-p','MainPID','-p','NRestarts','-p','ActiveState']).stdout.trim().split('\n').map(line=>line.split('=')));
let report;
try{
 command('systemd-run',['--user','--collect','--unit='+unit,'--property=Type=exec','--property=Restart=on-failure','--property=RestartSec=1',`--property=ExecStartPre=${process.execPath} ${cli} recover-dead-locks`,'--setenv=JINGJING_SERVER_DATA='+f.root,'--working-directory='+ops,process.execPath,cli,'serve']);
 async function ready(previous){for(let i=0;i<80;i++){const s=state();if(Number(s.MainPID)>0&&s.MainPID!==previous){try{const r=await request(f.config,'/ops/health');if(r.status===200)return s;}catch{}}await delay(250);}throw Error('SERVICE_NOT_READY');}
 const before=await ready();command('systemctl',['--user','kill','--signal=SIGKILL',unit]);const after=await ready(before.MainPID);
 if(Number(after.NRestarts)<1)throw Error('RESTART_NOT_OBSERVED');
 const health=JSON.parse(readFileSync(join(f.root,'health.json'),'utf8'));report={passed:true,unit,scope:'temporary Linux user unit; not public server boot',before,after,rss_bytes:health.rss_bytes,model_calls:0,qq_enabled:false,sources:Object.fromEntries(['runtime.mjs','cli.mjs','common.mjs','edge.mjs','systemd-smoke.mjs'].map(n=>[n,sha(readFileSync(join(ops,n)))]))};
}finally{command('systemctl',['--user','stop',unit],false);command('systemctl',['--user','reset-failed',unit],false);}
report.stopped=command('systemctl',['--user','is-active',unit],false).status!==0;if(!report.stopped)throw Error('TEST_SERVICE_LEFT_RUNNING');mkdirSync(join(ops,'evidence/0.8A'),{recursive:true});writeFileSync(join(ops,'evidence/0.8A/systemd.json'),JSON.stringify(report,null,2)+'\n');console.log(JSON.stringify(report));
