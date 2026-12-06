/** In-memory test facade. Uses real foundation task/runtime/validators, never production server/config. */
import {DatabaseSync} from 'node:sqlite';
import {VoiceStore,VOICE_SCHEMA} from '../../../../foundation/voice-store.mjs';
import {VoiceRuntime,validateVoiceWav} from '../../../../foundation/voice-runtime.mjs';
import {Fault} from '../../../../foundation/store.mjs';
import {validateVoiceReceipt,validateVoiceTask} from '../../../../foundation/contracts/voice.mjs';
import {listen,jsonBody,reply,fail} from './transport.mjs';

export async function createMemoryWorkbench({epoch='epoch_test_1',provider,barrier=async()=>{}}={}){
  const db=new DatabaseSync(':memory:');db.exec(VOICE_SCHEMA);db.exec('CREATE TABLE devices(id TEXT PRIMARY KEY,revoked INTEGER,expires_at INTEGER)');
  const store={db,epoch,clock:()=>Date.now(),owner(actor){const d=actor&&db.prepare('SELECT * FROM devices WHERE id=?').get(actor.id);if(!d||d.revoked||d.expires_at<=this.clock()||actor.role!=='owner')throw new Fault('UNAUTHORIZED',401);},requireEpoch(e){if(e!==this.epoch)throw new Fault('SYNC_RESET_REQUIRED');},tx(fn){db.exec('BEGIN');try{const r=fn();db.exec('COMMIT');return r;}catch(e){db.exec('ROLLBACK');throw e;}}};
  store.voice=new VoiceStore(store);const events=[];const calls=[];
  const fakeProvider={catalog:()=>({providers:[{id:'synthetic',name:'Synthetic H12 provider',kind:'openai_transcription',model:'memory-only',configured:true}],configuration_error:null}),async transcribe(x){
    const metadata=validateVoiceWav(x.audio);calls.push({task_id:x.task_id,...metadata});return provider?provider(x):{text:'SYNTHETIC TEST TRANSCRIPT',usage:null};
  }};
  const runtime=new VoiceRuntime(store,{providers:fakeProvider,sweepMs:1000,maxTaskMs:5000});
  const actors=new Map();let dropOperation=null;
  const endpoint=await listen(async(req,res)=>{
    if(req.headers['x-jingjing-protocol']!=='4')fail('PROTOCOL_REQUIRED',400);
    const actor=actors.get(req.headers['x-h12-actor']);if(!actor)fail('SYNTHETIC_IDENTITY_REQUIRED',401);
    const u=new URL(req.url,'http://127.0.0.1'),m=/^\/v1\/voice\/tasks\/([A-Za-z0-9_-]+)(?:\/(audio|start|cancel))?$/.exec(u.pathname);
    let result,operation;
    if(req.method==='POST'&&u.pathname==='/v1/voice/tasks'){
      const input=await jsonBody(req);operation='create';events.push({operation,task_id:input.task_id});await barrier(operation,input);result=await runtime.create(actor,input);
    }else if(m&&req.method==='PUT'&&m[2]==='audio'){
      if(req.headers['content-type']!=='audio/wav')fail('TYPE_REQUIRED',400);operation='upload';const input={epoch:u.searchParams.get('epoch'),request_id:u.searchParams.get('request_id')};events.push({operation,task_id:m[1]});await barrier(operation,input);result=await runtime.upload(actor,m[1],input,req);
    }else if(m&&req.method==='POST'&&['start','cancel'].includes(m[2])){
      const input=await jsonBody(req);operation=m[2];events.push({operation,task_id:m[1]});await barrier(operation,input);result=await runtime[operation](actor,m[1],input);
    }else if(m&&req.method==='GET'&&!m[2]){
      operation='get';events.push({operation,task_id:m[1]});await barrier(operation,{});result=store.voice.get(actor,m[1],u.searchParams.get('epoch'));validateVoiceTask(result.task);
    }else fail('ROUTE_NOT_ALLOWED',404);
    if(operation!=='get')validateVoiceReceipt(result);
    if(dropOperation===operation){dropOperation=null;res.destroy();return;}
    reply(res,200,result);
  });
  return {...endpoint,store,runtime,events,providerCalls:calls,
    addSyntheticActor(device_id){const key=`test_actor_${actors.size+1}`;actors.set(key,{id:device_id,role:'owner'});db.prepare('INSERT INTO devices VALUES(?,0,?)').run(device_id,Date.now()+600000);return key;},
    dropNextResponseAfter(operation){dropOperation=operation;},
    async close(){runtime.close();await endpoint.close();if(db.isOpen)db.close();},
    scope:'Real foundation VoiceStore/VoiceRuntime against :memory: SQLite; fake provider, synthetic actor registry. No credentials, business database or production listener.'};
}
