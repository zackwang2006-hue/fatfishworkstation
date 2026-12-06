import {MemoryValidationError} from './contracts/memory.mjs';
import {VoiceValidationError} from './contracts/voice.mjs';
import {VoiceRuntime} from './voice-runtime.mjs';
import {createVoiceProviderRegistry} from './voice-providers.mjs';
import http from 'node:http';
import {randomUUID} from 'node:crypto';
import {fileURLToPath} from 'node:url';
import {resolve,dirname} from 'node:path';
import {createReadStream,existsSync} from 'node:fs';
import {pipeline} from 'node:stream/promises';
import {Store,Fault} from './store.mjs';
import {Attachments} from './attachments.mjs';
import {ContractError} from './contracts/record.mjs';
import {ChatValidationError} from './contracts/chat.mjs';
import {ChatRuntime,streamChatEvents} from './chat-runtime.mjs';
import {AgentValidationError} from './contracts/agent.mjs';
import {createAgentSources} from './agent-sources.mjs';

const here=dirname(fileURLToPath(import.meta.url));
const LIMIT=1024*1024;
async function readJson(req){
  if(!/^application\/json(?:;|$)/i.test(req.headers['content-type']??''))throw new Fault('JSON_REQUIRED',415);
  if(Number(req.headers['content-length'])>LIMIT){req.resume();throw new Fault('BODY_TOO_LARGE',413);}
  const parts=[];let size=0;
  for await(const part of req.iterator({destroyOnReturn:false})){size+=part.length;if(size>LIMIT){req.resume();throw new Fault('BODY_TOO_LARGE',413);}parts.push(part);}
  try{const value=JSON.parse(Buffer.concat(parts).toString('utf8'));if(!value||typeof value!=='object'||Array.isArray(value))throw 0;return value;}
  catch{throw new Fault('INVALID_JSON',400);}
}

/** Local development service. Production requires HTTPS, paired device login and deployment hardening. */
export function createServer(store,{logger=entry=>process.stdout.write(JSON.stringify(entry)+'\n'),attachments=null,billingParser,chatProviders,agentSources=createAgentSources(),chatOptions={},voiceProviders,voiceOptions={}}={}){
  store.billing.recoverInterrupted();
  const chatRuntime=new ChatRuntime(store,{providers:chatProviders,attachments,agentSources,billingParser,...chatOptions});
  const voiceRuntime=new VoiceRuntime(store,{providers:voiceProviders??createVoiceProviderRegistry({configPath:process.env.JINGJING_VOICE_PROVIDERS_FILE??resolve(dirname(store.path),'voice-providers.local.json')}),...voiceOptions});
  const server=http.createServer(async(req,res)=>{
    const requestId=randomUUID(),started=performance.now();let status=500,route='unknown';
    const send=(code,value)=>{status=code;res.writeHead(code,{'Content-Type':'application/json; charset=utf-8','Cache-Control':'no-store','X-Content-Type-Options':'nosniff','X-Request-Id':requestId});res.end(JSON.stringify(value));};
    try{
      const port=server.address()?.port,allowedHosts=new Set([`127.0.0.1:${port}`,`localhost:${port}`]);
      if(!allowedHosts.has(req.headers.host))throw new Fault('HOST_REJECTED',403);
      // No credentials or control interfaces are shared with arbitrary wallpaper origins.
      const origin=req.headers.origin;
      if(origin&&origin!==`http://${req.headers.host}`)throw new Fault('ORIGIN_REJECTED',403);
      const url=new URL(req.url,`http://127.0.0.1:${port}`),path=url.pathname,method=req.method;
      if(path==='/health'&&method==='GET'){route='health';send(200,{status:'ok',service:'jingjing',schema:10,version:'0.7.0-alpha.1',protocol_version:4,min_protocol_version:4});return;}
      if(path==='/v1/capabilities'&&method==='GET'){
        route='capabilities';send(200,{protocol_version:4,min_protocol_version:4,record_types:{basic:1,event:1,note:1,relation:1,life_node:1,achievement:1,bill_account:1,bill_entry:1},chat:{version:2,stream:true,poll:true,tools:true},agent:{version:3},memory:{version:1},voice:{version:1}});return;
      }
      const auth=req.headers.authorization;
      const actor=store.authenticate(/^Bearer ([A-Za-z0-9_-]+)$/.exec(auth??'')?.[1]);
      if(path.startsWith('/v1/')&&req.headers['x-jingjing-protocol']!=='4')
        throw new Fault('CLIENT_UPGRADE_REQUIRED',426,{required_protocol:4});
      let result;
      const billPage=()=>({epoch:url.searchParams.get('epoch'),cursor:Number(url.searchParams.get('cursor')??0),limit:Number(url.searchParams.get('limit')??200)});
      const chatPage=()=>({epoch:url.searchParams.get('epoch'),cursor:Number(url.searchParams.get('cursor')??0),limit:Number(url.searchParams.get('limit')??100)});
      if(path==='/v1/voice/state'&&method==='GET'){route='voice.state';result=await voiceRuntime.state(actor,url.searchParams.get('epoch'));}
      else if(path==='/v1/voice/tasks'&&method==='POST'){route='voice.create';result=await voiceRuntime.create(actor,await readJson(req));}
      else if(path==='/v1/voice/tasks'&&method==='GET'){route='voice.list';result=store.voice.list(actor,{epoch:url.searchParams.get('epoch'),cursor:Number(url.searchParams.get('cursor')??0),limit:Number(url.searchParams.get('limit')??50)});}
      else if(/^\/v1\/voice\/tasks\/[\w-]+$/.test(path)&&method==='GET'){route='voice.task';result=store.voice.get(actor,path.split('/')[4],url.searchParams.get('epoch'));}
      else if(/^\/v1\/voice\/tasks\/[\w-]+\/audio$/.test(path)&&method==='PUT'){route='voice.upload';if((req.headers['content-type']??'').toLowerCase()!=='audio/wav')throw new Fault('VOICE_AUDIO_INVALID',415);result=await voiceRuntime.upload(actor,path.split('/')[4],{epoch:url.searchParams.get('epoch'),request_id:url.searchParams.get('request_id')},req.iterator({destroyOnReturn:false}));}
      else if(/^\/v1\/voice\/tasks\/[\w-]+\/(start|cancel)$/.test(path)&&method==='POST'){const op=path.split('/')[5];route='voice.'+op;result=await voiceRuntime[op](actor,path.split('/')[4],await readJson(req));}
      else if(path==='/v1/agent/changes'&&method==='GET'){route='agent.changes';result=store.agent.changes(actor,chatPage());}
      else if(/^\/v1\/agent\/proposals\/[\w-]+$/.test(path)&&method==='GET'){route='agent.proposal';result=store.agent.get(actor,path.split('/')[4],url.searchParams.get('epoch'));}
      else if(/^\/v1\/agent\/proposals\/[\w-]+\/(decision|undo)$/.test(path)&&method==='POST'){route='agent.decision';result=store.agent.decide(actor,path.split('/')[4],await readJson(req),path.endsWith('/undo')?'undo':'decision');}
      else if(/^\/v1\/agent\/proposals\/[\w-]+\/results$/.test(path)&&method==='GET'){route='agent.results';result=store.agent.results(actor,path.split('/')[4],chatPage());}
      else if(path==='/v1/chat/conversations'&&method==='POST'){route='chat.create';result=store.chat.create(actor,await readJson(req));}
      else if(path==='/v1/chat/conversations'&&method==='GET'){route='chat.conversations';result=store.chat.conversations(actor,chatPage());}
      else if(/^\/v1\/chat\/conversations\/[\w-]+\/messages$/.test(path)&&method==='GET'){route='chat.messages';result=store.chat.messages(actor,path.split('/')[4],chatPage());}
      else if(/^\/v1\/chat\/conversations\/[\w-]+\/messages$/.test(path)&&method==='POST'){route='chat.send';result=await chatRuntime.send(actor,path.split('/')[4],await readJson(req));}
      else if(path==='/v1/chat/changes'&&method==='GET'){route='chat.changes';result=store.chat.changes(actor,chatPage());}
      else if(/^\/v1\/chat\/runs\/[\w-]+$/.test(path)&&method==='GET'){route='chat.run';result=store.chat.getRun(actor,path.split('/')[4],url.searchParams.get('epoch'));}
      else if(/^\/v1\/chat\/runs\/[\w-]+\/events$/.test(path)&&method==='GET'){route='chat.events';result=store.chat.eventPage(actor,path.split('/')[4],chatPage());}
      else if(/^\/v1\/chat\/runs\/[\w-]+\/stream$/.test(path)&&method==='GET'){route='chat.stream';status=200;await streamChatEvents(req,res,store,actor,path.split('/')[4],chatPage());return;}
      else if(/^\/v1\/chat\/runs\/[\w-]+\/cancel$/.test(path)&&method==='POST'){route='chat.cancel';result=chatRuntime.cancel(actor,path.split('/')[4],await readJson(req));}
      else if(/^\/v1\/chat\/runs\/[\w-]+\/retry$/.test(path)&&method==='POST'){route='chat.retry';result=await chatRuntime.retry(actor,path.split('/')[4],await readJson(req));}
      else if(path==='/v1/agent/state'&&method==='GET'){route='agent.state';store.agent.owner(actor,url.searchParams.get('epoch'));result={epoch:store.epoch,device_id:actor.id};}
      else if(path==='/v1/memory/state'&&method==='GET'){route='memory.state';store.memory.owner(actor,url.searchParams.get('epoch'));chatRuntime.refreshPackages();result=store.memory.state(actor,url.searchParams.get('epoch'));}
      else if(path==='/v1/memory/changes'&&method==='GET'){route='memory.changes';result=store.memory.changes(actor,{epoch:url.searchParams.get('epoch'),cursor:Number(url.searchParams.get('cursor')??0),limit:Number(url.searchParams.get('limit')??100)});}
      else if(path==='/v1/memory/search'&&method==='GET'){route='memory.search';result=store.memory.search(actor,{epoch:url.searchParams.get('epoch'),q:url.searchParams.get('q')??'',limit:Number(url.searchParams.get('limit')??20)});}
      else if(/^\/v1\/memory\/items\/[\w-]+$/.test(path)&&method==='GET'){route='memory.item';result=store.memory.get(actor,path.split('/')[4],url.searchParams.get('epoch'));}
      else if(/^\/v1\/memory\/items\/[\w-]+\/decision$/.test(path)&&method==='POST'){route='memory.decision';result=store.memory.mutate(actor,'decision',path.split('/')[4],await readJson(req));}
      else if(path==='/v1/memory/settings'&&method==='POST'){route='memory.settings';result=store.memory.mutate(actor,'settings','memory-settings',await readJson(req));}
      else if(/^\/v1\/memory\/skills\/[\w-]+$/.test(path)&&method==='POST'){route='memory.skill';const body=await readJson(req);store.memory.owner(actor,body.epoch);chatRuntime.refreshPackages();result=store.memory.mutate(actor,'skill',path.split('/')[4],body);}
      else if(path==='/v1/memory/jobs/backfill'&&method==='POST'){route='memory.backfill';result=store.memory.mutate(actor,'backfill',null,await readJson(req));}
      else if(/^\/v1\/memory\/jobs\/[\w-]+\/retry$/.test(path)&&method==='POST'){route='memory.retry';result=store.memory.mutate(actor,'retry',path.split('/')[4],await readJson(req));}
      else if(path==='/v1/chat/providers'&&method==='GET'){route='chat.providers';result=await chatRuntime.catalog(actor,url.searchParams.get('epoch'));}
      else if(/^\/v1\/chat\/providers\/[\w-]+\/probe$/.test(path)&&method==='POST'){route='chat.probe';result=await chatRuntime.probe(actor,path.split('/')[4],await readJson(req));}
      else if((path==='/v1/events'||path==='/v1/reminders/plan')&&method==='GET'){
        route=path==='/v1/events'?'events.timeline':'events.reminders';
        if(!url.searchParams.has('from')||!url.searchParams.has('to'))throw new Fault('INVALID_EVENT_QUERY',400);
        const completed=url.searchParams.get('include_completed');
        if(completed!==null&&!['true','false'].includes(completed))throw new Fault('INVALID_EVENT_QUERY',400);
        const options={from:Number(url.searchParams.get('from')),to:Number(url.searchParams.get('to')),
          ...(url.searchParams.has('limit')?{limit:Number(url.searchParams.get('limit'))}:{}),
          ...(completed===null?{}:{includeCompleted:completed==='true'})};
        result=path==='/v1/events'?{epoch:store.epoch,occurrences:store.events(actor,options)}:{epoch:store.epoch,reminders:store.reminderPlan(actor,options)};
      }
      else if(path==='/v1/bills/imports'&&method==='POST'){route='bills.import';result=store.billing.create(actor,await readJson(req),{attachments,parser:billingParser});}
      else if(path==='/v1/bills/imports'&&method==='GET'){route='bills.imports';result=store.billing.list(actor,billPage());}
      else if(/^\/v1\/bills\/imports\/[\w-]+$/.test(path)&&method==='GET'){route='bills.import-state';result=store.billing.get(actor,path.split('/')[4]);}
      else if(/^\/v1\/bills\/imports\/[\w-]+\/rows$/.test(path)&&method==='GET'){route='bills.rows';result=store.billing.rows(actor,path.split('/')[4],{...billPage(),revision:Number(url.searchParams.get('revision'))});}
      else if(/^\/v1\/bills\/imports\/[\w-]+\/rows\/[\w-]+$/.test(path)&&method==='POST'){route='bills.edit';result=store.billing.updateDecision(actor,path.split('/')[4],path.split('/')[6],await readJson(req));}
      else if(/^\/v1\/bills\/imports\/[\w-]+\/(cancel|refresh|confirm|undo)$/.test(path)&&method==='POST'){const operation=path.split('/')[5];route='bills.'+operation;result=store.billing[operation](actor,path.split('/')[4],await readJson(req));}
      else if(/^\/v1\/bills\/commands\/[\w-]+\/records$/.test(path)&&method==='GET'){route='bills.results';result=store.billing.resultRecords(actor,path.split('/')[4],billPage());}
      else if(/^\/v1\/bills\/entries\/[\w-]+\/sources$/.test(path)&&method==='GET'){route='bills.sources';result=store.billing.sources(actor,path.split('/')[4],billPage());}
      else if(path==='/v1/bills/report'&&method==='GET'){route='bills.report';result=store.billing.report(actor,{month:url.searchParams.get('month'),currency:url.searchParams.get('currency'),category_cursor:Number(url.searchParams.get('category_cursor')??0)});}
      else if(attachments&&path==='/v1/attachments'&&method==='GET'){route='attachments.list';result={attachments:attachments.list(actor)};}
      else if(attachments&&/^\/v1\/attachments\/[a-f0-9]{64}$/.test(path)&&method==='PUT'){
        route='attachments.upload';
        if(Number(req.headers['content-length'])>attachments.maxBytes){req.resume();throw new Fault('ATTACHMENT_TOO_LARGE',413);}
        result=await attachments.upload(actor,req.iterator({destroyOnReturn:false}),{expectedSha256:path.split('/')[3],filename:url.searchParams.get('filename')??'attachment',mime:req.headers['content-type']??'application/octet-stream',epoch:url.searchParams.get('epoch')});
      }
      else if(attachments&&/^\/v1\/attachments\/[a-f0-9]{64}\/content$/.test(path)&&method==='GET'){
        route='attachments.download';const {metadata,path:file}=attachments.get(actor,path.split('/')[3]);
        const encoded=encodeURIComponent(metadata.filename).replace(/[!'()*]/g,c=>'%'+c.charCodeAt(0).toString(16));
        status=200;res.writeHead(200,{'Content-Type':metadata.mime,'Content-Length':metadata.size,'Content-Disposition':`attachment; filename="${metadata.id}.bin"; filename*=UTF-8''${encoded}`,'Cache-Control':'no-store','X-Content-Type-Options':'nosniff','Content-Security-Policy':"default-src 'none'; sandbox",'X-Content-SHA256':metadata.id,'X-Request-Id':requestId});
        await pipeline(createReadStream(file),res);return;
      }
      else if(/^\/v1\/life-nodes\/[\w-]+\/branch$/.test(path)&&method==='GET'){route='life.branch';result=store.lifeBranch(actor,path.split('/')[3],{action:url.searchParams.get('action')??'archive',archive_command_id:url.searchParams.get('archive_command_id')??undefined});}
      else if(/^\/v1\/life-nodes\/[\w-]+\/(archive|restore-branch)$/.test(path)&&method==='POST'){route='life.change-branch';result=store.changeLifeBranch(actor,path.split('/')[3],await readJson(req),path.endsWith('/archive')?'archive':'restore');}
      else if(path==='/v1/records'&&method==='GET'){route='records.list';result={records:store.list(actor)};}
      else if(path==='/v1/records'&&method==='POST'){route='records.write';result=store.manual(actor,await readJson(req));}
      else if(/^\/v1\/records\/[\w-]+\/restore$/.test(path)&&method==='POST'){route='records.restore';result=store.restore(actor,path.split('/')[3],await readJson(req));}
      else if(path==='/v1/proposals'&&method==='GET'){route='proposals.list';result=store.proposalPage(actor,Number(url.searchParams.get('cursor')??0),Number(url.searchParams.get('limit')??100),url.searchParams.get('epoch'));}
      else if(path==='/v1/proposals'&&method==='POST'){route='proposals.create';result=store.propose(actor,await readJson(req));}
      else if(/^\/v1\/proposals\/[\w-]+\/decision$/.test(path)&&method==='POST'){route='proposals.decide';result=store.decide(actor,path.split('/')[3],await readJson(req));}
      else if(/^\/v1\/commands\/[\w-]+\/undo$/.test(path)&&method==='POST'){route='commands.undo';result=store.undo(actor,path.split('/')[3],await readJson(req));}
      else if(path==='/v1/sync/push'&&method==='POST'){route='sync.push';result=store.push(actor,(await readJson(req)).commands);}
      else if(path==='/v1/sync/pull'&&method==='GET'){route='sync.pull';result=store.pull(actor,Number(url.searchParams.get('cursor')??0),Number(url.searchParams.get('limit')??100),url.searchParams.get('epoch'));}
      else if(path==='/v1/conflicts'&&method==='GET'){route='conflicts.list';result={conflicts:store.conflicts(actor)};}
      else if(path==='/v1/devices'&&method==='GET'){route='devices.list';result={devices:store.devices(actor)};}
      else if(/^\/v1\/devices\/[\w-]+\/revoke$/.test(path)&&method==='POST'){route='devices.revoke';result=store.revoke(actor,path.split('/')[3]);}
      else throw new Fault('NOT_FOUND',404);
      send(result.status==='conflict'?409:200,result);
    }catch(e){req.resume();if(e instanceof ContractError||e instanceof ChatValidationError||e instanceof AgentValidationError||e instanceof MemoryValidationError||e instanceof VoiceValidationError||e?.code==='INVALID_BILL_CONTENT')e=new Fault(e.code,400,{field:e.field});if(res.headersSent){status=500;res.destroy();}else send(e instanceof Fault?e.status:500,{error:e instanceof Fault?e.code:'INTERNAL_ERROR',...(e instanceof Fault&&e.details?{details:e.details}:{})});}
    finally{
      // Never log request bodies, headers, raw URL/query, titles, tokens or exception messages.
      logger({at:new Date().toISOString(),request_id:requestId,route,status,duration_ms:Math.round(performance.now()-started)});
    }
  });
  server.chatRuntime=chatRuntime;server.voiceRuntime=voiceRuntime;server.once('close',()=>{chatRuntime.close();voiceRuntime.close();});
  server.requestTimeout=15000;server.headersTimeout=10000;server.keepAliveTimeout=2000;
  return server;
}

if(process.argv[1]&&resolve(process.argv[1])===fileURLToPath(import.meta.url)){
  const database=process.env.JINGJING_DB??resolve(here,'data/jingjing.sqlite');
  if(existsSync(resolve(dirname(database),'.restore-incomplete'))||existsSync(database+'.restore-incomplete'))throw new Error('RESTORE_INCOMPLETE');
  const store=new Store(database);
  const attachments=new Attachments(store,{directory:resolve(dirname(store.path),'attachments')});
  const {createProviderRegistry}=await import('./providers/index.mjs');
  const chatProviders=createProviderRegistry({configPath:process.env.JINGJING_PROVIDERS_FILE??resolve(dirname(store.path),'providers.local.json')});
  const server=createServer(store,{attachments,chatProviders}),port=Number(process.env.JINGJING_PORT??4180);
  server.listen(port,'127.0.0.1',()=>console.log(`鲸鲸基础服务 http://127.0.0.1:${server.address().port}`));
  const stop=()=>{server.chatRuntime.close();server.voiceRuntime.close();server.close(()=>{store.close();process.exit(0);});};
  process.once('SIGINT',stop);process.once('SIGTERM',stop);
}
