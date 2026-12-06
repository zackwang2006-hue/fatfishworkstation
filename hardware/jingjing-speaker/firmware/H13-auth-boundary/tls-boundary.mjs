/** Real mutual TLS boundary around the unchanged H12 synthetic voice gateway. Test only. */
import https from 'node:https';
import {createHash,X509Certificate} from 'node:crypto';
import {createGateway} from '../H12-local-voice/gateway.mjs';
import {DeviceClient} from '../H12-local-voice/device-client.mjs';
import {jsonBody,reply,request,fail,exact} from '../H12-local-voice/transport.mjs';
import {voiceId} from '../../../../foundation/contracts/voice.mjs';
const fingerprint=raw=>createHash('sha256').update(raw).digest('hex');
export const certificateFingerprint=pem=>fingerprint(new X509Certificate(pem).raw);
const allowed=new Set(['/session','/frame','/transcribe','/query','/cancel','/disconnect','/reconnect']);
const ownerKeys=['server_id','device_id','epoch','credential_revision'];
export function tlsOrigin(origin){const u=new URL(origin);if(u.protocol!=='https:'||u.hostname!=='127.0.0.1'||!u.port||u.pathname!=='/'||u.search||u.hash||u.username||u.password)fail('TLS_LOOPBACK_ORIGIN_REQUIRED');return u.origin;}
export async function createTlsBoundary({backendOrigin,ca,cert,key,forward=request}){
  const inner=await createGateway({backendOrigin}),entries=new Map(),devices=new Map(),sockets=new Set(),events=[];
  let active=0;
  function valid(socket,entry,revision){
    if(!socket.authorized||!entry||!entry.enabled||entries.get(entry.fingerprint)!==entry||entry.revision!==revision||socket.bindingRevision!==revision)fail('CERTIFICATE_BINDING_REVOKED',403);
    const now=Date.now();if(now<entry.validFrom||now>entry.validTo)fail('CERTIFICATE_VALIDITY',403);
  }
  const server=https.createServer({ca,cert,key,requestCert:true,rejectUnauthorized:true,minVersion:'TLSv1.2',handshakeTimeout:3000},async(req,res)=>{
    let counted=false,entry,revision;
    try{
      if(req.socket.remoteAddress!=='127.0.0.1'||req.headers.host!==`127.0.0.1:${server.address().port}`)fail('LOOPBACK_HOST_REQUIRED',403);
      if(active>=8)fail('REQUEST_CAPACITY',429);active++;counted=true;
      entry=entries.get(req.socket.certificateFingerprint);revision=entry?.revision;
      valid(req.socket,entry,revision);
      if(req.method!=='POST'||!allowed.has(req.url))fail('ROUTE_NOT_ALLOWED',404);
      if(['x-h12-connection','x-h12-actor','authorization','x-device-id'].some(k=>Object.hasOwn(req.headers,k)))fail('IDENTITY_HEADER_FORBIDDEN',403);
      const data=await jsonBody(req);valid(req.socket,entry,revision);
      events.push({kind:'authorized_route',path:req.url,fingerprint:entry.fingerprint,revision});
      const result=await forward(inner.origin,'POST',req.url,{data,headers:{'X-H12-Connection':entry.connection}});
      valid(req.socket,entry,revision);reply(res,200,result);
    }catch(e){
      // A delayed old /session may still reach its private retired connection.
      // It must never share the replacement connection; clear its late state.
      if(entry&&!entry.enabled)inner.rotateSyntheticIdentity(entry.connection,{...entry.owner,credential_revision:'revoked_'+entry.revision},entry.actor);
      reply(res,e.status??409,{error:e.code??'BOUNDARY_ERROR'});req.resume();
    }
    finally{if(counted)active--;}
  });
  server.requestTimeout=5000;server.headersTimeout=5000;server.keepAliveTimeout=1000;
  server.on('connection',s=>{sockets.add(s);s.on('close',()=>sockets.delete(s));});
  server.on('secureConnection',s=>{
    const p=s.getPeerCertificate();s.certificateFingerprint=p?.raw?fingerprint(p.raw):null;
    s.bindingRevision=entries.get(s.certificateFingerprint)?.revision;
    sockets.add(s);s.on('close',()=>sockets.delete(s));
  });
  server.on('tlsClientError',e=>events.push({kind:'tls_rejected',code:e.code??'TLS_ERROR'}));
  try{await new Promise((resolve,reject)=>{server.once('error',reject);server.listen(0,'127.0.0.1',resolve);});}
  catch(e){await inner.close();throw e;}
  function validateOwner(owner){if(!exact(owner,ownerKeys)||!ownerKeys.every(k=>voiceId(owner[k])))fail('OWNER_MAPPING_INVALID');}
  function expireConnections(fp){for(const socket of sockets)if(socket.certificateFingerprint===fp)socket.destroy();}
  function mapCertificate(pem,owner,actor,connection,revision){
    validateOwner(owner);const c=new X509Certificate(pem),fp=fingerprint(c.raw);
    if(c.ca||!c.keyUsage?.includes('1.3.6.1.5.5.7.3.2'))fail('CLIENT_CERTIFICATE_REQUIRED');
    if(entries.has(fp))fail('CERTIFICATE_ALREADY_SEEN');
    const entry={fingerprint:fp,owner:structuredClone(owner),actor,connection,revision,enabled:true,validFrom:Date.parse(c.validFrom),validTo:Date.parse(c.validTo)};
    entries.set(fp,entry);devices.set(owner.device_id,entry);return fp;
  }
  return {origin:`https://127.0.0.1:${server.address().port}`,events,server,
    registerTestCertificate(pem,owner,actor){validateOwner(owner);if(devices.has(owner.device_id))fail('DEVICE_ALREADY_BOUND');
      // Trusted test provisioning API, never an HTTP pairing endpoint.
      const c=new X509Certificate(pem);if(c.ca||!c.keyUsage?.includes('1.3.6.1.5.5.7.3.2')||entries.has(fingerprint(c.raw)))fail('CLIENT_CERTIFICATE_REQUIRED');
      const connection=inner.addSyntheticConnection(owner,actor);return mapCertificate(pem,owner,actor,connection,1);},
    revoke(fp){const e=entries.get(fp);if(!e||!e.enabled)fail('UNKNOWN_ACTIVE_CERTIFICATE');e.enabled=false;e.revision++;
      inner.rotateSyntheticIdentity(e.connection,{...e.owner,credential_revision:'revoked_'+e.revision},e.actor);expireConnections(fp);events.push({kind:'mapping_revoked',fingerprint:fp});},
    rotate(fp,pem,owner,actor){const e=entries.get(fp);validateOwner(owner);const c=new X509Certificate(pem);
      if(!e||!e.enabled||owner.device_id!==e.owner.device_id||owner.credential_revision===e.owner.credential_revision||entries.has(fingerprint(c.raw))||c.ca||!c.keyUsage?.includes('1.3.6.1.5.5.7.3.2'))fail('ROTATION_INVALID');
      // Reserve a distinct connection before changing the active entry. H12's
      // bounded capacity failure leaves the original mapping fully usable.
      const replacement=inner.addSyntheticConnection(owner,actor);
      e.enabled=false;e.revision++;inner.rotateSyntheticIdentity(e.connection,{...e.owner,credential_revision:'revoked_'+e.revision},e.actor);expireConnections(fp);
      const next=mapCertificate(pem,owner,actor,replacement,e.revision+1);events.push({kind:'mapping_rotated',previous:fp,current:next});return next;},
    inspect(fp){const e=entries.get(fp);return e?{enabled:e.enabled,owner:structuredClone(e.owner),state:inner.inspect(e.connection)}:null;},
    async close(){for(const e of entries.values())e.enabled=false;server.closeAllConnections();for(const s of sockets)s.destroy();await new Promise(resolve=>server.close(resolve));await inner.close();},
    limits:'Real TLS certificate verification with explicit test fingerprint mappings. Internal H12 gateway and backend are isolated loopback simulation only; no production pairing or authorization deployment.'};
}

export function tlsRequest(origin,path,data,{ca,cert,key,agent=false}={},extraHeaders={}){
  origin=tlsOrigin(origin);if(typeof path!=='string'||!path.startsWith('/')||path.startsWith('//')||path.includes('://'))fail('INVALID_PATH');
  const payload=Buffer.from(JSON.stringify(data));
  return new Promise((resolve,reject)=>{
    const req=https.request(origin+path,{method:'POST',ca,cert,key,agent,rejectUnauthorized:true,minVersion:'TLSv1.2',headers:{...extraHeaders,'Content-Type':'application/json','Content-Length':payload.length}},res=>{
      const parts=[];let size=0;res.on('data',b=>{size+=b.length;if(size>128*1024){res.destroy(Object.assign(new Error('RESPONSE_LIMIT'),{code:'RESPONSE_LIMIT'}));return;}parts.push(b);});
      res.on('error',reject);res.on('end',()=>{let result;try{result=JSON.parse(Buffer.concat(parts).toString('utf8'));}catch{return reject(Object.assign(new Error('INVALID_RESPONSE'),{code:'INVALID_RESPONSE'}));}
        if(res.statusCode<200||res.statusCode>=300)return reject(Object.assign(new Error(result.error),{code:result.error,status:res.statusCode}));resolve(result);});
    });
    req.setTimeout(5000,()=>req.destroy(Object.assign(new Error('TLS_TIMEOUT'),{code:'TLS_TIMEOUT'})));req.on('error',reject);req.end(payload);
  });
}
export class TlsTestClient extends DeviceClient {
  constructor(origin,credentials){
    // Parent constructor only validates/stores an address. All RPC uses the
    // virtual override below; no plaintext request is sent to this sentinel.
    super(tlsOrigin(origin).replace(/^https:/,'http:'),'UNUSED_TLS_MAPPING');
    this.secureOrigin=tlsOrigin(origin);this.credentials=credentials;
  }
  async rpc(path,data){return tlsRequest(this.secureOrigin,path,data,this.credentials);}
}
