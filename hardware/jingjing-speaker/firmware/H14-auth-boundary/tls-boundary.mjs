/** H14 isolated mTLS boundary. No public enrollment, production secrets or providers. */
import https from 'node:https';
import {createHash,X509Certificate} from 'node:crypto';
import {createGateway} from './gateway.mjs';
import {DeviceClient} from '../H12-local-voice/device-client.mjs';
import {body,jsonBody,reply,request,fail,exact} from '../H12-local-voice/transport.mjs';
import {voiceId} from '../../../../foundation/contracts/voice.mjs';
export {tlsOrigin,tlsRequest} from '../H13-auth-boundary/tls-boundary.mjs';
import {tlsOrigin,tlsRequest} from '../H13-auth-boundary/tls-boundary.mjs';
const fp=raw=>createHash('sha256').update(raw).digest('hex');
export const certificateFingerprint=pem=>fp(new X509Certificate(pem).raw);
export const LIMITS=Object.freeze({connections:2,devices:2,seenCertificates:64,requests:8,eventRecords:128,rawBody:660,serverSockets:16});
const ownerKeys=['server_id','device_id','epoch','credential_revision'];
const routes=new Set(['/session','/frame','/transcribe','/query','/cancel','/disconnect','/reconnect']);
const deviceRoutes=new Map([['/device/session','H14S'],['/device/frame','H13F'],['/device/end','H14E'],['/device/cancel','H14C']]);
export function parseDeviceRecord(path,b){
  if(!Buffer.isBuffer(b)||b.length<16||b.length>660||!deviceRoutes.has(path)||!b.subarray(0,4).equals(Buffer.from(deviceRoutes.get(path),'ascii'))||b[4]!==1)fail('WIRE_HEADER',400);
  const session=b.readUInt32LE(8),generation=b.readUInt32LE(12);if(!session||!generation)fail('WIRE_CONTEXT',400);
  if(path==='/device/frame'){
    const count=b.readUInt16LE(6);if(b.length<20||count<1||count>320||b[5]!==Number(count<320)||b.length!==20+count*2)fail('WIRE_FRAME_LENGTH',400);
    return {session,generation,sequence:b.readUInt32LE(16),count,tail:!!b[5],pcm:b.subarray(20)};
  }
  if(b[5]!==0||b.readUInt16LE(6)!==0||b.length!==(path==='/device/cancel'?16:24))fail('WIRE_CONTROL_LENGTH_OR_INTENT',400);
  if(path==='/device/session'){
    const target=b.readUInt32LE(16);if(target<1600||target>16000||b.readUInt32LE(20)!==16000)fail('WIRE_CAPTURE_BOUNDS',400);
    return {session,generation,target};
  }
  return {session,generation,...(b.length===24?{frames:b.readUInt32LE(16),samples:b.readUInt32LE(20)}:{})};
}
export function deviceAck(kind,r,seq=0,samples=0){const b=Buffer.alloc(24);b.write('H14A');b[4]=1;b[5]=kind;b.writeUInt32LE(r.session,8);b.writeUInt32LE(r.generation,12);b.writeUInt32LE(seq,16);b.writeUInt32LE(samples,20);return b;}
export async function createTlsBoundary({backendOrigin,ca,cert,key,forward=request,beforeAdopt}={}){
  const inner=await createGateway({backendOrigin,beforeAdopt}),entries=new Map(),devices=new Map(),seen=new Set(),sockets=new Set(),events=[];
  let active=0,revision=0,closed=false,tlsConnections=0;
  const record=e=>{if(events.length===LIMITS.eventRecords)events.shift();events.push(e);};
  const caCert=new X509Certificate(ca);
  function valid(socket,e,r){if(closed||!socket.authorized||!e||!e.enabled||entries.get(e.fingerprint)!==e||e.revision!==r||socket.bindingRevision!==r)fail('CERTIFICATE_BINDING_REVOKED',403);if(Date.now()<e.from||Date.now()>e.to)fail('CERTIFICATE_VALIDITY',403);}
  function collect(e){if(!e.enabled&&e.refs===0&&entries.get(e.fingerprint)===e)entries.delete(e.fingerprint);}
  function validateOwner(o){if(!exact(o,ownerKeys)||!ownerKeys.every(k=>voiceId(o[k])))fail('OWNER_MAPPING_INVALID');}
  function candidate(pem,o){validateOwner(o);const c=new X509Certificate(pem),f=fp(c.raw),from=Date.parse(c.validFrom),to=Date.parse(c.validTo);
    if(c.ca||!c.keyUsage?.includes('1.3.6.1.5.5.7.3.2')||!c.checkIssued(caCert)||!c.verify(caCert.publicKey)||Date.now()<from||Date.now()>to)fail('CLIENT_CERTIFICATE_REQUIRED');
    if(seen.has(f))fail('CERTIFICATE_ALREADY_SEEN');if(seen.size>=LIMITS.seenCertificates)fail('CERTIFICATE_HISTORY_CAPACITY');return {fingerprint:f,from,to};}
  function retire(e){if(!e.enabled)return;e.enabled=false;inner.retireConnection(e.connection);if(e.binding)e.binding.ended=true;for(const s of sockets)if(s.certificateFingerprint===e.fingerprint)s.destroy();collect(e);}
  function commit(c,o,actor,connection){const e={...c,owner:Object.freeze({...o}),actor,connection,revision:++revision,enabled:true,refs:0,busy:false,binding:null,protocol:null};entries.set(e.fingerprint,e);devices.set(o.device_id,e);seen.add(e.fingerprint);return e.fingerprint;}
  async function device(path,b,e,socket,r){
    const d=parseDeviceRecord(path,b);let binding=e.binding;
    if(path!=='/device/cancel'&&e.busy)fail('DEVICE_REQUEST_BUSY',409);
    if(path!=='/device/session'&&(!binding||binding.session!==d.session||binding.generation!==d.generation||binding.ended))fail('DEVICE_STALE_CONTEXT',409);
    const ownsBusy=path!=='/device/cancel';if(ownsBusy)e.busy=true;
    const call=(p,data)=>forward(inner.origin,'POST',p,{data,headers:{'X-H12-Connection':e.connection}});
    try{
      if(path==='/device/session'){
        const session=await call('/session',{session_id:'wire_'+d.session,generation:d.generation,recording_id:'wire_recording_'+d.session+'_'+d.generation,source:'synthetic_afe_mono',mic_run:true});valid(socket,e,r);
        e.binding={...d,context:{scope:session.scope,recording_id:session.recording_id},frames:0,samples:0,ended:false};return deviceAck(1,d,0,d.target);
      }
      if(path==='/device/cancel'){
        binding.ended=true;await call('/cancel',binding.context);valid(socket,e,r);return deviceAck(4,d);
      }
      if(path==='/device/frame'){
        if(binding.samples+d.count>binding.target)fail('DEVICE_TARGET_OVERRUN');
        const result=await call('/frame',{...binding.context,sequence:d.sequence,sample_count:d.count,tail:d.tail,pcm_base64:d.pcm.toString('base64')});
        valid(socket,e,r);if(e.binding!==binding||binding.ended)fail('DEVICE_STALE_CONTEXT');
        if(result.sequence!==d.sequence||result.accepted_samples!==d.count||result.total_samples!==binding.samples+d.count)fail('INNER_RECEIPT_BINDING');
        binding.samples+=d.count;binding.frames++;return deviceAck(2,d,d.sequence,d.count);
      }
      if(d.samples!==binding.target||d.samples!==binding.samples||d.frames!==binding.frames)fail('DEVICE_FINAL_TOTALS');
      const result=await call('/seal',{...binding.context,sample_count:d.samples,frame_count:d.frames});valid(socket,e,r);if(e.binding!==binding||binding.ended)fail('DEVICE_STALE_CONTEXT');
      binding.ended=true;binding.pcm_sha256=result.pcm_sha256;return deviceAck(3,d,d.frames,d.samples);
    }finally{if(ownsBusy)e.busy=false;}
  }
  const server=https.createServer({ca,cert,key,requestCert:true,rejectUnauthorized:true,minVersion:'TLSv1.2',handshakeTimeout:3000},async(req,res)=>{
    let counted=false,e,r,release,bytes;
    try{
      if(req.socket.remoteAddress!=='127.0.0.1'||req.headers.host!==`127.0.0.1:${server.address().port}`)fail('LOOPBACK_HOST_REQUIRED',403);
      if(active>=LIMITS.requests)fail('REQUEST_CAPACITY',429);active++;counted=true;
      e=entries.get(req.socket.certificateFingerprint);r=e?.revision;valid(req.socket,e,r);release=inner.leaseConnection(e.connection);e.refs++;
      if(req.method!=='POST'||(!routes.has(req.url)&&!deviceRoutes.has(req.url)))fail('ROUTE_NOT_ALLOWED',404);
      if(['x-h12-connection','x-h12-actor','authorization','x-device-id'].some(k=>Object.hasOwn(req.headers,k)))fail('IDENTITY_HEADER_FORBIDDEN',403);
      // The legacy diagnostic JSON client and board wire client must never
      // compete for the same inner session. Mode is immutable for this mapping.
      const protocol=deviceRoutes.has(req.url)?'binary':'json';
      if(e.protocol&&e.protocol!==protocol)fail('MIXED_PROTOCOL_FORBIDDEN',409);
      e.protocol=protocol;
      if(deviceRoutes.has(req.url)){
        if(req.headers['content-type']!=='application/octet-stream')fail('BINARY_CONTENT_TYPE',400);
        bytes=await body(req,LIMITS.rawBody);valid(req.socket,e,r);
        const result=await device(req.url,bytes,e,req.socket,r);valid(req.socket,e,r);
        if(!res.destroyed){res.writeHead(200,{'Content-Type':'application/octet-stream','Content-Length':24,'Connection':req.headers.connection==='keep-alive'?'keep-alive':'close'});res.end(result);}
      }else{
        const data=await jsonBody(req);valid(req.socket,e,r);const result=await forward(inner.origin,'POST',req.url,{data,headers:{'X-H12-Connection':e.connection}});valid(req.socket,e,r);reply(res,200,result);
      }
      record({kind:'authorized_route',path:req.url,revision:r});
    }catch(err){reply(res,err.status??409,{error:err.code??'BOUNDARY_ERROR'});req.resume();}
    finally{bytes?.fill(0);if(release){release();e.refs--;collect(e);}if(counted)active--;}
  });
  server.maxConnections=LIMITS.serverSockets;server.requestTimeout=5000;server.headersTimeout=5000;server.keepAliveTimeout=1000;
  server.on('connection',s=>{sockets.add(s);s.on('close',()=>sockets.delete(s));});
  server.on('secureConnection',s=>{tlsConnections++;const c=s.getPeerCertificate();s.certificateFingerprint=c?.raw?fp(c.raw):null;s.bindingRevision=entries.get(s.certificateFingerprint)?.revision;sockets.add(s);s.on('close',()=>sockets.delete(s));});
  server.on('tlsClientError',err=>record({kind:'tls_rejected',code:err.code??'TLS_ERROR'}));
  try{await new Promise((resolve,reject)=>{server.once('error',reject);server.listen(0,'127.0.0.1',resolve);});}catch(e){await inner.close();throw e;}
  return {origin:`https://127.0.0.1:${server.address().port}`,server,events,
    registerTestCertificate(pem,o,actor){if(closed)fail('BOUNDARY_CLOSED');if(devices.has(o?.device_id)||devices.size>=LIMITS.devices)fail('DEVICE_ALREADY_BOUND_OR_CAPACITY');const c=candidate(pem,o),connection=inner.addSyntheticConnection(o,actor);return commit(c,o,actor,connection);},
    rotate(old,pem,o,actor){const e=entries.get(old);if(closed||!e?.enabled||o?.device_id!==e.owner.device_id||o?.credential_revision===e.owner.credential_revision)fail('ROTATION_INVALID');const c=candidate(pem,o);const connection=inner.addSyntheticConnection(o,actor);retire(e);const next=commit(c,o,actor,connection);record({kind:'mapping_rotated',previous:old,current:next});return next;},
    revoke(f){const e=entries.get(f);if(!e?.enabled)fail('UNKNOWN_ACTIVE_CERTIFICATE');retire(e);record({kind:'mapping_revoked',fingerprint:f});},
    renewTestDevice(pem,o,actor){const old=devices.get(o?.device_id);if(closed||!old||old.enabled||old.owner.credential_revision===o?.credential_revision)fail('RENEWAL_INVALID');const c=candidate(pem,o),connection=inner.addSyntheticConnection(o,actor);return commit(c,o,actor,connection);},
    inspect(f){const e=entries.get(f);return e?{enabled:e.enabled,refs:e.refs,protocol:e.protocol,owner:{...e.owner},state:inner.inspect(e.connection),binding:e.binding?{session:e.binding.session,generation:e.binding.generation,frames:e.binding.frames,samples:e.binding.samples,ended:e.binding.ended,pcm_sha256:e.binding.pcm_sha256??null}:null}:null;},
    stats(){return {activeRequests:active,entries:entries.size,devices:devices.size,seen:seen.size,eventRecords:events.length,sockets:sockets.size,tlsConnections,pool:inner.poolStats()};},
    async close(){closed=true;for(const e of entries.values())retire(e);server.closeAllConnections();for(const s of sockets)s.destroy();await new Promise(resolve=>server.close(resolve));await inner.close();for(let i=0;i<100&&(active||inner.poolStats().refs);i++)await new Promise(resolve=>setTimeout(resolve,5));if(active||inner.poolStats().refs)fail('SHUTDOWN_REQUESTS_PENDING');},
    limits:'Isolated test provisioning. Seen fingerprints capped at64 per process and never evicted; capacity failure is atomic. Production persistence/renewal epoch and real ESP32 TLS await bench acceptance.'};
}
export class TlsTestClient extends DeviceClient {constructor(origin,credentials){super(tlsOrigin(origin).replace(/^https:/,'http:'),'UNUSED_TLS_MAPPING');this.secureOrigin=tlsOrigin(origin);this.credentials=credentials;}async rpc(path,data){return tlsRequest(this.secureOrigin,path,data,this.credentials);}}
export function binaryTlsRequest(origin,path,payload,{ca,cert,key,agent=false}={},headers={}){
  origin=tlsOrigin(origin);if(!deviceRoutes.has(path))fail('ROUTE_NOT_ALLOWED');
  return new Promise((resolve,reject)=>{const req=https.request(origin+path,{method:'POST',ca,cert,key,agent,rejectUnauthorized:true,minVersion:'TLSv1.2',headers:{...headers,'Content-Type':'application/octet-stream','Content-Length':payload.length}},res=>{
    const chunks=[];let n=0;res.on('data',b=>{n+=b.length;if(n>1024){res.destroy(Object.assign(Error('RESPONSE_LIMIT'),{code:'RESPONSE_LIMIT'}));return;}chunks.push(b);});res.on('error',reject);res.on('end',()=>{const result=Buffer.concat(chunks);if(res.statusCode!==200){let error;try{error=JSON.parse(result).error;}catch{}reject(Object.assign(Error(error??'HTTP_ERROR'),{code:error??'HTTP_ERROR',status:res.statusCode}));return;}if(result.length!==24||res.headers['content-type']!=='application/octet-stream'){reject(Object.assign(Error('RECEIPT_LENGTH'),{code:'RECEIPT_LENGTH'}));return;}resolve(result);});
  });req.on('error',reject);req.setTimeout(5000,()=>req.destroy(Object.assign(Error('TLS_TIMEOUT'),{code:'TLS_TIMEOUT'})));req.end(payload);});
}
