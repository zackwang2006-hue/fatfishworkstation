import {stat,open} from 'node:fs/promises';
import {createReadStream} from 'node:fs';
import {join} from 'node:path';
// Only this administrator-owned filename is served. There is no public upload API.
export async function videoRoute(req,res,path,directory){
 if(!['/video-status','/demo-video.mp4'].includes(path))return false;
 const file=join(directory,'media','demo.mp4');let info;
 try{info=await stat(file);if(!info.isFile()||info.size<12)throw Error();const h=await open(file,'r');try{const b=Buffer.alloc(12);await h.read(b,0,12,0);if(b.toString('ascii',4,8)!=='ftyp')throw Error();}finally{await h.close();}}catch{info=null;}
 if(path==='/video-status'){res.writeHead(200,{'Content-Type':'application/json','Cache-Control':'no-store'});res.end(JSON.stringify({available:!!info,...(info?{size:info.size,updated_at:info.mtimeMs}:{})}));return true;}
 if(!info){res.writeHead(404,{'Content-Type':'text/plain; charset=utf-8','Cache-Control':'no-store'});res.end('演示视频制作中');return true;}
 let start=0,end=info.size-1,status=200;
 if(req.headers.range){const m=/^bytes=(\d*)-(\d*)$/.exec(req.headers.range);if(!m||(!m[1]&&!m[2])){res.writeHead(416,{'Content-Range':`bytes */${info.size}`});res.end();return true;}
  if(m[1]){start=Number(m[1]);if(m[2])end=Math.min(end,Number(m[2]));}else start=Math.max(0,info.size-Number(m[2]));
  if(!Number.isSafeInteger(start)||!Number.isSafeInteger(end)||start> end||start>=info.size){res.writeHead(416,{'Content-Range':`bytes */${info.size}`});res.end();return true;}status=206;
 }
 res.writeHead(status,{'Content-Type':'video/mp4','Accept-Ranges':'bytes','Content-Length':end-start+1,'Cache-Control':'no-cache','X-Content-Type-Options':'nosniff',...(status===206?{'Content-Range':`bytes ${start}-${end}/${info.size}`}:{})});
 if(req.method==='HEAD')res.end();else {const stream=createReadStream(file,{start,end});stream.on('error',()=>res.destroy());res.on('close',()=>stream.destroy());stream.pipe(res);}return true;
}
