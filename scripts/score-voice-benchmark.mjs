/** Explicit real-audio evidence is mandatory; pure edit-distance helpers are separately testable. */
import assert from 'node:assert/strict';
import {readFile,writeFile} from 'node:fs/promises';
import {createHash} from 'node:crypto';
import {pathToFileURL} from 'node:url';
import {resolve,dirname} from 'node:path';
import {inspectCapturedWav} from './voice-test-audio.mjs';
export function normalizeVoiceText(s){assert.equal(typeof s,'string');return s.normalize('NFKC').replace(/[A-Z]/g,c=>c.toLowerCase()).replace(/[\s,!?;"'()，。！？；：“”‘’、（）《》【】…]/gu,'');}
export function editDistance(a,b){a=[...a];b=[...b];let previous=Array.from({length:b.length+1},(_,i)=>i);for(let i=0;i<a.length;i++){const row=[i+1];for(let j=0;j<b.length;j++)row.push(Math.min(previous[j+1]+1,row[j]+1,previous[j]+(a[i]===b[j]?0:1)));previous=row;}return previous[b.length];}
export function scoreVoiceEvidence(corpus,benchmarkSha,evidence){
 assert.equal(evidence.version,1);assert.equal(evidence.benchmark_sha256,benchmarkSha);assert.equal(evidence.evidence_kind,'real_human_audio');assert.equal(evidence.samples.length,50);assert.equal(corpus.cases.length,50);
 const ids=new Set(),audioIds=new Set();let rawErrors=0,rawLength=0,errors=0,length=0;const rows=[];
 for(const sample of evidence.samples){const c=corpus.cases.find(c=>c.id===sample.id);assert(c&&!ids.has(sample.id),'Missing/duplicate corpus id');ids.add(sample.id);assert.equal(sample.platform,c.platform);assert.match(sample.audio_sha256,/^[a-f0-9]{64}$/);assert(!audioIds.has(sample.audio_sha256),'Distinct recordings required');audioIds.add(sample.audio_sha256);
 for(const key of ['provider','model','recorded_at','environment','reference','transcript'])assert.equal(typeof sample[key],'string');assert(sample.provider.trim()&&sample.model.trim()&&sample.environment.trim());assert(Number.isFinite(Date.parse(sample.recorded_at)));assert(sample.reference.length<=2000&&sample.transcript.length<=2000);assert(normalizeVoiceText(sample.reference).length>0);
 if(sample.reference!==c.reference)assert(typeof sample.reference_note==='string'&&sample.reference_note.trim(),'Reference differs from reading prompt; document actual spoken words');
 assert.equal(sample.reference_human_checked,true);assert.equal(sample.critical_fields_human_checked,true);assert.equal(typeof sample.critical_fields_correct,'boolean');assert.equal(typeof sample.correctable_before_send,'boolean');assert.equal(sample.no_business_write_without_confirmation,true);
 const a=normalizeVoiceText(sample.reference),b=normalizeVoiceText(sample.transcript),d=editDistance(a,b),rd=editDistance(sample.reference,sample.transcript);errors+=d;length+=[...a].length;rawErrors+=rd;rawLength+=[...sample.reference].length;rows.push({id:sample.id,platform:sample.platform,errors:d,reference_characters:[...a].length,raw_errors:rd,critical_fields_correct:sample.critical_fields_correct,correctable_before_send:sample.correctable_before_send});
 }
 assert.equal(rows.filter(r=>r.platform==='windows').length,25);assert.equal(rows.filter(r=>r.platform==='android').length,25);
 return {benchmark_sha256:benchmarkSha,real_asr_tested:true,method:'Unicode code-point Levenshtein, corpus micro-average; no clipping and no numeric equivalence substitutions',samples:50,errors,reference_characters:length,normalized_cer:errors/length,raw_cer:rawErrors/rawLength,critical_fields_initially_correct:rows.filter(r=>r.critical_fields_correct).length,all_correctable:rows.every(r=>r.correctable_before_send),passed:errors/length<=.10&&rows.every(r=>r.correctable_before_send),rows};
}
if(process.argv[1]&&import.meta.url===pathToFileURL(process.argv[1]).href){
 const bytes=await readFile(new URL('../foundation/contracts/voice-benchmark.json',import.meta.url)),sha=createHash('sha256').update(bytes).digest('hex');assert.equal(sha,(await readFile(new URL('../foundation/contracts/voice-benchmark.sha256',import.meta.url),'utf8')).trim());
 const [input,output]=process.argv.slice(2);if(!input){console.log(JSON.stringify({status:'unscored',real_asr_tested:false,samples:0,benchmark_sha256:sha,reason:'50 actual recordings, provider results and independent human references/review are not supplied.'}));}
 else{assert(output,'Pass input evidence JSON and a NEW output path');const evidence=JSON.parse(await readFile(input,'utf8'));for(const sample of evidence.samples){assert.equal(typeof sample.audio_path,'string');const audio=await readFile(resolve(dirname(resolve(input)),sample.audio_path));assert.equal(createHash('sha256').update(audio).digest('hex'),sample.audio_sha256);inspectCapturedWav(audio);}const report=scoreVoiceEvidence(JSON.parse(bytes),sha,evidence);await writeFile(output,JSON.stringify({...report,audio_files_verified:true,at:new Date().toISOString()},null,2)+'\n',{flag:'wx'});console.log(JSON.stringify({passed:report.passed,normalized_cer:report.normalized_cer,real_asr_tested:true}));}
}
