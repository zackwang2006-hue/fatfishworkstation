import test from 'node:test';
import assert from 'node:assert/strict';
import {spawn} from 'node:child_process';
import {readFileSync,writeFileSync,existsSync,unlinkSync,readdirSync} from 'node:fs';
import {join} from 'node:path';
import {setTimeout as delay} from 'node:timers/promises';
import {PROJECT_ROOT,assertIsolatedRun,guardedPath} from './c2b1-guard.mjs';
const report=[];
function start(args){
  const child=spawn(process.execPath,['--max-old-space-size=256',join(PROJECT_ROOT,'scripts/run-c2b1.mjs'),...args],{cwd:PROJECT_ROOT,windowsHide:true,shell:false,stdio:['ignore','pipe','pipe']});
  const handle={child,stdout:'',stderr:'',root:null};child.stdout.on('data',b=>{handle.stdout+=b;for(const line of handle.stdout.split('\n'))try{const value=JSON.parse(line);if(value.root)handle.root=value.root;}catch{}});child.stderr.on('data',b=>handle.stderr+=b);
  handle.done=new Promise((resolve,reject)=>{child.once('error',reject);child.once('close',(code,signal)=>resolve({code,signal}));});return handle;
}
async function until(fn,timeout=20000){const start=Date.now();while(Date.now()-start<timeout){const value=fn();if(value)return value;await delay(100);}throw Error('SUPERVISOR_TEST_TIMEOUT');}
const events=h=>h.root&&existsSync(join(h.root,'events.jsonl'))?readFileSync(join(h.root,'events.jsonl'),'utf8').trim().split('\n').filter(Boolean).map(JSON.parse):[];
const read=h=>JSON.parse(readFileSync(join(h.root,'result.json'),'utf8'));
test('STOP preserves checkpoint; explicit resume starts a separate uncombined session', {timeout:60000},async()=>{
  const h=start(['--duration-seconds','30','--interval-ms','3000']);let resumed;
  try{
    await until(()=>events(h).find(e=>e.type==='cycle'));assertIsolatedRun(h.root);writeFileSync(guardedPath(h.root,'STOP'),'test graceful stop\n');
    const firstExit=await h.done;assert.equal(firstExit.code,1,h.stderr);const first=read(h);assert.equal(first.status,'stopped');assert.equal(first.errors.length,0);assert.equal(first.stopReason,'stop-file');assert(first.segments.at(-1).lastCheckpoint.lastCycle>=1);assert(!existsSync(join(h.root,'active.lock')));
    unlinkSync(guardedPath(h.root,'STOP'));resumed=start(['--resume',h.root]);assert.equal((await resumed.done).code,0,resumed.stderr);
    const final=read(h);assert(final.passed);assert.notEqual(final.sessionId,first.sessionId);assert.equal(final.backendEightHoursPassed,false);assert.equal(final.segments[0].recovery.checks.records_chat_memory_reopen_digest,true);assert(readdirSync(h.root).filter(n=>/^result-.*\.json$/.test(n)).length===2);
    for(const segment of [...first.segments,...final.segments])assert.throws(()=>process.kill(segment.pid,0),{code:'ESRCH'});
    report.push({check:'stop-and-resume',root:h.root,passed:true,sessionIds:[first.sessionId,final.sessionId]});
  }finally{if(h.child.exitCode===null)h.child.kill('SIGKILL');if(resumed?.child.exitCode===null)resumed.child.kill('SIGKILL');}
});
test('unexpected worker death fails the run and preserves evidence', {timeout:30000},async()=>{
  const h=start(['--duration-seconds','30']);
  try{
    const completed=await until(()=>events(h).find(e=>e.type==='cycle'));assertIsolatedRun(h.root);
    // Only the worker whose PID was emitted by this owned supervisor is targeted.
    const started=events(h).find(e=>e.type==='worker-start');assert.equal(started.pid,completed.pid);process.kill(started.pid,'SIGKILL');
    assert.equal((await h.done).code,1,h.stderr);const result=read(h);assert.equal(result.passed,false);assert(result.errors.includes('UNEXPECTED_WORKER_EXIT'));assert.equal(result.backendEightHoursPassed,false);assert(!existsSync(join(h.root,'active.lock')));assert.throws(()=>process.kill(started.pid,0),{code:'ESRCH'});
    report.push({check:'unexpected-worker-death',root:h.root,passed:true,expectedFailure:result.errors});
  }finally{if(h.child.exitCode===null)h.child.kill('SIGKILL');}
});
test.after(()=>writeFileSync(join(PROJECT_ROOT,'ops/evidence/0.8C2B1/supervisor-tests.json'),JSON.stringify({checks:report,passed:report.length===2&&report.every(c=>c.passed)},null,2)));
