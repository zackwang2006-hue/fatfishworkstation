/** Offline file conversion only: no serial, sockets, services or implicit upload. */
import {createHash} from 'node:crypto';
import {readFile,stat,mkdir,writeFile} from 'node:fs/promises';
import {resolve,join} from 'node:path';
import {pathToFileURL} from 'node:url';
import {validateVoiceWav} from '../../../../foundation/voice-runtime.mjs';

export const LIMITS=Object.freeze({maxLogBytes:20*1024*1024,maxFrames:960000,maxCaptures:32,maxHexLine:4096});
const fail=code=>{throw Object.assign(new Error(code),{code});};
const hash=b=>createHash('sha256').update(b).digest('hex');
const rawHeader=/^RAW4_PCM16LE_HEX frames=([1-9][0-9]*) rate=16000 order=candidate_1_3_2_4 NO_AEC$/;
const afeHeader=/^AFE_PCM16LE_HEX samples=([1-9][0-9]*) rate=16000 channels=1 mapping=operator_attested slots=([0-3]),([0-3]),([0-3]) NO_NETWORK$/;
function* lines(text){
  let start=0;
  for(let i=0;i<text.length;i++){
    if(text[i]!=='\n'&&text[i]!=='\r')continue;
    yield text.slice(start,i);
    if(text[i]==='\r'&&text[i+1]==='\n')i++;
    start=i+1;
  }
  if(start<text.length)yield text.slice(start);
}

export function parseCaptureLog(text){
  if(typeof text!=='string'||Buffer.byteLength(text,'utf8')>LIMITS.maxLogBytes)fail('LOG_SIZE_OR_TYPE');
  const captures=[];let active=null;
  for(const rawLine of lines(text)){
    const line=rawLine.trim();
    const r=rawHeader.exec(line),a=afeHeader.exec(line);
    if(r||a){
      if(active)fail('NESTED_CAPTURE');
      if(captures.length>=LIMITS.maxCaptures)fail('CAPTURE_COUNT_LIMIT');
      const frames=Number((r||a)[1]);if(!Number.isSafeInteger(frames)||frames>LIMITS.maxFrames)fail('SAMPLE_LIMIT');
      const mapping=a?a.slice(2).map(Number):null;
      if(mapping&&new Set(mapping).size!==3)fail('DUPLICATE_AFE_SLOTS');
      active={kind:r?'raw4':'afe',samples:frames,channels:r?4:1,rate:16000,mapping,
        provenance:r?'candidate_adc_order_not_measured':'operator_attested_not_authenticated',
        pcm:Buffer.alloc(frames*(r?8:2)),bytes:0,expected:frames*(r?8:2)};
      continue;
    }
    if(/^(RAW4_PCM16LE_HEX|AFE_PCM16LE_HEX)\b/.test(line))fail('INVALID_CAPTURE_HEADER');
    if(line==='RAW_ABORT_PRIVACY'||line==='AFE_ABORT_PRIVACY')fail('CAPTURE_ABORTED');
    if(line==='RAW_END'||line==='AFE_END'){
      if(!active)fail('ORPHAN_END');
      if(line!==(active.kind==='raw4'?'RAW_END':'AFE_END'))fail('WRONG_END_KIND');
      if(active.bytes!==active.expected)fail('PAYLOAD_LENGTH');
      const {bytes,expected,...capture}=active;
      captures.push(capture);active=null;continue;
    }
    if(active){
      if(!line)continue;
      if(line.length>LIMITS.maxHexLine||line.length%2||!/^[0-9a-fA-F]+$/.test(line))fail('INVALID_HEX_LINE');
      const bytes=line.length/2;if(active.bytes+bytes>active.expected)fail('PAYLOAD_OVERFLOW');
      active.pcm.write(line,active.bytes,bytes,'hex');active.bytes+=bytes;
    }
    // Non-capture console messages outside blocks are retained in the input SHA,
    // but never interpreted as audio or a command.
  }
  if(active)fail('TRUNCATED_CAPTURE');
  if(!captures.length)fail('NO_CAPTURE');
  return captures;
}

function checkCapture(c){
  if(!c||!['raw4','afe'].includes(c.kind)||!Number.isInteger(c.samples)||c.samples<1||c.samples>LIMITS.maxFrames
    ||c.rate!==16000||c.channels!==(c.kind==='raw4'?4:1)||!Buffer.isBuffer(c.pcm)
    ||c.pcm.length!==c.samples*c.channels*2)fail('CAPTURE_SHAPE');
  if(c.kind==='afe'&&(!Array.isArray(c.mapping)||c.mapping.length!==3||new Set(c.mapping).size!==3
    ||!c.mapping.every(x=>Number.isInteger(x)&&x>=0&&x<=3)))fail('CAPTURE_MAPPING');
}
export function selectMono(capture,rawSlot){
  checkCapture(capture);
  if(capture.kind==='afe'){
    if(rawSlot!==undefined)fail('RAW_SLOT_ON_AFE');
    return Buffer.from(capture.pcm);
  }
  if(!Number.isInteger(rawSlot)||rawSlot<0||rawSlot>3)fail('EXPLICIT_RAW_SLOT_REQUIRED');
  const out=Buffer.alloc(capture.samples*2);
  for(let i=0;i<capture.samples;i++)capture.pcm.copy(out,2*i,8*i+2*rawSlot,8*i+2*rawSlot+2);
  return out;
}

export function makeWav(pcm,channels){
  if(!Buffer.isBuffer(pcm)||![1,4].includes(channels)||!pcm.length||pcm.length%(channels*2))fail('PCM_ALIGNMENT');
  if(pcm.length/(channels*2)>LIMITS.maxFrames)fail('SAMPLE_LIMIT');
  const wav=Buffer.alloc(44+pcm.length);
  wav.write('RIFF');wav.writeUInt32LE(wav.length-8,4);wav.write('WAVEfmt ',8);
  wav.writeUInt32LE(16,16);wav.writeUInt16LE(1,20);wav.writeUInt16LE(channels,22);
  wav.writeUInt32LE(16000,24);wav.writeUInt32LE(16000*channels*2,28);
  wav.writeUInt16LE(channels*2,32);wav.writeUInt16LE(16,34);wav.write('data',36);wav.writeUInt32LE(pcm.length,40);
  pcm.copy(wav,44);return wav;
}

export function makeExport(capture,{rawSlot}={}){
  checkCapture(capture);
  const diagnostic=makeWav(capture.pcm,capture.channels);
  const mono=capture.kind==='afe'||rawSlot!==undefined?makeWav(selectMono(capture,rawSlot),1):null;
  let backend={eligible_format:false,reason:mono?'not_validated':'NO_MONO_SELECTED'};
  if(mono){
    try{const v=validateVoiceWav(mono);backend={eligible_format:true,sample_count:v.sample_count,audio_bytes:v.bytes,sha256:v.sha256};}
    catch(e){backend={eligible_format:false,reason:e.code??'INVALID_WAV'};}
  }
  return {diagnostic,mono,metadata:{kind:capture.kind,samples:capture.samples,rate:16000,
    diagnostic_channels:capture.channels,raw_slot:rawSlot??null,afe_slots:capture.mapping,
    provenance:capture.provenance,mono_processing:capture.kind==='afe'?'device_declared_AFE_not_acoustically_verified':mono?'unprocessed_single_raw_slot':'not_selected',
    backend_format_check:backend,automatic_upload:false,physical_audio_verified:false}};
}

export async function convertFile({input,outDir,captureIndex,rawSlot}){
  if(typeof input!=='string'||typeof outDir!=='string')fail('INPUT_OUTPUT_REQUIRED');
  if(captureIndex!==undefined&&(!Number.isInteger(captureIndex)||captureIndex<0))fail('CAPTURE_INDEX');
  const source=resolve(input),destination=resolve(outDir),s=await stat(source);
  if(!s.isFile()||s.size>LIMITS.maxLogBytes)fail('LOG_SIZE_OR_TYPE');
  const bytes=await readFile(source);if(bytes.length>LIMITS.maxLogBytes)fail('LOG_SIZE_OR_TYPE');
  const captures=parseCaptureLog(bytes.toString('utf8'));
  if(captureIndex===undefined&&captures.length!==1)fail('EXPLICIT_CAPTURE_INDEX_REQUIRED');
  const i=captureIndex??0;if(!Number.isInteger(i)||i<0||i>=captures.length)fail('CAPTURE_INDEX');
  const exported=makeExport(captures[i],{rawSlot});
  // Parse and validate the whole selected output before creating any files.
  // Refuse existing destination. A partial I/O failure remains evidence.
  await mkdir(destination,{recursive:false});
  const files=[];
  for(const [name,body] of [['diagnostic.wav',exported.diagnostic],['mono.wav',exported.mono]]){
    if(!body)continue;await writeFile(join(destination,name),body,{flag:'wx'});
    files.push({name,bytes:body.length,sha256:hash(body)});
  }
  const meta={...exported.metadata,input_path:source,input_sha256:hash(bytes),input_bytes:bytes.length,
    capture_index:i,captures_in_log:captures.length,files,
    limits:['Header is a device/operator declaration, not authenticated provenance or a verified microphone map.',
      'Format validity cannot establish speech, acoustic quality, AEC performance or user consent for upload.',
      'This command writes local WAV files on explicit invocation; it does not connect serial or network.']};
  await writeFile(join(destination,'capture-metadata.json'),JSON.stringify(meta,null,2)+'\n',{flag:'wx'});
  return meta;
}

async function main(args){
  const allowed=new Map([['--input','input'],['--out-dir','outDir'],['--capture-index','captureIndex'],['--raw-slot','rawSlot']]);
  const options={};
  for(let i=0;i<args.length;i+=2){
    const key=allowed.get(args[i]);if(!key||i+1>=args.length||Object.hasOwn(options,key))fail('CLI_ARGUMENTS');
    const value=args[i+1];
    if(key==='captureIndex'||key==='rawSlot'){if(!/^(0|[1-9][0-9]*)$/.test(value))fail('CLI_INTEGER');options[key]=Number(value);}
    else options[key]=value;
  }
  const result=await convertFile(options);
  process.stdout.write(JSON.stringify({status:'LOCAL_WAV_EXPORTED',files:result.files,backend_format_check:result.backend_format_check})+'\n');
}
if(process.argv[1]&&import.meta.url===pathToFileURL(resolve(process.argv[1])).href){
  main(process.argv.slice(2)).catch(e=>{process.stderr.write((e.code??e.message)+'\n');process.exitCode=1;});
}
