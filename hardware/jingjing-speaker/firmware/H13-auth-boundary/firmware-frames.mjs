/** Strict offline decoder for C-produced H13F records. Not identity authentication. */
import {createHash} from 'node:crypto';
const fail=code=>{throw Object.assign(new Error(code),{code});};
export function decodeFirmwareFrames(bytes){
 if(!Buffer.isBuffer(bytes)||bytes.length<22||bytes.length>1980000)fail('WIRE_SIZE');
 const records=[];let at=0,session=null,generation=null,samples=0,tailSeen=false;
 const chunks=[];
 while(at<bytes.length){
  if(tailSeen)fail('WIRE_AFTER_TAIL');if(at+20>bytes.length)fail('WIRE_TRUNCATED_HEADER');
  if(bytes.toString('ascii',at,at+4)!=='H13F'||bytes[at+4]!==1)fail('WIRE_MAGIC_VERSION');
  const flags=bytes[at+5],count=bytes.readUInt16LE(at+6),s=bytes.readUInt32LE(at+8),g=bytes.readUInt32LE(at+12),sequence=bytes.readUInt32LE(at+16);
  if(!s||!g)fail('WIRE_ZERO_CONTEXT');
  if(count<1||count>320||flags!==(count<320?1:0))fail('WIRE_COUNT_FLAGS');
  if(sequence!==records.length)fail('WIRE_SEQUENCE');
  if(session===null){session=s;generation=g;}else if(session!==s||generation!==g)fail('WIRE_CONTEXT_CHANGE');
  if(at+20+count*2>bytes.length)fail('WIRE_TRUNCATED_PCM');
  samples+=count;if(samples>960000||records.length>=3000)fail('WIRE_SAMPLE_LIMIT');
  const pcm=bytes.subarray(at+20,at+20+count*2);chunks.push(pcm);tailSeen=flags===1;
  records.push({sequence,sample_count:count,tail:tailSeen,pcm_base64:pcm.toString('base64')});at+=20+count*2;
 }
 const pcm=Buffer.concat(chunks);
 return {source_session:session,source_generation:generation,samples,records,pcm,
  pcm_sha256:createHash('sha256').update(pcm).digest('hex'),wire_sha256:createHash('sha256').update(bytes).digest('hex'),
  identity_authenticated:false,limit:'C fixture decoder verifies framing only. TLS identity/session comes from separate trusted test mapping.'};
}
