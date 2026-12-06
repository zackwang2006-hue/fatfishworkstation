/** Explicit synthetic audio for transport/recorder verification; never a real user's microphone. */
import assert from 'node:assert/strict';
import {createHash} from 'node:crypto';

export function syntheticWav({sampleRate=16000,milliseconds=1000,seed=0}={}){
  assert(Number.isInteger(sampleRate)&&sampleRate>=8000&&sampleRate<=96000);
  const count=Math.floor(sampleRate*milliseconds/1000),data=Buffer.alloc(44+count*2);
  data.write('RIFF',0);data.writeUInt32LE(data.length-8,4);data.write('WAVEfmt ',8);data.writeUInt32LE(16,16);
  data.writeUInt16LE(1,20);data.writeUInt16LE(1,22);data.writeUInt32LE(sampleRate,24);data.writeUInt32LE(sampleRate*2,28);
  data.writeUInt16LE(2,32);data.writeUInt16LE(16,34);data.write('data',36);data.writeUInt32LE(count*2,40);
  for(let i=0;i<count;i++){const t=i/sampleRate,envelope=.4+.6*Math.sin(Math.PI*3*t)**2;
    const sample=envelope*(9000*Math.sin(2*Math.PI*(180+seed)*t)+3000*Math.sin(2*Math.PI*370*t));
    data.writeInt16LE(Math.max(-32768,Math.min(32767,Math.round(sample))),44+i*2);
  }
  return data;
}
export function inspectCapturedWav(bytes){
  assert(Buffer.isBuffer(bytes));assert(bytes.length>=3244&&bytes.length<=2097152);
  assert.equal(bytes.toString('ascii',0,4),'RIFF');assert.equal(bytes.readUInt32LE(4),bytes.length-8);
  assert.equal(bytes.toString('ascii',8,16),'WAVEfmt ');assert.equal(bytes.readUInt32LE(16),16);
  for(const [offset,value]of [[20,1],[22,1],[32,2],[34,16]])assert.equal(bytes.readUInt16LE(offset),value);
  assert.equal(bytes.readUInt32LE(24),16000);assert.equal(bytes.readUInt32LE(28),32000);
  assert.equal(bytes.toString('ascii',36,40),'data');assert.equal(bytes.readUInt32LE(40),bytes.length-44);
  assert.equal((bytes.length-44)%2,0);const samples=(bytes.length-44)/2;assert(samples>=1600&&samples<=960000);
  let energy=0,nonzero=0;for(let at=44;at<bytes.length;at+=2){const x=bytes.readInt16LE(at);energy+=x*x;if(x!==0)nonzero++;}
  assert(nonzero>samples/10,'Synthetic recorder delivered silence instead of its explicit test source');
  return {sha256:createHash('sha256').update(bytes).digest('hex'),bytes:bytes.length,samples,duration_ms:Math.ceil(samples/16),rms:Math.sqrt(energy/samples)};
}
