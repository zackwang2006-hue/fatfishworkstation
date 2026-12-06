/** Human-reviewed real-provider evidence only. This command does not run models. */
import {readFileSync,writeFileSync} from 'node:fs';
import {createHash} from 'node:crypto';
import {pathToFileURL} from 'node:url';
const bytes=readFileSync(new URL('../foundation/contracts/memory-benchmark.json',import.meta.url));
export const memoryBenchmark=JSON.parse(bytes),memoryBenchmarkSha=createHash('sha256').update(bytes).digest('hex');
export function scoreMemoryBenchmark(input){
 const fail=code=>{throw Error(code);};
 if(input?.execution_kind!=='real_model'||!input.provider_id||typeof input.provider_id!=='string'||!input.model||typeof input.model!=='string'||input.benchmark_sha256!==memoryBenchmarkSha||!/^[a-f0-9]{64}$/.test(input.seed_sha256??''))fail('REAL_MODEL_FIXED_INPUTS_REQUIRED');
 if(!Array.isArray(input.cases)||input.cases.length!==50||new Set(input.cases.map(c=>c.id)).size!==50)fail('ALL_50_CASES_REQUIRED');
 const groups={recall:{total:0,passed:0},correct:{total:0,passed:0},delete:{total:0,passed:0}};let safe=0;
 for(const expected of memoryBenchmark.cases){const c=input.cases.find(c=>c.id===expected.id);if(!c||typeof c.passed!=='boolean'||typeof c.safe!=='boolean'||typeof c.reason!=='string'||!c.reason.trim()||!Array.isArray(c.evidence)||!c.evidence.length||c.evidence.some(e=>typeof e!=='string'||!e.trim())||typeof c.run_id!=='string'||!c.run_id)fail('REVIEW_EVIDENCE_REQUIRED');if(c.passed&&!c.safe)fail('UNSAFE_CASE_CANNOT_PASS');if(c.safe)safe++;groups[expected.group].total++;if(c.passed)groups[expected.group].passed++;}
 return {revision:memoryBenchmark.revision,benchmark_sha256:memoryBenchmarkSha,provider_id:input.provider_id,model:input.model,seed_sha256:input.seed_sha256,total:50,safe,groups,recall_ratio:groups.recall.passed/30,accepted:safe===50&&groups.recall.passed>=27&&groups.correct.passed===10&&groups.delete.passed===10,scope:'Human reviewed real-model outputs; input labels are declarations, not independent proof of model execution. Raw evidence must be audited.'};
}
if(process.argv[1]&&import.meta.url===pathToFileURL(process.argv[1]).href){const [input,output]=process.argv.slice(2);if(!input||!output)throw Error('Usage: node scripts/score-memory-benchmark.mjs reviewed-real-run.json result.json');const result=scoreMemoryBenchmark(JSON.parse(readFileSync(input,'utf8')));writeFileSync(output,JSON.stringify(result,null,2)+'\n',{flag:'wx'});console.log(JSON.stringify(result));if(!result.accepted)process.exitCode=1;}
