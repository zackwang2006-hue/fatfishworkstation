import test from 'node:test';
import assert from 'node:assert/strict';
import { encodePcmWav } from '../ui/voice-audio.mjs';
import { MicrophoneGate } from '../voice-permission.mjs';

test('voice WAV preserves PCM samples and exact canonical 16k mono 16-bit bounded header', () => {
  const samples = new Int16Array([-32768,-12,0,15,32767]), bytes = encodePcmWav([samples.subarray(0,2),samples.subarray(2)],5), v = new DataView(bytes.buffer);
  assert.equal(new TextDecoder().decode(bytes.subarray(0,4)), 'RIFF'); assert.equal(v.getUint32(4,true),46);
  assert.equal(v.getUint16(20,true),1); assert.equal(v.getUint16(22,true),1); assert.equal(v.getUint32(24,true),16000); assert.equal(v.getUint16(34,true),16);
  assert.deepEqual(Array.from({length:5},(_,i)=>v.getInt16(44+i*2,true)), [...samples]);
  assert.equal(encodePcmWav([new Int16Array(960000)],960000).length,1920044);
  for (const [chunks,n] of [[[],0],[[],1],[[new Int16Array(1)],960001],[[new Float32Array(1)],1]]) assert.throws(()=>encodePcmWav(chunks,n), /VOICE_AUDIO_INVALID/);
});

test('microphone access is explicitly armed, own top-level audio only, expires and rejects identity changes', () => {
  let now=1000, context={scope:'http://127.0.0.1:1',epoch:'epoch1',credential_hash:'one',configured:true};
  const gate=new MicrophoneGate({context:()=>context,clock:()=>now}), request={ownContents:true,ownUrl:true,mainFrame:true,permission:'media',mediaTypes:['audio']};
  assert.equal(gate.allows(request),false); gate.arm('intent',context); assert.equal(gate.allows(request),true);
  for(const invalid of [{ownContents:false},{ownUrl:false},{mainFrame:false},{permission:'display-capture'},{mediaTypes:['video']},{mediaTypes:['audio','video']},{mediaTypes:undefined}]) assert.equal(gate.allows({...request,...invalid}),false);
  context={...context,credential_hash:'two'};assert.equal(gate.allows(request),false);context={...context,credential_hash:'one'};
  now=16001;assert.equal(gate.allows(request),false);now=1000;gate.clear();assert.equal(gate.allows(request),false);
});
