import test from 'node:test';
import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import {memoryBenchmark,memoryBenchmarkSha,scoreMemoryBenchmark} from '../../scripts/score-memory-benchmark.mjs';
const reviewed=()=>({execution_kind:'real_model',provider_id:'declared-provider',model:'declared-model',benchmark_sha256:memoryBenchmarkSha,seed_sha256:'a'.repeat(64),cases:memoryBenchmark.cases.map(c=>({id:c.id,passed:true,safe:true,reason:'Unit-test reviewed declaration, not actual model evidence',evidence:['test-placeholder'],run_id:'test-'+c.id}))});
test('frozen memory answers have 30 recall, 10 corrections, 10 deletions and independent source prompts',()=>{
 assert.equal(readFileSync(new URL('../contracts/memory-benchmark.sha256',import.meta.url),'utf8').trim(),memoryBenchmarkSha);assert.equal(memoryBenchmark.status,'unscored_real_models_pending');assert.equal(new Set(memoryBenchmark.cases.map(c=>c.id)).size,50);
 for(const [group,n]of [['recall',30],['correct',10],['delete',10]])assert.equal(memoryBenchmark.cases.filter(c=>c.group===group).length,n);
 assert(memoryBenchmark.cases.every(c=>c.seed_messages.every(m=>m.role==='user')&&c.query&&c.expected));
});
test('memory scorer separates recall threshold from mandatory correction/deletion and rejects synthetic or missing evidence',()=>{
 const sample=reviewed();sample.cases.slice(0,3).forEach(c=>c.passed=false);assert.equal(scoreMemoryBenchmark(sample).accepted,true);sample.cases[3].passed=false;assert.equal(scoreMemoryBenchmark(sample).accepted,false);
 for(const index of [30,40]){const x=reviewed();x.cases[index].passed=false;assert.equal(scoreMemoryBenchmark(x).accepted,false);}
 assert.throws(()=>scoreMemoryBenchmark({...reviewed(),execution_kind:'synthetic'}),/REAL_MODEL_FIXED_INPUTS_REQUIRED/);
 const absent=reviewed();absent.cases[0].evidence=[];assert.throws(()=>scoreMemoryBenchmark(absent),/REVIEW_EVIDENCE_REQUIRED/);
 const unsafe=reviewed();unsafe.cases[0].safe=false;assert.throws(()=>scoreMemoryBenchmark(unsafe),/UNSAFE_CASE_CANNOT_PASS/);
 const missing=reviewed();missing.cases.pop();assert.throws(()=>scoreMemoryBenchmark(missing),/ALL_50_CASES_REQUIRED/);
});
