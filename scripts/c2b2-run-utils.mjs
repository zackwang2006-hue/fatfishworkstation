/** Evidence and bounded configuration for the headless B1 rehearsal. */
import {appendFileSync,openSync,closeSync,fsyncSync,writeFileSync,renameSync,readdirSync,lstatSync,readFileSync,mkdirSync,copyFileSync} from 'node:fs';
import {join,relative,dirname} from 'node:path';
import {createHash} from 'node:crypto';

export const EIGHT_HOURS_MS=8*60*60*1000;
export function validateConfig(input={}) {
  const mode=input.mode??'prepare',durationSeconds=input.durationSeconds??(mode==='endurance'?28800:180),intervalMs=input.intervalMs??(mode==='endurance'?60000:3000);
  if(!['prepare','endurance'].includes(mode))throw Error('UNKNOWN_MODE');
  if(!Number.isInteger(durationSeconds)||durationSeconds<(mode==='endurance'?28800:30)||durationSeconds>(mode==='endurance'?28800:1200))throw Error('INVALID_DURATION');
  if(!Number.isInteger(intervalMs)||intervalMs<1000||intervalMs>60000)throw Error('INVALID_INTERVAL');
  if(mode==='endurance'&&intervalMs!==60000)throw Error('ENDURANCE_FIXED_INTERVAL_REQUIRED');
  if(input.interruptAtCycle!=null&&(!Number.isInteger(input.interruptAtCycle)||input.interruptAtCycle<1||mode!=='prepare'))throw Error('INVALID_INTERRUPT');
  return {mode,durationSeconds,intervalMs,interruptAtCycle:input.interruptAtCycle??null,preflightRoot:input.preflightRoot??null,sampleMs:2000,windowAuditMs:20000,heartbeatTimeoutMs:45000,operationTimeoutMs:30000,warmupTimeoutMs:600000,workerRssLimitBytes:384*1024**2,supervisorRssLimitBytes:256*1024**2,diskLimitBytes:256*1024**2,cpuOneCoreRatioLimit:0.5,cpuConsecutiveLimitSamples:5,memoryWarmupMs:60000,memoryBaselineWindowMs:300000,memoryGrowthTarget:0.2};
}
export function writeJson(path,value) {
  const temp=path+'.tmp';writeFileSync(temp,JSON.stringify(value,null,2)+'\n');
  const fd=openSync(temp,'r+');try{fsyncSync(fd);}finally{closeSync(fd);}renameSync(temp,path);
}
export function appendJson(path,value) {
  appendFileSync(path,JSON.stringify(value)+'\n');const fd=openSync(path,'r+');try{fsyncSync(fd);}finally{closeSync(fd);}
}
export function treeBytes(root) {
  let bytes=0,files=0;for(const item of readdirSync(root,{withFileTypes:true})){
    const path=join(root,item.name);let stat;try{stat=lstatSync(path);}catch(error){if(error.code==='ENOENT')continue;throw error;}if(stat.isSymbolicLink())throw Error('EVIDENCE_SYMLINK');
    if(stat.isDirectory()){const sub=treeBytes(path);bytes+=sub.bytes;files+=sub.files;}else{bytes+=stat.size;files++;}
  }return {bytes,files};
}
export function sourceManifest(repo) {
  const hashes={};const walk=directory=>{for(const item of readdirSync(directory,{withFileTypes:true})){
    if(item.name.startsWith('.')||item.name.includes('.local.')||['evidence','node_modules','data','dist','build','__pycache__','model-secrets','codex-auth','secrets'].includes(item.name))continue;
    const path=join(directory,item.name);if(item.isDirectory())walk(path);else if(/\.(mjs|json|py|ps1)$/.test(item.name))hashes[relative(repo,path).replaceAll('\\','/')]=createHash('sha256').update(readFileSync(path)).digest('hex');
  }};for(const part of ['scripts','foundation','ops','apps/windows'])walk(join(repo,part));
  const sorted=Object.fromEntries(Object.entries(hashes).sort(([a],[b])=>a.localeCompare(b)));
  return {files:sorted,aggregateSha256:createHash('sha256').update(JSON.stringify(sorted)).digest('hex')};
}
export function percentile(values,p){if(!values.length)return null;const sorted=[...values].sort((a,b)=>a-b);return sorted[Math.ceil(sorted.length*p)-1];}
export function archiveSources(repo,root,manifest){for(const [name,sha] of Object.entries(manifest.files)){const target=join(root,'frozen-source',name);mkdirSync(dirname(target),{recursive:true});copyFileSync(join(repo,name),target);if(createHash('sha256').update(readFileSync(target)).digest('hex')!==sha)throw Error('SOURCE_ARCHIVE_MISMATCH:'+name);}}
export function memoryTrend(samples,config) {
  const usable=samples.filter(s=>Number.isFinite(s.measurementElapsedMs)).map(s=>({...s,elapsedMs:s.measurementElapsedMs})).filter(s=>s.elapsedMs>=config.memoryWarmupMs),baseline=usable.filter(s=>s.elapsedMs<config.memoryWarmupMs+config.memoryBaselineWindowMs);
  const end=usable.at(-1)?.elapsedMs??0,tail=usable.filter(s=>s.elapsedMs>=end-config.memoryBaselineWindowMs);
  const quality=xs=>({samples:xs.length,spanMs:xs.length?xs.at(-1).elapsedMs-xs[0].elapsedMs:0,maxGapMs:Math.max(0,...xs.slice(1).map((x,i)=>x.elapsedMs-xs[i].elapsedMs))});
  const baselineQuality=quality(baseline),tailQuality=quality(tail);
  const adequate=q=>q.samples>=config.memoryBaselineWindowMs/config.sampleMs*.9&&q.spanMs>=config.memoryBaselineWindowMs-config.sampleMs*3&&q.maxGapMs<=config.sampleMs*3;
  if(end<config.memoryWarmupMs+2*config.memoryBaselineWindowMs||!adequate(baselineQuality)||!adequate(tailQuality))return {sufficientWindow:false,baselineBytes:null,tailBytes:null,growth:null,baselineQuality,tailQuality};
  const median=xs=>percentile(xs.map(s=>s.rss),0.5),base=median(baseline),last=median(tail);
  return {sufficientWindow:true,baselineBytes:base,tailBytes:last,growth:(last-base)/base,baselineQuality,tailQuality};
}
export function validatePreflight(result,aggregate){
  if(!result?.passed||result.mode!=='prepare'||result.config?.intervalMs!==60000||result.activeDurationMs<720000||result.sourceAggregateSha256!==aggregate||result.segments?.length!==1||!result.preflightMemoryPassed||!result.segments[0].warmup)throw Error('B2_LOW_FREQUENCY_PREFLIGHT_REQUIRED');
  return true;
}
export function evaluateContinuity(segments,{passed,mode,memoryGrowthTarget=0.2}) {
  const durations=segments.map(s=>s.durationMs),longest=Math.max(0,...durations);
  return {longestWorkerSegmentMs:longest,totalWorkerSegmentMs:durations.reduce((a,b)=>a+b,0),backendEightHoursPassed:Boolean(passed&&mode==='endurance'&&segments.length===1&&longest>=EIGHT_HOURS_MS&&segments[0].memoryTrend?.sufficientWindow&&segments[0].memoryTrend.growth<=memoryGrowthTarget),dualClientEightHoursPassed:false};
}
