/** File-only validation. Does not start applications, servers or accounts. */
import assert from 'node:assert/strict';
import {readFileSync,writeFileSync,existsSync} from 'node:fs';
import {join,dirname,resolve,relative} from 'node:path';
import {DatabaseSync} from 'node:sqlite';
import {PROJECT_ROOT,digest,verifyA7Preflight,verifyRepairSource,assertIsolatedRun} from './c2b2-guard.mjs';
import {sourceManifest,validatePreflight} from './c2b2-run-utils.mjs';
const root=PROJECT_ROOT,out=join(root,'ops/evidence/0.8C2B2'),json=p=>JSON.parse(readFileSync(p,'utf8').replace(/^\uFEFF/,''));
const runRoot=json(join(out,'final-run.json')).root;assertIsolatedRun(runRoot);
const r=json(join(runRoot,'result.json')),pre=json(join(r.config.preflightRoot,'result.json')),source=sourceManifest(root);
assert(r.passed&&r.backendEightHoursPassed&&r.mode==='endurance');assert.equal(r.dualClientEightHoursPassed,false);assert.equal(r.errors.length,0);assert.equal(r.segments.length,1);
assert(r.segments[0].durationMs>=28800000&&r.config.durationSeconds===28800&&r.config.intervalMs===60000);assert(r.segments[0].memoryTrend.sufficientWindow&&r.segments[0].memoryTrend.growth<=.2);
assert(r.cycles>=480&&r.cycles<=482);assert.equal(r.segments[0].warmup.cycles,20);assert.equal(r.segments[0].lastCheckpoint.records,384);assert.equal(r.segments[0].lastCheckpoint.queue_pending,0);assert.equal(r.segments[0].lastCheckpoint.inFlight,null);assert.equal(r.segments[0].lastCheckpoint.pending,false);
validatePreflight(pre,source.aggregateSha256);assert.equal(r.sourceAggregateSha256,source.aggregateSha256);
for(const base of [runRoot,r.config.preflightRoot]){
  const manifest=json(join(base,'source-manifest.json'));assert.equal(manifest.aggregateSha256,source.aggregateSha256);
  for(const [name,sha] of Object.entries(manifest.files))assert.equal(digest(join(base,'frozen-source',name)),sha,name);
  assert(!existsSync(join(base,'active.lock')));
}
const metrics=readFileSync(join(runRoot,'metrics.jsonl'),'utf8').trim().split('\n').map(JSON.parse),events=readFileSync(join(runRoot,'events.jsonl'),'utf8').trim().split('\n').map(JSON.parse);
const measured=metrics.filter(x=>Number.isFinite(x.measurementElapsedMs));assert(measured.length>=14000);assert(metrics.every(x=>x.rss<=r.config.workerRssLimitBytes&&x.supervisorRss<=r.config.supervisorRssLimitBytes));
assert(r.noObservedTargetWindows&&r.windowAudits>=1300);assert.equal(events.filter(x=>x.type==='failure').length,0);
const cycles=events.filter(x=>x.type==='cycle');assert.equal(cycles.length,r.cycles);assert(cycles.every(x=>Object.values(x.result.checks).every(Boolean)&&x.result.queue_pending===0));
assert(r.segments[0].lastCheckpoint.checks.real_tcp_disconnect_preserves_original_command);assert.equal(r.nativeClientsLaunched,false);assert.equal(r.externalServicesUsed,false);
for(const segment of r.segments)assert.throws(()=>process.kill(segment.pid,0),{code:'ESRCH'});
const db=new DatabaseSync(join(runRoot,'workload/server.sqlite'),{readOnly:true});let records,commands,chatMessages;
try{assert.equal(db.prepare('PRAGMA integrity_check').get().integrity_check,'ok');records=db.prepare('SELECT count(*) AS n FROM records').get().n;commands=db.prepare('SELECT count(*) AS n FROM commands').get().n;chatMessages=db.prepare('SELECT count(*) AS n FROM chat_messages').get().n;assert.equal(records,384);}finally{db.close();}
const a7=verifyA7Preflight(),old=json(join(root,'foundation/evidence/0.8C2A7/agent-integration.json'));for(const [name,sha] of Object.entries(old.source_sha256))verifyRepairSource(join(root,name),sha);
const supervisor=json(join(out,'supervisor-tests.json'));assert(supervisor.passed&&supervisor.checks.length===3);
for(const [name,n] of [['guard-utils-tests.log',10],['supervisor-tests-first.log',3],['workload-tests-warmup.log',4]]){const text=readFileSync(join(out,name),'utf8');assert(text.includes('pass '+n)&&text.includes('fail 0'),name);}
const faultRoot=json(join(out,'fault-run.json')).root,fault=json(join(faultRoot,'result.json'));assertIsolatedRun(faultRoot);assert(fault.passed&&fault.segments.length===2&&fault.segments[0].interruptionPrepared);assert.equal(fault.sourceAggregateSha256,source.aggregateSha256);
for(const key of ['crash_original_command_and_payload','post_commit_reply_loss_exactly_once','chat_partial_preserved_and_interrupted','memory_task_interrupted_without_model_retry'])assert.equal(fault.segments[1].recovery.checks[key],true);
let links=0;for(const name of ['README.md','docs/0.8C2B2实施与验收记录.md','docs/0.8C2B2后台与存储持续运行执行方案.md','docs/0.8C2B3原生隔离验收与部署恢复准备.md','docs/未完成事项.md','docs/开发缺口台账.md','docs/人工验收清单.md','docs/下一批执行方案.md','docs/0.8C2性能规模与持续运行执行方案.md']){
  const path=join(root,name),text=readFileSync(path,'utf8');for(const match of text.matchAll(/\]\(([^)]+)\)/g)){const value=match[1];if(value.includes('://')||value.startsWith('#'))continue;const target=resolve(dirname(path),value.split('#')[0]);assert(existsSync(target)||target===join(out,'delivery.json'),`missing link ${name}: ${value}`);links++;}
}
const count=(path,pattern)=>new Set([...readFileSync(join(root,path),'utf8').matchAll(pattern)].map(m=>m[1])).size;
assert.equal(count('docs/开发缺口台账.md',/^\| (D\d+) \|/gm),21);assert.equal(count('docs/开发缺口台账.md',/^\| (E\d+) \|/gm),7);assert.equal(count('docs/人工验收清单.md',/^\| (MAN-[^ |]+) \|/gm),71);
const report={phase:'0.8C2B2',passed:true,candidate:a7.candidate,checkedAtUtc:new Date().toISOString(),targetedChecks:17,runRoot,preflightRoot:r.config.preflightRoot,faultRoot,startedAtUtc:r.segments[0].readyAtUtc,endedAtUtc:r.segments[0].endedAtUtc,continuousMs:r.segments[0].durationMs,cycles:r.cycles,warmupCycles:20,memoryTrend:r.segments[0].memoryTrend,maxWorkerRssBytes:Math.max(...metrics.map(x=>x.rss)),maxSupervisorRssBytes:Math.max(...metrics.map(x=>x.supervisorRss)),maxDiskBytes:r.maxDiskBytes,resourceSamples:measured.length,windowAudits:r.windowAudits,cycleP95Ms:r.cycleP95Ms,cycleMaxMs:r.cycleMaxMs,backupRestoreCycles:cycles.filter(x=>x.result.backup).length,records,commands,chatMessages,sourceAggregateSha256:source.aggregateSha256,sourceFiles:Object.keys(source.files).length,packages:a7.packages,backendEightHoursPassed:true,dualClientEightHoursPassed:false,currentWindowsNativeTested:false,physicalS23Tested:false,realServicesTested:false,productCodeChanged:true,existingPackagesContainRepair:false,docLinks:links,retainedIds:{D:21,E:7,MAN:71}};
writeFileSync(join(out,'delivery.json'),JSON.stringify(report,null,2)+'\n');console.log(JSON.stringify(report,null,2));
