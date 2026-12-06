import test from 'node:test';
import assert from 'node:assert/strict';
import {validateConfig,memoryTrend,validatePreflight,evaluateContinuity,EIGHT_HOURS_MS} from './c2b2-run-utils.mjs';
const config=validateConfig({durationSeconds:720,intervalMs:60000});
const measurements=()=>Array.from({length:361},(_,i)=>({elapsedMs:45000+i*2000,measurementElapsedMs:i*2000,rss:i<180?100:110}));
test('prewarm samples never enter fixed post-ready memory windows',()=>{
  const trend=memoryTrend([{elapsedMs:60000,measurementElapsedMs:null,rss:9999},...measurements()],config);
  assert(trend.sufficientWindow);assert.equal(trend.baselineBytes,100);assert.equal(trend.tailBytes,110);assert.equal(trend.growth,.1);assert(trend.baselineQuality.samples>=135);
});
test('short or sparse/gapped data cannot claim a sufficient stable memory window',()=>{
  assert.equal(memoryTrend(measurements().slice(0,300),config).sufficientWindow,false);
  assert.equal(memoryTrend(measurements().filter((_,i)=>i%2===0),config).sufficientWindow,false);
  assert.equal(memoryTrend(measurements().filter((_,i)=>i<90||i>95),config).sufficientWindow,false);
});
test('endurance requires actual one-segment eight hours and passing measured memory',()=>{
  const segment={durationMs:EIGHT_HOURS_MS,memoryTrend:{sufficientWindow:true,growth:.1}};
  assert.equal(evaluateContinuity([segment],{passed:true,mode:'endurance'}).backendEightHoursPassed,true);
  for(const segments of [[{...segment,durationMs:EIGHT_HOURS_MS-1}],[{...segment,memoryTrend:{sufficientWindow:true,growth:.21}}],[segment,segment]])assert.equal(evaluateContinuity(segments,{passed:true,mode:'endurance'}).backendEightHoursPassed,false);
  assert.equal(evaluateContinuity([segment],{passed:true,mode:'endurance'}).dualClientEightHoursPassed,false);
});
test('formal run cannot bypass low-frequency preflight or use a faster interval',()=>{
  assert.throws(()=>validateConfig({mode:'endurance',intervalMs:3000}),/FIXED_INTERVAL/);
  assert.throws(()=>validateConfig({mode:'endurance',durationSeconds:720}),/INVALID_DURATION/);
  const preflight={passed:true,mode:'prepare',config:{intervalMs:60000},activeDurationMs:720000,sourceAggregateSha256:'frozen',segments:[{warmup:{cycles:20}}],preflightMemoryPassed:true};
  assert(validatePreflight(preflight,'frozen'));
  for(const changed of [{sourceAggregateSha256:'changed'},{activeDurationMs:719999},{preflightMemoryPassed:false},{segments:[{},{}]},{passed:false}])assert.throws(()=>validatePreflight({...preflight,...changed},'frozen'),/PREFLIGHT_REQUIRED/);
});
