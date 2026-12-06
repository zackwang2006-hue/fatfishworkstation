/** Headless diagnostic only. No forced GC, personal data, GUI, or external provider. */
import assert from 'node:assert/strict';
import {mkdirSync,mkdtempSync,readFileSync,writeFileSync,appendFileSync,copyFileSync,existsSync} from 'node:fs';
import {join,resolve} from 'node:path';
import {randomUUID,createHash} from 'node:crypto';
import {PerformanceObserver,performance} from 'node:perf_hooks';
import {getHeapSpaceStatistics,getHeapStatistics} from 'node:v8';
import {setTimeout as delay} from 'node:timers/promises';
import {Store,canonical} from '../foundation/store.mjs';
import {LocalDatabase} from '../apps/windows/local-database.mjs';
import {ServerCache} from '../foundation/client/server-cache.mjs';
import {createWorkload} from './c2b1-workload.mjs';

const mode=process.argv[2]??'fixed';assert(['fixed','growth'].includes(mode));
const repo=resolve(import.meta.dirname,'..'),out=join(repo,'ops/evidence/0.8C2B2');mkdirSync(join(out,'private'),{recursive:true});
const directory=mkdtempSync(join(out,'private',`memory-${mode}-`)),runId='probe-'+randomUUID(),events=join(directory,'samples.jsonl'),start=performance.now();
const source=join(repo,'ops/evidence/0.8C2B1/runs/b1-5e66a782-f805-4560-8f93-13d1670831c9/workload');
const digest=x=>createHash('sha256').update(typeof x==='string'?x:canonical(x)).digest('hex');
const samples=[],gc=[];let w,store,local,cycle=0;
const gcObserver=new PerformanceObserver(list=>{for(const entry of list.getEntries()){const item={elapsedMs:performance.now()-start,kind:entry.detail?.kind,flags:entry.detail?.flags,durationMs:entry.duration};gc.push(item);appendFileSync(join(directory,'gc.jsonl'),JSON.stringify(item)+'\n');}});gcObserver.observe({entryTypes:['gc']});
function sample(stage,extra={}){const usage=process.memoryUsage(),value={stage,cycle,elapsedMs:performance.now()-start,...usage,spaces:getHeapSpaceStatistics().map(s=>({name:s.space_name,size:s.space_size,used:s.space_used_size,physical:s.physical_space_size})),mallocedMemory:getHeapStatistics().malloced_memory,...extra};samples.push(value);appendFileSync(events,JSON.stringify(value)+'\n');if(usage.rss>384*1024**2)throw Error('DIAGNOSTIC_RSS_LIMIT');return value;}
let failure=null;
try{
  sample('start');
  if(mode==='fixed'){
    const db=join(directory,'server.sqlite'),desktop=join(directory,'desktop');mkdirSync(desktop);copyFileSync(join(source,'server.sqlite'),db);copyFileSync(join(source,'desktop/desktop.sqlite'),join(desktop,'desktop.sqlite'));
    store=new Store(db);local=await LocalDatabase.open({directory:desktop});const cache=await ServerCache.open({storage:local.adapter('cache')});
    const counts={records:store.db.prepare('SELECT count(*) n FROM records').get().n,messages:store.db.prepare('SELECT count(*) n FROM chat_messages').get().n,memories:store.memory.all('memory').length};
    sample('fixed-open',counts);
    const fullDigest=()=>digest({records:store.db.prepare('SELECT * FROM records ORDER BY id').all().map(r=>store.publicRecord(r)),messages:store.db.prepare('SELECT * FROM chat_messages ORDER BY id').all(),memories:store.memory.all('memory').sort((a,b)=>a.id.localeCompare(b.id))});
    const before=fullDigest();
    for(cycle=1;cycle<=120;cycle++){
      const tick=performance.now();assert.deepEqual(cache.list({includeDeleted:true}).sort((a,b)=>a.id.localeCompare(b.id)),store.db.prepare('SELECT * FROM records ORDER BY id').all().map(r=>store.publicRecord(r)));assert.equal(fullDigest(),before);
      // Reflect B1's repeated whole-history lookups without any new business writes.
      store.memory.all('task');store.memory.retrieve('复习图形学',20);
      sample('fixed-scan',{durationMs:performance.now()-tick,...counts});await delay(Math.max(10,250-(performance.now()-tick)));
    }
    assert.equal(fullDigest(),before);sample('fixed-complete',counts);
  }else{
    w=await createWorkload({root:directory,runId});await w.recover();
    for(cycle=1;cycle<=60;cycle++){const tick=performance.now(),result=await w.cycle(cycle);sample('growth-cycle',{records:result.records,backup:Boolean(result.backup),durationMs:performance.now()-tick});await delay(Math.max(10,1500-(performance.now()-tick)));}
    const checkpoint=await w.checkpoint();assert.equal(checkpoint.queue_pending,0);sample('growth-complete',{records:checkpoint.records});
  }
  // Observe natural idle reclamation; no global.gc() or heap-limit changes.
  for(let i=0;i<15;i++){await delay(2000);sample('idle');}
}catch(error){failure=String(error.stack??error);}
finally{if(w)await w.close();local?.close();store?.close();sample('closed');await delay(100);gcObserver.disconnect();}
const first=samples.find(s=>['fixed-open','growth-cycle'].includes(s.stage)),peak=samples.reduce((a,b)=>a.rss>b.rss?a:b),last=samples.at(-1),major=gc.filter(e=>e.kind===4);
const report={mode,passed:!failure,failure,root:directory,runId,sourceScope:mode==='fixed'?'B1 final synthetic databases copied; complete unchanged record/history scan':'Current B1 workload with full HTTP/sync/chat/memory and periodic backup; every cycle adds data',forcedGc:false,node:process.version,elapsedMs:performance.now()-start,samples:samples.length,naturalGcEvents:gc.length,majorGcEvents:major.length,first,peak,last,gcMs:gc.reduce((n,e)=>n+e.durationMs,0),inputSha256:{workload:createHash('sha256').update(readFileSync(join(repo,'scripts/c2b1-workload.mjs'))).digest('hex'),probe:createHash('sha256').update(readFileSync(new URL(import.meta.url))).digest('hex')}};
writeFileSync(join(out,`memory-${mode}.json`),JSON.stringify(report,null,2));console.log(JSON.stringify({mode,passed:report.passed,root:directory,elapsedMs:report.elapsedMs,firstRss:first?.rss,peakRss:peak.rss,lastRss:last.rss,majorGcEvents:major.length,failure}));if(failure)process.exitCode=1;
