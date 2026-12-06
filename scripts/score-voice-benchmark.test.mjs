import {test} from 'node:test';
import assert from 'node:assert/strict';
import {normalizeVoiceText,editDistance,scoreVoiceEvidence} from './score-voice-benchmark.mjs';
test('voice CER operates on Unicode code points and retains numeric distinctions',()=>{assert.equal(editDistance('鲸🐳','鲸鱼'),1);assert.equal(editDistance('abc',''),3);assert.equal(editDistance('a','aaaa'),3);assert.equal(normalizeVoiceText('Ｐｙｔｈｏｎ， 0.29 元！'),'python0.29元');assert.notEqual(normalizeVoiceText('0.29元'),normalizeVoiceText('029元'));assert.notEqual(normalizeVoiceText('-5元'),normalizeVoiceText('5元'));assert.notEqual(normalizeVoiceText('二十九'),normalizeVoiceText('29'));});
test('synthetic/empty evidence cannot claim real ASR quality',()=>{assert.throws(()=>scoreVoiceEvidence({cases:[]},'x',{version:1,benchmark_sha256:'x',evidence_kind:'synthetic',samples:[]}));assert.throws(()=>scoreVoiceEvidence({cases:[]},'x',{version:1,benchmark_sha256:'x',evidence_kind:'real_human_audio',samples:[]}));});
