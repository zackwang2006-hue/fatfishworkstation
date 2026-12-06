import {existsSync,writeFileSync,statfsSync} from 'node:fs';import {join} from 'node:path';
import {Store} from '../foundation/store.mjs';import {Attachments} from '../foundation/attachments.mjs';import {createServer} from '../foundation/server.mjs';import {createProviderRegistry} from '../foundation/providers/index.mjs';import {createVoiceProviderRegistry} from '../foundation/voice-providers.mjs';
import {Gateway} from '../channels/qq/gateway.mjs';import {webhook} from '../channels/qq/http.mjs';import {readFileSync} from 'node:fs';
import {Lifecycle} from './lifecycle.mjs';import {lock,readConfig,RotatingLog,safePath} from './common.mjs';import {createEdge} from './edge.mjs';
const listen=(server,port,host)=>new Promise((ok,bad)=>{server.once('error',bad);server.listen(port,host,()=>{server.off('error',bad);ok();});});
const close=server=>new Promise(r=>{if(!server?.listening){r();return;}server.closeAllConnections();server.close(r);});
export async function start(root){
 const release=lock(root);let store,backend,edge,gateway,qqServer,qqRelease,timer,stopping=false,logger,ticking=false;
 const stop=async()=>{if(stopping)return;stopping=true;clearInterval(timer);await close(edge);await close(qqServer);while(ticking||gateway?.busy)await new Promise(r=>setTimeout(r,25));gateway?.close();backend?.chatRuntime.close();backend?.voiceRuntime.close();await close(backend);await Promise.allSettled([...(backend?.chatRuntime.running.values()??[]),...(backend?.voiceRuntime.running.values()??[])].map(x=>x.promise));store?.close();qqRelease?.();release();};
 const fatal=()=>{process.exitCode=1;void stop();};
 try{
  if(['.restore-incomplete','recovery-review.required'].some(x=>existsSync(join(root,x))))throw Error('RESTORE_REVIEW_REQUIRED');
  const config=readConfig(root);logger=new RotatingLog(root);logger.write({event:'starting'});
  store=new Store(safePath(root,'foundation/jingjing.sqlite'));
  const lifecycle=new Lifecycle(store),providers=createProviderRegistry({configPath:safePath(root,'foundation/providers.local.json')}),voices=createVoiceProviderRegistry({configPath:safePath(root,'foundation/voice-providers.local.json')});
  backend=createServer(store,{attachments:new Attachments(store,{directory:safePath(root,'foundation/attachments')}),chatProviders:providers,voiceProviders:voices,logger:row=>{try{logger.write(row);}catch{fatal();}}});
  await listen(backend,config.backendPort,'127.0.0.1');
  if(config.qqEnabled){
    // Also hold the original gateway CLI lock, so two runners cannot send from one database.
    const {openSync,closeSync,unlinkSync}=await import('node:fs'),p=safePath(root,'qq/gateway.lock'),fd=openSync(p,'wx',0o600);writeFileSync(fd,String(process.pid));qqRelease=()=>{closeSync(fd);unlinkSync(p);};
    const q=JSON.parse(readFileSync(safePath(root,'qq/qq.credentials.local.json'),'utf8'));if(q.backendUrl!==`http://127.0.0.1:${config.backendPort}`||q.epoch!==store.epoch)throw Error('QQ_BACKEND_BINDING_MISMATCH');
    gateway=new Gateway(safePath(root,'qq/gateway.sqlite'),q);qqServer=webhook(gateway);await listen(qqServer,4192,'127.0.0.1');
  }
  const health=()=>{const disk=statfsSync(root);let catalog=[],modelError=null;try{catalog=providers.catalog();}catch{modelError='PROVIDER_INVALID_CONFIG';}const qq=gateway?{enabled:true,...gateway.get('meta','health'),uncertain:gateway.all('outbox').filter(x=>x.state==='uncertain').length}:{enabled:false};if(gateway)try{store.authenticate(gateway.config.backendToken);qq.credentials_valid=true;}catch{Object.assign(qq,{ok:false,credentials_valid:false,code:'QQ_DEVICE_UNAUTHORIZED'});}return {at:Date.now(),backend:backend.listening?'running':'stopped',model_configured_count:catalog.filter(x=>x.configured).length,model_configuration_error:modelError,model_live_verified:false,voice_configuration_error:voices.catalog().configuration_error,qq,free_bytes:Number(disk.bavail)*Number(disk.bsize),rss_bytes:process.memoryUsage().rss,uptime_seconds:Math.floor(process.uptime())};};
  edge=createEdge({root,config,lifecycle,logger,health});edge.on('fatal',fatal);await listen(edge,config.port,config.bind);
  const tick=async()=>{if(ticking||stopping)return;ticking=true;try{
    if(gateway){const actor=store.authenticate(gateway.config.backendToken),self=lifecycle.self(actor);if(self.renewal_due)lifecycle.renew(actor,{epoch:store.epoch,request_id:'qq-renew-'+self.device.expires_at});await gateway.tick();}
    writeFileSync(safePath(root,'health.json'),JSON.stringify(health())+'\n',{mode:0o600});
  }catch(error){try{logger.write({event:'health_error',code:/^[A-Z0-9_]{1,80}$/.test(error.code??'')?error.code:'DEPENDENCY_UNAVAILABLE'});}catch{fatal();}}finally{ticking=false;}};
  timer=setInterval(()=>void tick(),1000);await tick();logger.write({event:'ready'});
  return {stop,store,lifecycle,edge,backend,health};
 }catch(error){await stop();throw error;}
}
