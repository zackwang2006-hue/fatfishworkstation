/** Fixed Node-only worker. Never imports Electron or environment model providers. */
import {readFileSync,existsSync} from 'node:fs';
import {join} from 'node:path';
import {performance,monitorEventLoopDelay} from 'node:perf_hooks';
import {setTimeout as delay} from 'node:timers/promises';
import {assertIsolatedRun} from './c2b2-guard.mjs';
import {createWorkload} from './c2b2-workload.mjs';
import {validateConfig} from './c2b2-run-utils.mjs';

const args=process.argv.slice(2);
if(args.length!==4||args[0]!=='--root'||args[2]!=='--segment'||!process.send)throw Error('FIXED_IPC_WORKER_ONLY');
const root=args[1],segmentId=args[3],marker=await assertIsolatedRun(root);
const config=validateConfig(JSON.parse(readFileSync(join(root,'config.json'),'utf8'))),start=performance.now();
let workload,stop=false,interrupt=false,interruptReady=false,activeOperation='recover',sampleTimer,lastCpu=process.cpuUsage(),lastSample=performance.now(),measurementStart=null;
const lag=monitorEventLoopDelay({resolution:20});lag.enable();
const send=message=>{if(process.connected)process.send({...message,pid:process.pid,segmentId,elapsedMs:performance.now()-start,measurementElapsedMs:measurementStart===null?null:performance.now()-measurementStart,utc:new Date().toISOString()});};
process.on('message',message=>{if(message?.type==='stop')stop=true;if(message?.type==='prepare-interruption')interrupt=true;});
process.on('disconnect',()=>{stop=true;});
function sample(){const now=performance.now(),cpu=process.cpuUsage();send({type:'sample',...process.memoryUsage(),cpuOneCoreRatio:((cpu.user-lastCpu.user)+(cpu.system-lastCpu.system))/1000/(now-lastSample),eventLoopP95Ms:lag.percentile(95)/1e6,eventLoopMaxMs:lag.max/1e6,activeOperation});lastCpu=cpu;lastSample=now;lag.reset();}
try{
  sampleTimer=setInterval(sample,config.sampleMs);
  workload=await createWorkload({root,runId:marker.runId});
  const recovery=await workload.recover();activeOperation='warmup';const warmupStart=performance.now();
  const warmup=await workload.warmup({shouldStop:()=>stop||existsSync(join(root,'STOP'))}),initial=await workload.checkpoint();
  let cycle=initial.lastCycle??0;activeOperation='idle';
  if(warmup.interrupted||stop||existsSync(join(root,'STOP'))){stop=true;send({type:'warmup-stopped',warmup,checkpoint:initial});}
  else{measurementStart=performance.now();send({type:'ready',recovery,warmup:{...warmup,elapsedMs:performance.now()-warmupStart},checkpoint:initial});}
  while(!stop&&!existsSync(join(root,'STOP'))){
    if(interrupt&&!interruptReady){activeOperation='prepare-interruption';const pending=await workload.prepareInterrupted(cycle+1);interruptReady=true;send({type:'interruption-ready',pending});activeOperation='await-planned-kill';}
    if(interruptReady){await delay(100);continue;}
    const tick=performance.now();activeOperation='cycle';const result=await workload.cycle(cycle+1);cycle++;
    activeOperation='checkpoint';const checkpoint=await workload.checkpoint();
    send({type:'cycle',index:cycle,durationMs:performance.now()-tick,result,checkpoint});activeOperation='idle';
    const remaining=config.intervalMs-(performance.now()-tick),until=performance.now()+Math.max(0,remaining);
    while(!stop&&!interrupt&&performance.now()<until)await delay(Math.min(100,until-performance.now()));
  }
  activeOperation='final-checkpoint';const checkpoint=await workload.checkpoint();await workload.close();workload=null;
  sample();send({type:'stopped',checkpoint});
}catch(error){send({type:'failure',operation:activeOperation,error:String(error.stack??error)});process.exitCode=1;}
finally{clearInterval(sampleTimer);lag.disable();if(workload)try{await workload.close();}catch(error){send({type:'failure',operation:'close',error:String(error.stack??error)});process.exitCode=1;}if(process.connected)process.disconnect();}
