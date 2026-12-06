import {parentPort,workerData} from 'node:worker_threads';
import {createWakeEngine} from './wake-engine.mjs';
const start=performance.now(),engine=createWakeEngine(workerData.directory);
parentPort.postMessage({type:'ready',load_ms:performance.now()-start});
parentPort.on('message',({id,buffer})=>{
  try{const hit=engine.accept(new Float32Array(buffer));parentPort.postMessage({type:'result',id,hit});}
  catch{parentPort.postMessage({type:'error',code:'WAKE_AUDIO_INVALID'});}
});
