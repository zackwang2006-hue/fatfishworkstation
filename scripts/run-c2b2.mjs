/** Bounded, Node-only rehearsal supervisor. This never starts native UI. */
import {existsSync,readFileSync,openSync,closeSync,unlinkSync,appendFileSync} from 'node:fs';
import {join} from 'node:path';
import {fileURLToPath} from 'node:url';
import {randomUUID} from 'node:crypto';
import {performance} from 'node:perf_hooks';
import {setTimeout as delay} from 'node:timers/promises';
import {PROJECT_ROOT,createIsolatedRun,assertIsolatedRun,spawnHeadlessWorker,auditEnvironment,verifyA7Preflight} from './c2b2-guard.mjs';
import {validateConfig,writeJson,appendJson,treeBytes,sourceManifest,archiveSources,percentile,memoryTrend,evaluateContinuity,validatePreflight} from './c2b2-run-utils.mjs';

export function parseArgs(args){
  const options={};for(let n=0;n<args.length;n+=2){const flag=args[n],value=args[n+1];if(value===undefined)throw Error('MISSING_ARGUMENT');
    const key={'--mode':'mode','--duration-seconds':'durationSeconds','--interval-ms':'intervalMs','--interrupt-at-cycle':'interruptAtCycle','--resume':'resume','--preflight':'preflightRoot'}[flag];
    if(!key||key in options)throw Error('UNKNOWN_OR_DUPLICATE_ARGUMENT');options[key]=['mode','resume','preflightRoot'].includes(key)?value:Number(value);
  }return options;
}

export async function run(options={}){
  let identity,config;const manifest=sourceManifest(PROJECT_ROOT);
  if(options.resume){
    if(Object.keys(options).length!==1)throw Error('RESUME_CONFIG_IMMUTABLE');const marker=assertIsolatedRun(options.resume);identity={root:options.resume,runId:marker.runId};
    config=validateConfig(JSON.parse(readFileSync(join(identity.root,'config.json'),'utf8')));
    if(JSON.parse(readFileSync(join(identity.root,'source-manifest.json'),'utf8')).aggregateSha256!==manifest.aggregateSha256)throw Error('SOURCE_CHANGED_SINCE_RUN');
    if(existsSync(join(identity.root,'STOP')))throw Error('STOP_FILE_PRESENT');
  }else{
    config=validateConfig(options);
    if(config.mode==='endurance'){assertIsolatedRun(config.preflightRoot);validatePreflight(JSON.parse(readFileSync(join(config.preflightRoot,'result.json'),'utf8')),manifest.aggregateSha256);}
    identity=createIsolatedRun();writeJson(join(identity.root,'config.json'),config);writeJson(join(identity.root,'source-manifest.json'),manifest);archiveSources(PROJECT_ROOT,identity.root,manifest);
  }
  const {root,runId}=identity,sessionId=randomUUID(),lock=join(root,'active.lock');
  if(existsSync(lock)){const old=JSON.parse(readFileSync(lock,'utf8'));let alive=true;try{process.kill(old.pid,0);}catch(error){if(error.code==='ESRCH')alive=false;else throw error;}if(alive)throw Error('RUN_ALREADY_ACTIVE');unlinkSync(lock);}
  const fd=openSync(lock,'wx');closeSync(fd);writeJson(lock,{pid:process.pid,sessionId,utc:new Date().toISOString()});
  const sessionStart=performance.now(),startedAtUtc=new Date().toISOString(),eventPath=join(root,'events.jsonl'),metricPath=join(root,'metrics.jsonl'),segments=[],audits=[],cycleTimes=[],errors=[];
  let child=null,current=null,lastMessage=performance.now(),stopRequested=false,stopReason=null,stoppingAt=null,plannedInterruptionDone=false,nextAudit=0,nextDisk=0,cpuHigh=0,workStarted=null,operationStarted=performance.now(),lastOperation=null,workerStopped=false,streamBytes=0,maxDiskBytes=0;
  const event=(type,body={})=>appendJson(eventPath,{type,sessionId,runId,utc:new Date().toISOString(),sessionElapsedMs:performance.now()-sessionStart,...body});
  function fail(reason){if(!errors.includes(reason)){errors.push(reason);event('failure',{reason});}stopRequested=true;stopReason='failed';}
  const signalStop=()=>{stopRequested=true;stopReason??='user-stop';};process.once('SIGINT',signalStop);process.once('SIGTERM',signalStop);
  async function inspectWindows(){
    const audit=await auditEnvironment({root,pids:[process.pid,...(child?[child.pid]:[])]});audits.push(audit);event('window-audit',audit);
    if(!audit.supported||!audit.noTargetVisibleWindow||!audit.noTargetForeground)throw Error('WINDOW_OBSERVATION_GATE_FAILED');
  }
  function spawnSegment(){
    current={id:randomUUID(),startMono:performance.now(),startedAtUtc:new Date().toISOString(),samples:[],cycles:0,interruptionRequested:false,interruptionPrepared:false,ended:false};
    child=spawnHeadlessWorker({root,args:['--root',root,'--segment',current.id]});const owned=child,segment=current;
    segment.pid=child.pid;workerStopped=false;stoppingAt=null;lastOperation=null;lastMessage=performance.now();cpuHigh=0;
    event('worker-start',{segmentId:segment.id,pid:child.pid});
    for(const [stream,tag] of [[child.stdout,'stdout'],[child.stderr,'stderr']])stream.on('data',chunk=>{streamBytes+=chunk.length;if(streamBytes>1024**2){fail('WORKER_LOG_LIMIT');return;}appendFileSync(join(root,`worker-${sessionId}.${tag}.log`),chunk);});
    child.on('message',message=>{
      if(message.segmentId!==segment.id||message.pid!==owned.pid){fail('IPC_IDENTITY_MISMATCH');return;}
      const now=performance.now(),gap=now-lastMessage;lastMessage=now;
      if(gap>config.heartbeatTimeoutMs)fail('WORKER_HEARTBEAT_GAP');
      if(message.type==='sample'){
        segment.samples.push(message);appendJson(metricPath,{sessionId,runId,...message,supervisorRss:process.memoryUsage().rss});
        if(message.rss>config.workerRssLimitBytes)fail('WORKER_RSS_LIMIT');
        cpuHigh=message.cpuOneCoreRatio>config.cpuOneCoreRatioLimit?cpuHigh+1:0;
        if(cpuHigh>=config.cpuConsecutiveLimitSamples)fail('WORKER_SUSTAINED_CPU_LIMIT');
        if(message.activeOperation!==lastOperation){lastOperation=message.activeOperation;operationStarted=now;}
        const operationLimit=lastOperation==='warmup'?config.warmupTimeoutMs:config.operationTimeoutMs;
        if(!['idle','await-planned-kill'].includes(lastOperation)&&now-operationStarted>operationLimit)fail('WORKER_OPERATION_TIMEOUT');
      }else{
        event('worker-'+message.type,message);
        if(message.type==='ready'){workStarted??=now;segment.readyMono=now;segment.readyAtUtc=message.utc;segment.recovery=message.recovery;segment.warmup=message.warmup;segment.initialCheckpoint=message.checkpoint;}
        if(message.type==='failure')fail('WORKER_FAILURE:'+message.operation);
        if(message.type==='cycle'){
          segment.cycles++;cycleTimes.push(message.durationMs);segment.lastCheckpoint=message.checkpoint;operationStarted=now;
          if(config.interruptAtCycle&&!plannedInterruptionDone&&message.index>=config.interruptAtCycle){plannedInterruptionDone=true;segment.interruptionRequested=true;owned.send({type:'prepare-interruption'});}
        }
        if(message.type==='interruption-ready'){
          if(!segment.interruptionRequested){fail('UNEXPECTED_INTERRUPTION');return;}
          segment.interruptionPrepared=true;segment.pendingEvidence=message.pending;event('planned-worker-kill',{segmentId:segment.id,pid:owned.pid});owned.kill('SIGKILL');
        }
        if(message.type==='stopped'){workerStopped=true;segment.lastCheckpoint=message.checkpoint;}
      }
    });
    child.on('error',error=>fail('WORKER_SPAWN:'+error.message));
    child.on('close',(code,signal)=>{
      segment.durationMs=segment.readyMono?performance.now()-segment.readyMono:0;segment.processLifetimeMs=performance.now()-segment.startMono;segment.endedAtUtc=new Date().toISOString();segment.exitCode=code;segment.signal=signal;segment.memoryTrend=memoryTrend(segment.samples,config);
      segment.maxRssBytes=Math.max(0,...segment.samples.map(x=>x.rss));segment.eventLoopP95Ms=percentile(segment.samples.map(x=>x.eventLoopP95Ms),.95);
      segment.maxSampleGapMs=Math.max(0,...segment.samples.slice(1).map((x,i)=>x.elapsedMs-segment.samples[i].elapsedMs));
      segment.ended=true;const {samples,startMono,readyMono,...saved}=segment;segments.push(saved);writeJson(join(root,`segments-${sessionId}.json`),segments);
      event('worker-exit',saved);child=null;
      if(!segment.interruptionPrepared&&(code!==0||!workerStopped))fail('UNEXPECTED_WORKER_EXIT');
    });
  }
  let preflight=null,result;
  try{
    event('session-start',{config,node:process.version,platform:process.platform,pid:process.pid,sourceAggregate:manifest.aggregateSha256});
    preflight=verifyA7Preflight();writeJson(join(root,`preflight-${sessionId}.json`),preflight);await inspectWindows();
    console.log(JSON.stringify({runId,root,sessionId,mode:config.mode,durationSeconds:config.durationSeconds,gui:false}));spawnSegment();
    let previousTick=performance.now(),previousWall=Date.now();
    while(true){
      const now=performance.now(),wall=Date.now(),elapsed=now-(workStarted??sessionStart);
      if(now-previousTick>config.heartbeatTimeoutMs||Math.abs((wall-previousWall)-(now-previousTick))>5000)fail('SUPERVISOR_GAP_OR_CLOCK_CHANGE');previousTick=now;previousWall=wall;
      if(existsSync(join(root,'STOP'))){stopRequested=true;stopReason??='stop-file';}
      if(workStarted!==null&&elapsed>=config.durationSeconds*1000){stopRequested=true;stopReason??='duration-reached';}
      if(workStarted===null&&now-sessionStart>config.warmupTimeoutMs)fail('INITIAL_READY_TIMEOUT');
      if(process.memoryUsage().rss>config.supervisorRssLimitBytes)fail('SUPERVISOR_RSS_LIMIT');
      if(child&&now-lastMessage>config.heartbeatTimeoutMs)fail('WORKER_HEARTBEAT_TIMEOUT');
      if(now>=nextDisk){const disk=treeBytes(root);maxDiskBytes=Math.max(maxDiskBytes,disk.bytes);event('disk-sample',disk);if(disk.bytes>config.diskLimitBytes)fail('DISK_LIMIT');nextDisk=now+10000;}
      if(now>=nextAudit){try{await inspectWindows();}catch(error){fail('WINDOW_AUDIT:'+error.message);}nextAudit=performance.now()+config.windowAuditMs;}
      if(stopRequested){
        if(!child)break;
        if(stoppingAt===null){stoppingAt=performance.now();if(child.connected)child.send({type:'stop'});event('stop-request',{reason:stopReason});}
        if(performance.now()-stoppingAt>10000){fail('GRACEFUL_STOP_TIMEOUT');child.kill('SIGKILL');}
      }else if(!child&&current?.ended){if(current.interruptionPrepared)spawnSegment();else{fail('EARLY_WORKER_EXIT');break;}}
      await delay(100);
    }
    if(config.interruptAtCycle&&(!segments.some(s=>s.interruptionPrepared)||segments.length<2||!segments.at(-1).recovery))fail('INTERRUPTION_RECOVERY_NOT_OBSERVED');
    if(stopReason==='duration-reached'&&!segments.some(s=>s.cycles>0))fail('NO_COMPLETED_CYCLES');
    if(sourceManifest(PROJECT_ROOT).aggregateSha256!==manifest.aggregateSha256)fail('SOURCE_CHANGED_DURING_RUN');
    await inspectWindows();
  }catch(error){fail(String(error.stack??error));}
  finally{
    if(child){const owned=child;owned.kill('SIGKILL');await Promise.race([new Promise(resolve=>owned.once('close',resolve)),delay(5000)]);if(child)fail('WORKER_CLEANUP_UNCONFIRMED');}
    let passed=errors.length===0&&stopReason==='duration-reached';
    if(config.mode==='endurance'&&passed&&!evaluateContinuity(segments,{passed,...config}).backendEightHoursPassed){fail('ENDURANCE_CONTINUITY_OR_MEMORY_GATE');passed=false;}
    const durationMs=performance.now()-sessionStart;
    result={phase:'0.8C2B2',runId,sessionId,root,mode:config.mode,passed,status:passed?'completed':errors.length?'failed':'stopped',startedAtUtc,endedAtUtc:new Date().toISOString(),durationMs,activeDurationMs:workStarted===null?0:performance.now()-workStarted,targetDurationMs:config.durationSeconds*1000,stopReason,errors,config,segments,cycles:segments.reduce((n,s)=>n+s.cycles,0),cycleP95Ms:percentile(cycleTimes,.95),cycleMaxMs:cycleTimes.length?Math.max(...cycleTimes):null,maxDiskBytes,windowAudits:audits.length,noObservedTargetWindows:audits.length>0&&audits.every(x=>x.noTargetVisibleWindow&&x.noTargetForeground),...evaluateContinuity(segments,{passed,...config}),preflightPassed:preflight?.passed??false,preflightMemoryPassed:passed&&segments.length===1&&segments[0].memoryTrend?.sufficientWindow===true&&segments[0].memoryTrend.growth<=config.memoryGrowthTarget,sourceAggregateSha256:manifest.aggregateSha256,externalServicesUsed:false,nativeClientsLaunched:false,remaining:['Windows isolated GUI not available','S23 and real services untested','Native dual-client eight-hour endurance pending'],evidenceLimitation:'Discrete window observations cannot prove absence of transient windows; execution is restricted to fixed Node/console workers. Shared/Windows storage modules are not native client UI.'};
    writeJson(join(root,`result-${sessionId}.json`),result);writeJson(join(root,'result.json'),result);event('session-end',{passed,status:result.status,durationMs});
    process.removeListener('SIGINT',signalStop);process.removeListener('SIGTERM',signalStop);if(existsSync(lock)&&JSON.parse(readFileSync(lock,'utf8')).sessionId===sessionId)unlinkSync(lock);
  }
  console.log(JSON.stringify({passed:result.passed,status:result.status,runId,root,durationMs:result.durationMs,cycles:result.cycles,errors:result.errors}));return result;
}
if(process.argv[1]===fileURLToPath(import.meta.url))run(parseArgs(process.argv.slice(2))).then(result=>{process.exitCode=result.passed?0:1;}).catch(error=>{console.error(error);process.exitCode=1;});
