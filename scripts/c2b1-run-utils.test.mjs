import test from 'node:test';
import assert from 'node:assert/strict';
import {validateConfig,evaluateContinuity,memoryTrend,EIGHT_HOURS_MS} from './c2b1-run-utils.mjs';
test('short rehearsals cannot be configured or summed into an eight-hour acceptance',()=>{
  assert.throws(()=>validateConfig({mode:'endurance',durationSeconds:180}),/INVALID_DURATION/);
  assert.throws(()=>validateConfig({durationSeconds:28800}),/INVALID_DURATION/);
  assert.throws(()=>validateConfig({intervalMs:0}),/INVALID_INTERVAL/);
  assert.throws(()=>validateConfig({mode:'endurance',durationSeconds:28800,interruptAtCycle:2}),/INVALID_INTERRUPT/);
  const result=evaluateContinuity(Array.from({length:8},()=>({durationMs:EIGHT_HOURS_MS/8})),{passed:true,mode:'endurance'});
  assert.equal(result.totalWorkerSegmentMs,EIGHT_HOURS_MS);assert.equal(result.backendEightHoursPassed,false);assert.equal(result.dualClientEightHoursPassed,false);
});
test('only one completed eight-hour backend segment with stable measured memory qualifies',()=>{
  const segment={durationMs:EIGHT_HOURS_MS,memoryTrend:{sufficientWindow:true,growth:0.1}};
  assert.equal(evaluateContinuity([segment],{passed:true,mode:'endurance'}).backendEightHoursPassed,true);
  assert.equal(evaluateContinuity([segment],{passed:false,mode:'endurance'}).backendEightHoursPassed,false);
  assert.equal(evaluateContinuity([{...segment,memoryTrend:{sufficientWindow:true,growth:0.21}}],{passed:true,mode:'endurance'}).backendEightHoursPassed,false);
  assert.equal(evaluateContinuity([segment],{passed:true,mode:'prepare'}).backendEightHoursPassed,false);
});
test('memory baseline excludes warmup and short segments cannot claim trend acceptance',()=>{
  const config=validateConfig();assert.equal(memoryTrend([{elapsedMs:10000,rss:100}],config).sufficientWindow,false);
  const result=memoryTrend([{elapsedMs:0,rss:9999},...Array.from({length:121},(_,i)=>({elapsedMs:60000+i*1000,rss:i<60?100:110}))],config);
  assert.equal(result.baselineBytes,100);assert.equal(result.tailBytes,110);assert.equal(result.growth,.1);
});
