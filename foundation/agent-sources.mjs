import {request as httpRequest} from 'node:http';
import {request as httpsRequest} from 'node:https';
import {lookup} from 'node:dns/promises';
import {isIP} from 'node:net';
import {open,lstat} from 'node:fs/promises';
import {createHash} from 'node:crypto';
import {spawn} from 'node:child_process';
import {fileURLToPath} from 'node:url';

export class SourceError extends Error {constructor(code){super(code);this.code=code;}}
const fail=code=>{throw new SourceError(code);};
const MAX_BYTES=8*1024*1024;
const title=value=>Array.from(String(value??'')).slice(0,128).join('');
function aborted(signal){if(signal?.aborted)fail(signal.reason?.name==='TimeoutError'?'SOURCE_TIMEOUT':'SOURCE_CANCELLED');}

export function isPublicAddress(address){
  if(isIP(address)===4){const p=address.split('.').map(Number),[a,b]=p;return !(a===0||a===10||a===127||a>=224||(a===100&&b>=64&&b<=127)||(a===169&&b===254)||(a===172&&b>=16&&b<=31)||(a===192&&(b===0||b===168||b===2))||(a===198&&(b===18||b===19||b===51))||(a===203&&b===0&&p[2]===113));}
  if(isIP(address)===6){const a=address.toLowerCase(),second=parseInt(a.split(':')[1]||'0',16);return /^[23][0-9a-f]{3}:/.test(a)&&!(a.startsWith('2001:')&&(second<=0x1ff||second===0xdb8))&&!/^(2002|3ffe|3fff):/.test(a);}
  return false;
}
export function sourceUrl(value){
  let url;try{url=new URL(value);}catch{fail('SOURCE_URL_INVALID');}
  if(typeof value!=='string'||value.length>4096||!['http:','https:'].includes(url.protocol)||url.username||url.password||url.port&&!['80','443'].includes(url.port))fail('SOURCE_URL_INVALID');
  url.hash='';const host=url.hostname.replace(/^\[|\]$/g,'');
  if(!host||host.endsWith('.')||(!isIP(host)&&(!host.includes('.')||/\.(localhost|local|internal|test|invalid)$/i.test(host))))fail('SOURCE_ADDRESS_BLOCKED');
  if(isIP(host)&&!isPublicAddress(host))fail('SOURCE_ADDRESS_BLOCKED');
  return url;
}

function extract(bytes,kind,encoding,signal){
  return new Promise((resolve,reject)=>{
    aborted(signal);const child=spawn(process.env.JINGJING_PYTHON||(process.platform==='win32'?'python':'python3'),[fileURLToPath(new URL('./agent-source-helper.py',import.meta.url)),kind,encoding],{shell:false,windowsHide:true,stdio:['pipe','pipe','pipe'],env:{...process.env,PYTHONUTF8:'1',PYTHONIOENCODING:'utf-8'}});
    let size=0,settled=false;const parts=[];
    const finish=(error,value)=>{if(settled)return;settled=true;signal?.removeEventListener('abort',abort);clearTimeout(timer);if(error){child.kill();reject(error);}else resolve(value);};
    const abort=()=>finish(new SourceError(signal?.reason?.name==='TimeoutError'?'SOURCE_TIMEOUT':'SOURCE_CANCELLED'));
    const timer=setTimeout(()=>finish(new SourceError('SOURCE_TIMEOUT')),15000);signal?.addEventListener('abort',abort,{once:true});
    child.on('error',()=>finish(new SourceError('SOURCE_PARSER_UNAVAILABLE')));child.stdin.on('error',()=>{});child.stderr.on('data',()=>{});
    child.stdout.on('data',part=>{size+=part.length;if(size>128*1024)finish(new SourceError('SOURCE_TEXT_TOO_LARGE'));else parts.push(part);});
    child.on('close',code=>{try{const v=JSON.parse(Buffer.concat(parts).toString('utf8'));if(code!==0||v.error||typeof v.text!=='string')finish(new SourceError(/^SOURCE_[A-Z_]+$/.test(v.error)?v.error:'SOURCE_PARSE_FAILED'));else if(Buffer.byteLength(v.text)>65536||Buffer.byteLength(JSON.stringify(v))>56000)finish(new SourceError('SOURCE_TEXT_TOO_LARGE'));else finish(null,v);}catch{finish(new SourceError('SOURCE_PARSE_FAILED'));}});
    child.stdin.end(bytes);if(signal?.aborted)abort();
  });
}
function documentKind(type,bytes){
  if(bytes.subarray(0,5).toString()==='%PDF-')return {kind:'pdf',encoding:'utf-8'};
  if(type.startsWith('application/pdf'))fail('SOURCE_TYPE_UNSUPPORTED');
  if(!/^(text\/(html|plain|markdown|csv)|application\/xhtml\+xml)(?:;|$)/i.test(type))fail('SOURCE_TYPE_UNSUPPORTED');
  const encoding=/charset\s*=\s*["']?([^;\s"']+)/i.exec(type)?.[1]?.toLowerCase()??'utf-8-sig';
  return {kind:/html/i.test(type)?'html':'text',encoding};
}
export function createAgentSources({lookupImpl=lookup,requestImpl}={}) {
  async function resolved(host,signal){
    if(isIP(host))return [{address:host,family:isIP(host)}];
    let onAbort;try{return await Promise.race([lookupImpl(host,{all:true,verbatim:true}),new Promise((_,reject)=>{onAbort=()=>reject(new SourceError(signal.reason?.name==='TimeoutError'?'SOURCE_TIMEOUT':'SOURCE_CANCELLED'));signal.addEventListener('abort',onAbort,{once:true});if(signal.aborted)onAbort();})]);}finally{if(onAbort)signal.removeEventListener('abort',onAbort);}
  }
  async function readUrl({url:input,signal}){
    const combined=signal?AbortSignal.any([signal,AbortSignal.timeout(18000)]):AbortSignal.timeout(18000);
    try{
      let url=sourceUrl(input);const visited=new Set();
      for(let redirects=0;redirects<=3;redirects++){
        aborted(combined);if(visited.has(url.href))fail('SOURCE_REDIRECT_LIMIT');visited.add(url.href);
        const host=url.hostname.replace(/^\[|\]$/g,'');
        const answers=await resolved(host,combined);
        if(!Array.isArray(answers)||!answers.length||answers.some(a=>!isPublicAddress(a.address)||isIP(a.address)!==a.family))fail('SOURCE_ADDRESS_BLOCKED');
        // Pin the validated address to this connection. Host and TLS SNI remain
        // the requested public hostname; DNS is never consulted again by HTTP.
        const pinned=answers[0],response=await new Promise((resolve,reject)=>{
          const request=(requestImpl??(url.protocol==='https:'?httpsRequest:httpRequest))(url,{method:'GET',agent:false,signal:combined,headers:{Accept:'text/html,text/plain,application/pdf;q=0.9','Accept-Encoding':'identity','User-Agent':'JingjingSourceReader/0.6'},lookup:(_host,options,callback)=>options?.all?callback(null,[pinned]):callback(null,pinned.address,pinned.family)},resolve);
          request.on('error',reject);request.end();
        });
        if([301,302,303,307,308].includes(response.statusCode)){response.destroy();if(redirects===3||typeof response.headers.location!=='string')fail('SOURCE_REDIRECT_LIMIT');const next=sourceUrl(new URL(response.headers.location,url).href);if(url.protocol==='https:'&&next.protocol!=='https:')fail('SOURCE_REDIRECT_BLOCKED');url=next;continue;}
        if(response.statusCode!==200){response.destroy();fail('SOURCE_HTTP_FAILED');}
        if(response.headers['content-encoding']&&!/^identity$/i.test(response.headers['content-encoding'])){response.destroy();fail('SOURCE_ENCODING_UNSUPPORTED');}
        if(Number(response.headers['content-length']??0)>MAX_BYTES){response.destroy();fail('SOURCE_TOO_LARGE');}
        const parts=[];let size=0;for await(const part of response){aborted(combined);size+=part.length;if(size>MAX_BYTES){response.destroy();fail('SOURCE_TOO_LARGE');}parts.push(part);}
        const bytes=Buffer.concat(parts),{kind,encoding}=documentKind(String(response.headers['content-type']??''),bytes),result=await extract(bytes,kind,encoding,combined);
        return {locator:url.href,title:title(result.title||url.hostname),text:result.text,fetched_at:Date.now()};
      }
      fail('SOURCE_REDIRECT_LIMIT');
    }catch(error){aborted(combined);if(error instanceof SourceError)throw error;fail('SOURCE_FETCH_FAILED');}
  }
  async function readAttachment({attachment,signal}){
    aborted(signal);let handle;
    try{
      const {path,metadata:m}=attachment;if(!m||!/^([a-f0-9]{64})$/.test(m.id))fail('SOURCE_ATTACHMENT_INVALID');
      const stat=await lstat(path);if(!stat.isFile()||stat.isSymbolicLink()||stat.size!==m.size||stat.size>MAX_BYTES)fail('SOURCE_TOO_LARGE');
      handle=await open(path,'r');const current=await handle.stat();if(current.size!==stat.size||current.ino!==stat.ino)fail('SOURCE_ATTACHMENT_CHANGED');
      // Read no more than the declared bound, even if an administrator replaced
      // or grew the immutable object during this read.
      const buffer=Buffer.alloc(stat.size+1);let offset=0;while(offset<buffer.length){aborted(signal);const r=await handle.read(buffer,offset,buffer.length-offset,offset);if(!r.bytesRead)break;offset+=r.bytesRead;}
      if(offset!==stat.size)fail('SOURCE_ATTACHMENT_CHANGED');const bytes=buffer.subarray(0,offset);if(createHash('sha256').update(bytes).digest('hex')!==m.id)fail('SOURCE_ATTACHMENT_CHANGED');
      const {kind,encoding}=documentKind(m.mime,bytes),result=await extract(bytes,kind,encoding,signal);
      return {locator:m.id,title:title(result.title||m.filename),text:result.text,fetched_at:Date.now()};
    }catch(error){aborted(signal);if(error instanceof SourceError)throw error;fail('SOURCE_ATTACHMENT_UNAVAILABLE');}finally{await handle?.close();}
  }
  return {readUrl,readAttachment};
}
