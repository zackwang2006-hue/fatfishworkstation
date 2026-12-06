import {readFile} from 'node:fs/promises';
import {fileURLToPath} from 'node:url';
const windows=new URL('../windows/',import.meta.url);
const mime={html:'text/html',js:'text/javascript',mjs:'text/javascript',css:'text/css',json:'application/json',png:'image/png',jpg:'image/jpeg',txt:'text/plain'};
export async function desktopStatic(path,res){
 if(!path.startsWith('/desktop/'))return false;
 const name=path.slice(9);
 if(!/^(ui\/[a-zA-Z0-9_.-]+|assets\/(?:icon.png|avatar\/[a-zA-Z0-9_./-]+|avatar-runtime\/[a-zA-Z0-9_.-]+))$/.test(name)||name.split('/').includes('..'))return false;
 let bytes;try{bytes=await readFile(fileURLToPath(new URL(name,windows)));}catch{return false;}
 if(name==='ui/index.html')bytes=Buffer.from(bytes.toString().replace("connect-src 'none'","connect-src 'self'").replace('frame-src about: data:',"frame-src 'self' about: data:").replace('</head>','<link rel="stylesheet" href="/desktop-web.css"><script src="/desktop-bridge.js"></script></head>').replace('WINDOWS · 候选版 0.8C2A7','WEB · Windows 正式界面适配').replace('<section id="content">','<p class="web-scope">独立体验会话 · 数据保存在演示服务器，关闭浏览器后不会离线可用。系统通知、后台唤醒与桌面置顶请使用客户端。</p><section id="content">'));
 if(name==='ui/companion.html')bytes=Buffer.from(bytes.toString().replace('</head>','<script src="/companion-bridge.js"></script></head>').replace('鲸鲸 · 拖动这里','鲸鲸 · 工作台数字人').replace('<nav aria-label="悬浮窗设置">','<nav hidden aria-label="悬浮窗设置">'));
 // Keep renderers shared; only correct storage terminology for this hosted session.
 if(name.startsWith('ui/')&&/\.(js|html)$/.test(name))bytes=Buffer.from(bytes.toString().replaceAll('已通过系统加密保存','身份由体验服务器保管').replaceAll('本机','体验会话').replaceAll('桌面连接暂不可用，请重新打开应用。','体验连接暂不可用，请检查网络或重新进入。').replaceAll('不连接服务器也能写。停笔后自动保存在这台电脑。','停笔后保存到独立体验会话。网页需要保持联网。').replaceAll('离线时显示上次同步的内容。','网页体验需要联网。').replaceAll('断网后仍可查看已同步内容。','本次会话有效期内可以继续查看。').replaceAll('已缓存文件可离线通过系统应用打开。','网页图片可在记录中预览；原文件下载尚未接入。').replaceAll("function settings() {","function settings() { if(window.renderWebSettings){window.renderWebSettings($('content'),snapshot,act);return;}"));
 res.writeHead(200,{'Content-Type':(mime[name.split('.').pop()]??'application/octet-stream')+'; charset=utf-8','Cache-Control':'no-cache','X-Content-Type-Options':'nosniff','X-Frame-Options':'SAMEORIGIN'});res.end(bytes);return true;
}
