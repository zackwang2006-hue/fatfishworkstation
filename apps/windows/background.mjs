import {readFile,stat} from 'node:fs/promises';
import {extname} from 'node:path';
import {AtomicJsonStorage} from './shared.mjs';
const policy="default-src 'none'; style-src 'unsafe-inline'; img-src data:; script-src 'none'; connect-src 'none'; frame-src 'none'; object-src 'none'; base-uri 'none'; form-action 'none'";
export function backgroundDocument(file){
  if(!file)return '';
  const head=`<meta http-equiv="Content-Security-Policy" content="${policy}"><meta name="referrer" content="no-referrer"><style>html,body{margin:0;width:100%;height:100%;overflow:hidden}img{width:100%;height:100%;object-fit:cover}</style>`;
  return head+(file.mime==='text/html'?file.content:`<img alt="" src="data:${file.mime};base64,${file.content}">`);
}
export class Background {
  constructor(path){this.storage=new AtomicJsonStorage(path);}
  async load(){return backgroundDocument(await this.storage.load());}
  async clear(){await this.storage.save(null);return '';}
  async import(path){
    const type=extname(path).toLowerCase(),mime={'.jpg':'image/jpeg','.jpeg':'image/jpeg','.png':'image/png','.gif':'image/gif','.webp':'image/webp','.html':'text/html','.htm':'text/html'}[type];
    if(!mime)throw Error('UNSUPPORTED_BACKGROUND');if((await stat(path)).size>8*1024*1024)throw Error('BACKGROUND_TOO_LARGE');
    const bytes=await readFile(path);if(bytes.length>8*1024*1024)throw Error('BACKGROUND_TOO_LARGE');
    const file={mime,content:bytes.toString(mime==='text/html'?'utf8':'base64')};await this.storage.save(file);return backgroundDocument(file);
  }
}
