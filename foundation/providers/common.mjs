/** Public provider failures never contain upstream bodies, URLs or credentials. */
export class ProviderError extends Error {
  constructor(code, retryable=false) { super(code); this.name='ProviderError'; this.code=code; this.retryable=retryable; }
}
export const problem=(code,retryable=false)=>new ProviderError(code,retryable);
export const fail=(code,retryable=false)=>{throw problem(code,retryable);};
export function usage(value) {
  if(!value||typeof value!=='object')return null;
  const result={};
  for(const [to,keys] of Object.entries({input_tokens:['input_tokens','prompt_tokens','inputTokens'],output_tokens:['output_tokens','completion_tokens','outputTokens'],total_tokens:['total_tokens','totalTokens']})) {
    const n=keys.map(k=>value[k]).find(n=>Number.isSafeInteger(n)&&n>=0);if(n!==undefined)result[to]=n;
  }
  return Object.keys(result).length?result:null;
}
export function normalizeFailure(error,signal) {
  if(error instanceof ProviderError)return error;
  if(signal?.aborted)return problem(signal.reason?.name==='TimeoutError'?'PROVIDER_TIMEOUT':'PROVIDER_CANCELLED',signal.reason?.name==='TimeoutError');
  return problem('PROVIDER_UNAVAILABLE',true);
}
export function requestSignal(signal,timeout) { return signal?AbortSignal.any([signal,AbortSignal.timeout(timeout)]):AbortSignal.timeout(timeout); }
export async function limitedJson(response,maxBytes=1024*1024) {
  let bytes=0;const parts=[];
  for await(const part of response.body??[]){bytes+=part.length;if(bytes>maxBytes){await response.body?.cancel().catch(()=>{});fail('PROVIDER_RESPONSE_TOO_LARGE');}parts.push(part);}
  try{return JSON.parse(Buffer.concat(parts).toString('utf8'));}catch{fail('PROVIDER_PROTOCOL_ERROR');}
}
/** SSE frames may split UTF-8 characters, CRLF boundaries and multi-line data. */
export async function* sse(body,{maxFrameBytes=256*1024,maxBytes=4*1024*1024,signal}={}) {
  if(!body)fail('PROVIDER_PROTOCOL_ERROR');
  const decoder=new TextDecoder('utf-8',{fatal:true});let buffer='',data=[],frameBytes=0,total=0;
  const consume=line=>{
    if(line.endsWith('\r'))line=line.slice(0,-1);
    if(line===''){const value=data.length?data.join('\n'):null;data=[];frameBytes=0;return value;}
    frameBytes+=Buffer.byteLength(line,'utf8');if(frameBytes>maxFrameBytes)fail('PROVIDER_RESPONSE_TOO_LARGE');
    if(line.startsWith('data:'))data.push(line.slice(5).replace(/^ /,''));return null;
  };
  for await(const chunk of body){
    if(signal?.aborted)throw normalizeFailure(null,signal);total+=chunk.length;if(total>maxBytes)fail('PROVIDER_RESPONSE_TOO_LARGE');
    try{buffer+=decoder.decode(chunk,{stream:true});}catch{fail('PROVIDER_PROTOCOL_ERROR');}
    let i;while((i=buffer.indexOf('\n'))>=0){const out=consume(buffer.slice(0,i));buffer=buffer.slice(i+1);if(out!==null)yield out;}
    if(Buffer.byteLength(buffer,'utf8')>maxFrameBytes)fail('PROVIDER_RESPONSE_TOO_LARGE');
  }
  try{buffer+=decoder.decode();}catch{fail('PROVIDER_PROTOCOL_ERROR');}
  // A final unterminated frame is not silently interpreted as a successful finish.
  if(buffer.trim()||data.length)fail('PROVIDER_STREAM_INTERRUPTED',true);
}
