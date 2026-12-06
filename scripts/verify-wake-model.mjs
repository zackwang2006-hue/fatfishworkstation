import assert from 'node:assert/strict';
import {createRequire} from 'node:module';
import {readFile,writeFile,mkdir,readdir} from 'node:fs/promises';
import {join,resolve} from 'node:path';
import {createHash} from 'node:crypto';
import {cpus} from 'node:os';
import {setTimeout as delay} from 'node:timers/promises';
import {createWakeEngine} from '../apps/windows/wake-engine.mjs';
const root=resolve('apps/windows'),require=createRequire(join(root,'package.json')),sherpa=require('sherpa-onnx-node'),directory=join(root,'assets/wake'),output=join(root,'evidence/0.7.0-alpha.2');await mkdir(output,{recursive:true});
const hashes={};for(const name of await readdir(directory))hashes[name]=createHash('sha256').update(await readFile(join(directory,name))).digest('hex');
function detect(wave){const e=createWakeEngine(directory),data=new Float32Array(wave.samples.length+32000);data.set(wave.samples,16000);let hits=0;for(let i=0;i<data.length;i+=1600)if(e.accept(data.slice(i,i+1600)))hits++;return hits;}
const start=performance.now(),engine=createWakeEngine(directory),loadMs=performance.now()-start;
const cpu=process.cpuUsage(),began=performance.now();let peak=process.memoryUsage().rss,quietHits=0;
// Pace sixty seconds of silence like the microphone. This is not a two-hour background or real-mic test.
for(let i=0;i<600;i++){if(engine.accept(new Float32Array(1600)))quietHits++;peak=Math.max(peak,process.memoryUsage().rss);const target=began+(i+1)*100;if(target>performance.now())await delay(target-performance.now());}
assert.equal(quietHits,0);const usage=process.cpuUsage(cpu),wall=performance.now()-began;
const positive=sherpa.readWave(resolve('research/wake/hello-whale.wav'));assert.equal(positive.sampleRate,16000);const positiveHits=detect(positive);assert.equal(positiveHits,1);
const negatives=[];for(let i=0;i<7;i++){const path=resolve('research/wake/sherpa-onnx-kws-zipformer-wenetspeech-3.3M-2024-01-01/test_wavs/'+i+'.wav'),wave=sherpa.readWave(path);const hits=detect(wave);negatives.push({name:i+'.wav',sha256:createHash('sha256').update(await readFile(path)).digest('hex'),hits});assert.equal(hits,0);}
const report={passed:true,version:'0.7.0-alpha.2',at:new Date().toISOString(),model_hashes:hashes,runtime:{sherpa:sherpa.version,git:sherpa.gitSha1,onnxruntime:sherpa.onnxruntimeVersion},load_ms:loadMs,positive:{kind:'Windows SAPI synthesized speech; not human',phrase:'你好鲸鲸',hits:positiveHits,sha256:createHash('sha256').update(await readFile(resolve('research/wake/hello-whale.wav'))).digest('hex')},negative_upstream_speech:negatives,paced_silence:{seconds:60,hits:quietHits,wall_ms:wall,cpu_user_ms:usage.user/1000,cpu_system_ms:usage.system/1000,one_core_cpu_percent:(usage.user+usage.system)/10/wall,peak_process_rss_bytes:peak,cpu_model:cpus()[0].model},real_microphone_tested:false,two_hour_background_tested:false,limits:'Node process including module and probe overhead; not Electron battery or eight-hour resource acceptance'};
await writeFile(join(output,'wake-model.json'),JSON.stringify(report,null,2));console.log(JSON.stringify(report));
