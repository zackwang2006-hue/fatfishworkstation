/** Explicit offline log analysis; no sockets, serial, providers or audio playback. */
import {createHash} from 'node:crypto';
import {readFile,stat,mkdir,writeFile} from 'node:fs/promises';
import {resolve,join} from 'node:path';
import {pathToFileURL} from 'node:url';
import {parseCaptureLog,LIMITS} from '../H11-audio-host/capture-wav.mjs';

const fail=code=>{throw Object.assign(new Error(code),{code});};
const hash=b=>createHash('sha256').update(b).digest('hex');
const dbfs=amplitude=>amplitude===0?null:20*Math.log10(amplitude/32768);

function channelStats(pcm,channels,channel,first,count){
  let sum=0,sumSquares=0,min=32767,max=-32768,zeros=0,positiveRail=0,negativeRail=0;
  for(let i=first;i<first+count;i++){
    const s=pcm.readInt16LE((i*channels+channel)*2);
    sum+=s;sumSquares+=s*s;min=Math.min(min,s);max=Math.max(max,s);
    if(s===0)zeros++;if(s===32767)positiveRail++;if(s===-32768)negativeRail++;
  }
  const rms=Math.sqrt(sumSquares/count),mean=sum/count,peak=Math.max(Math.abs(min),Math.abs(max));
  return {sample_count:count,min_s16:min,max_s16:max,mean_s16:mean,dc_fraction_full_scale:mean/32768,
    rms_s16:rms,rms_dbfs:dbfs(rms),peak_absolute_s16:peak,peak_dbfs:dbfs(peak),
    zero_count:zeros,positive_rail_count:positiveRail,negative_rail_count:negativeRail,
    rail_fraction:(positiveRail+negativeRail)/count};
}

export function analyzeCapture(c){
  if(!c||!['raw4','afe'].includes(c.kind)||c.rate!==16000||c.channels!==(c.kind==='raw4'?4:1)
    ||!Number.isInteger(c.samples)||c.samples<1||c.samples>LIMITS.maxFrames||!Buffer.isBuffer(c.pcm)
    ||c.pcm.length!==c.samples*c.channels*2)fail('CAPTURE_SHAPE');
  if(c.kind==='afe'&&(!Array.isArray(c.mapping)||c.mapping.length!==3||new Set(c.mapping).size!==3
    ||!c.mapping.every(x=>Number.isInteger(x)&&x>=0&&x<=3)))fail('CAPTURE_MAPPING');
  const channels=Array.from({length:c.channels},(_,channel)=>({index:channel,
    label:c.kind==='raw4'?`DMA_slot_${channel}_unverified`:'AFE_declared_mono',
    ...channelStats(c.pcm,c.channels,channel,0,c.samples)}));
  const windows=[];
  for(let start=0;start<c.samples;start+=320){
    const count=Math.min(320,c.samples-start);
    windows.push({window_index:windows.length,first_sample:start,sample_count:count,
      nominal_start_ms:start/16,nominal_duration_ms:count/16,is_partial:count<320,
      channels:Array.from({length:c.channels},(_,channel)=>({index:channel,...channelStats(c.pcm,c.channels,channel,start,count)}))});
  }
  return {schema:'H12-offline-capture-analysis-v1',status:'DIAGNOSTIC_ONLY_NOT_ACOUSTIC_ACCEPTANCE',
    kind:c.kind,rate_hz:16000,sample_count:c.samples,pcm_sha256:hash(c.pcm),channels,
    declared_afe_slots:c.kind==='afe'?[...c.mapping]:null,
    timing:{basis:'sample_index_only_no_device_timestamps',nominal_sample_period_us:62.5,
      nominal_duration_ms:c.samples/16,window_samples:320,window_count:windows.length,
      device_clock_rate_measured_hz:null,wall_duration_ms:null,capture_drop_count:null,
      transport_sequence_continuity:null,voice_response_latency_ms:null},windows,
    interpretation:{dbfs_reference:'32768 amplitude; zero amplitude uses null instead of -Infinity',
      rms:'Includes DC. Rail samples count exact signed16 endpoints; they suggest but do not prove analog clipping.',
      timing:'20ms windows partition saved samples exactly; header has no clock/sequence evidence, so missing/duplicated real samples cannot be inferred.',
      mapping:'Slot numbers and AFE header are declarations, not physical microphone mapping or authenticated capture.'},
    physical_acceptance:{slot_mapping:null,AEC_ERLE_dB:null,VAD_accuracy:null,power_watts:null,temperature_C:null,acoustic_quality:null}};
}

export async function analyzeFile({input,outDir,captureIndex}){
  if(typeof input!=='string'||!input||typeof outDir!=='string'||!outDir)fail('INPUT_OUTPUT_REQUIRED');
  if(captureIndex!==undefined&&(!Number.isInteger(captureIndex)||captureIndex<0))fail('CAPTURE_INDEX');
  const source=resolve(input),dest=resolve(outDir),s=await stat(source);
  if(!s.isFile()||s.size>LIMITS.maxLogBytes)fail('LOG_SIZE_OR_TYPE');
  const bytes=await readFile(source);if(bytes.length>LIMITS.maxLogBytes)fail('LOG_SIZE_OR_TYPE');
  const captures=parseCaptureLog(bytes.toString('utf8'));
  if(captureIndex===undefined&&captures.length!==1)fail('EXPLICIT_CAPTURE_INDEX_REQUIRED');
  const i=captureIndex??0;if(i>=captures.length)fail('CAPTURE_INDEX');
  const report={...analyzeCapture(captures[i]),source:{input_path:source,input_sha256:hash(bytes),
    input_bytes:bytes.length,capture_index:i,captures_in_log:captures.length},
    effects:{network_calls:0,serial_connections:0,audio_playback:false,audio_file_export:false}};
  // Validate before writing. Do not replace existing output or remove partial failure evidence.
  await mkdir(dest,{recursive:false});
  await writeFile(join(dest,'analysis.json'),JSON.stringify(report,null,2)+'\n',{flag:'wx'});
  return report;
}

async function main(args){
  const allowed=new Map([['--input','input'],['--out-dir','outDir'],['--capture-index','captureIndex']]),o={};
  for(let i=0;i<args.length;i+=2){
    const key=allowed.get(args[i]);if(!key||i+1>=args.length||Object.hasOwn(o,key))fail('CLI_ARGUMENTS');
    const value=args[i+1];
    if(key==='captureIndex'){if(!/^(0|[1-9][0-9]*)$/.test(value))fail('CLI_INTEGER');o[key]=Number(value);}
    else o[key]=value;
  }
  const r=await analyzeFile(o);
  process.stdout.write(JSON.stringify({status:r.status,samples:r.sample_count,channels:r.channels.length,windows:r.windows.length,input_sha256:r.source.input_sha256})+'\n');
}
if(process.argv[1]&&import.meta.url===pathToFileURL(resolve(process.argv[1])).href){
  main(process.argv.slice(2)).catch(e=>{process.stderr.write((e.code??e.message)+'\n');process.exitCode=1;});
}
