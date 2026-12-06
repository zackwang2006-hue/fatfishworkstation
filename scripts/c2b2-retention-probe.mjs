/** In-process allocation sampling, diagnostic only; no debugger port, pause, or forced GC. */
import assert from 'node:assert/strict';
import {Session} from 'node:inspector';
import {promisify} from 'node:util';
import {mkdirSync,mkdtempSync,writeFileSync} from 'node:fs';
import {join,resolve} from 'node:path';
import {randomUUID} from 'node:crypto';
import {PerformanceObserver,performance} from 'node:perf_hooks';
import {setTimeout as delay} from 'node:timers/promises';
import {createWorkload} from './c2b2-workload.mjs';

const repo=resolve(import.meta.dirname,'..'),out=join(repo,'ops/evidence/0.8C2B2');mkdirSync(join(out,'private'),{recursive:true});
const root=mkdtempSync(join(out,'private/b2-retention-')),runId='allocation-'+randomUUID(),session=new Session(),gc=[],start=performance.now();
assert.equal(typeof global.gc,'undefined','Do not run allocation diagnostics with forced-GC flags');
const observer=new PerformanceObserver(list=>gc.push(...list.getEntries().map(e=>({kind:e.detail?.kind,durationMs:e.duration,elapsedMs:performance.now()-start}))));observer.observe({entryTypes:['gc']});
session.connect();const post=promisify(session.post.bind(session));let workload,failure,profile;
const samples=[];function sample(stage){const x={stage,elapsedMs:performance.now()-start,...process.memoryUsage()};samples.push(x);if(x.rss>384*1024**2)throw Error('DIAGNOSTIC_RSS_LIMIT');}
try{
  await post('HeapProfiler.enable');await post('HeapProfiler.startSampling',{samplingInterval:16384});
  workload=await createWorkload({root,runId});await workload.recover();sample('opened');
  for(let i=1;i<=500;i++){const tick=performance.now();await workload.cycle(i);sample('cycle-'+i);await delay(Math.max(10,2000-(performance.now()-tick)));}
  sample('cycles-complete');await delay(15000);sample('natural-idle');
  profile=(await post('HeapProfiler.stopSampling')).profile;
}catch(error){failure=String(error.stack??error);}
finally{await workload?.close();sample('closed');observer.disconnect();session.disconnect();}
const grouped=new Map(),stack=[];function visit(node){const c=node.callFrame,frame=`${c.functionName||'(anonymous)'} @ ${c.url||'(native)'}:${c.lineNumber+1}`;stack.push(frame);if(node.selfSize){const key=frame,item=grouped.get(key)??{frame,estimatedRetainedBytes:0,exampleStack:stack.slice(-12)};item.estimatedRetainedBytes+=node.selfSize;grouped.set(key,item);}for(const child of node.children??[])visit(child);stack.pop();}
if(profile){visit(profile.head);writeFileSync(join(root,'allocation-profile.json'),JSON.stringify(profile));}
const frames=[...grouped.values()].sort((a,b)=>b.estimatedRetainedBytes-a.estimatedRetainedBytes);
const result={passed:!failure,failure:failure??null,root,runId,scope:'500 B2 workload cycles and 15s natural idle; sampling estimates allocations still tracked, not an exact heap census',forcedGc:false,debuggerPortOpened:false,samplingInterval:16384,elapsedMs:performance.now()-start,samples,naturalGcEvents:gc.length,naturalMajorGcEvents:gc.filter(e=>e.kind===4).length,totalEstimatedRetainedBytes:frames.reduce((n,f)=>n+f.estimatedRetainedBytes,0),topFrames:frames.slice(0,25)};
writeFileSync(join(out,'memory-retention-500-repaired.json'),JSON.stringify(result,null,2));console.log(JSON.stringify({passed:result.passed,root,elapsedMs:result.elapsedMs,totalEstimatedRetainedBytes:result.totalEstimatedRetainedBytes,topFrames:result.topFrames.slice(0,8),failure}));if(failure)process.exitCode=1;
