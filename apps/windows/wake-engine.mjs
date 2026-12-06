import {createRequire} from 'node:module';
import {join} from 'node:path';
const require=createRequire(import.meta.url);
export const WAKE_PHRASE='你好鲸鲸';
export function createWakeEngine(directory){
  const {KeywordSpotter}=require('sherpa-onnx-node');
  const engine=new KeywordSpotter({featConfig:{sampleRate:16000,featureDim:80},modelConfig:{transducer:{encoder:join(directory,'encoder-epoch-12-avg-2-chunk-16-left-64.int8.onnx'),decoder:join(directory,'decoder-epoch-12-avg-2-chunk-16-left-64.onnx'),joiner:join(directory,'joiner-epoch-12-avg-2-chunk-16-left-64.int8.onnx')},tokens:join(directory,'tokens.txt'),numThreads:1,provider:'cpu',debug:0},keywordsFile:join(directory,'keywords.txt'),keywordsScore:1,keywordsThreshold:0.25,numTrailingBlanks:1,maxActivePaths:4});
  let stream=engine.createStream(),frames=0;
  return {accept(samples){
    if(!(samples instanceof Float32Array)||samples.length<1||samples.length>3200||samples.some(x=>!Number.isFinite(x)||Math.abs(x)>1))throw Error('WAKE_AUDIO_INVALID');
    stream.acceptWaveform({sampleRate:16000,samples});frames+=samples.length;let hit=false;
    while(engine.isReady(stream)){engine.decode(stream);if(engine.getResult(stream).keyword===WAKE_PHRASE){hit=true;engine.reset(stream);}}
    // Release old native feature history every minute, rather than accumulating ambient audio.
    if(frames>=16000*60){stream=engine.createStream();frames=0;}
    return hit;
  }};
}
