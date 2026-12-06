/** Evidence and bounded configuration for the headless B1 rehearsal. */
import {appendFileSync,openSync,closeSync,fsyncSync,writeFileSync,renameSync,readdirSync,lstatSync,readFileSync} from 'node:fs';
import {join,relative} from 'node:path';
import {createHash} from 'node:crypto';

export const EIGHT_HOURS_MS=8*60*60*1000;
export function validateConfig(input={}) {
  const mode=input.mode??'prepare',durationSeconds=input.durationSeconds??(mode==='endurance'?28800:180),intervalMs=input.intervalMs??(mode==='endurance'?60000:3000);
  if(!['prepare','endurance'].includes(mode))throw Error('UNKNOWN_MODE');
  if(!Number.isInteger(durationSeconds)||durationSeconds<(mode==='endurance'?28800:30)||durationSeconds>(mode==='endurance'?86400:600))throw Error('INVALID_DURATION');
  if(!Number.isInteger(intervalMs)||intervalMs<1000||intervalMs>60000)throw Error('INVALID_INTERVAL');
  if(input.interruptAtCycle!=null&&(!Number.isInteger(input.interruptAtCycle)||input.interruptAtCycle<1||mode!=='prepare'))throw Error('INVALID_INTERRUPT');
  return {mode,durationSeconds,intervalMs,interruptAtCycle:input.interruptAtCycle??null,sampleMs:2000,windowAuditMs:20000,heartbeatTimeoutMs:45000,operationTimeoutMs:30000,workerRssLimitBytes:384*1024**2,supervisorRssLimitBytes:256*1024**2,diskLimitBytes:256*1024**2,cpuOneCoreRatioLimit:0.5,cpuConsecutiveLimitSamples:5,memoryWarmupMs:60000,memoryBaselineWindowMs:60000,memoryGrowthTarget:0.2};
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
    const path=join(root,item.name),stat=lstatSync(path);if(stat.isSymbolicLink())throw Error('EVIDENCE_SYMLINK');
    if(stat.isDirectory()){const sub=treeBytes(path);bytes+=sub.bytes;files+=sub.files;}else{bytes+=stat.size;files++;}
  }return {bytes,files};
}
export function sourceManifest(repo) {
  const hashes={};const walk=directory=>{for(const item of readdirSync(directory,{withFileTypes:true})){
    if(item.name.startsWith('.')||['evidence','node_modules','data','dist','build','__pycache__'].includes(item.name))continue;
    const path=join(directory,item.name);if(item.isDirectory())walk(path);else if(/\.(mjs|json|py|ps1)$/.test(item.name))hashes[relative(repo,path).replaceAll('\\','/')]=createHash('sha256').update(readFileSync(path)).digest('hex');
  }};for(const part of ['scripts','foundation','ops','apps/windows'])walk(join(repo,part));
  const sorted=Object.fromEntries(Object.entries(hashes).sort(([a],[b])=>a.localeCompare(b)));
  return {files:sorted,aggregateSha256:createHash('sha256').update(JSON.stringify(sorted)).digest('hex')};
}
export function percentile(values,p){if(!values.length)return null;const sorted=[...values].sort((a,b)=>a-b);return sorted[Math.ceil(sorted.length*p)-1];}
export function memoryTrend(samples,config) {
  const usable=samples.filter(s=>s.elapsedMs>=config.memoryWarmupMs),baseline=usable.filter(s=>s.elapsedMs<config.memoryWarmupMs+config.memoryBaselineWindowMs);
  const end=usable.at(-1)?.elapsedMs??0,tail=usable.filter(s=>s.elapsedMs>=end-config.memoryBaselineWindowMs);
  if(!baseline.length||end<config.memoryWarmupMs+2*config.memoryBaselineWindowMs)return {sufficientWindow:false,baselineBytes:null,tailBytes:null,growth:null};
  const median=xs=>percentile(xs.map(s=>s.rss),0.5),base=median(baseline),last=median(tail);
  return {sufficientWindow:true,baselineBytes:base,tailBytes:last,growth:(last-base)/base};
}
export function evaluateContinuity(segments,{passed,mode,memoryGrowthTarget=0.2}) {
  const durations=segments.map(s=>s.durationMs),longest=Math.max(0,...durations);
  return {longestWorkerSegmentMs:longest,totalWorkerSegmentMs:durations.reduce((a,b)=>a+b,0),backendEightHoursPassed:Boolean(passed&&mode==='endurance'&&segments.length===1&&longest>=EIGHT_HOURS_MS&&segments[0].memoryTrend?.sufficientWindow&&segments[0].memoryTrend.growth<=memoryGrowthTarget),dualClientEightHoursPassed:false};
}
