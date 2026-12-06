import assert from 'node:assert/strict';import {readFile,writeFile} from 'node:fs/promises';import https from 'node:https';import {join} from 'node:path';import {setTimeout as delay} from 'node:timers/promises';
export async function runShellNative({window,controller,config,dialog}){
 const js=s=>window.webContents.executeJavaScript(s),checks=[];const check=(x,n)=>{assert(x,n);checks.push(n);};
 const invoke=async(a,p)=>{const r=await js(`window.whale.invoke(${JSON.stringify(a)},${JSON.stringify(p??{})})`);assert(r.ok,r.error);return r.data;};
 const ca=await readFile(config.ca);controller.fetcher=(url,options={})=>new Promise((ok,bad)=>{const req=https.request(url,{method:options.method??'GET',ca,headers:options.headers},res=>{let bytes='';res.on('data',c=>bytes+=c);res.on('end',()=>ok(new Response(bytes,{status:res.statusCode})));});req.on('error',bad);req.end(options.body);});
 await invoke('settings',{baseUrl:config.baseUrl});await js("page='设置';tab='连接与外观';render()");
 await js(`(()=>{const input=document.querySelector('[aria-label="邀请代码"]');input.value=${JSON.stringify(config.code)};input.dispatchEvent(new Event('input'));[...document.querySelectorAll('#content button')].find(b=>b.textContent==='确认配对').click();})()`);
 check(await js("document.getElementById('confirm').open"),'pair requires explicit confirmation');await js("document.getElementById('confirm-ok').click()");
 for(let i=0;i<100&&!controller.vault.info(config.baseUrl).configured;i++)await delay(100);
 check(controller.vault.info(config.baseUrl).configured,'pair via actual settings UI');const original=controller.vault.token(config.baseUrl),id=controller.vault.info(config.baseUrl).id;
 await invoke('connectionAction',{action:'renew'});check(controller.vault.token(config.baseUrl)===original&&controller.vault.info(config.baseUrl).id===id,'renew retains credential identity');await invoke('sync');await invoke('saveRecord',{title:'离线保留验收记录'});await invoke('sync');
 await js('refresh()');await delay(350);await writeFile(join(config.outputPath,'windows-connection.png'),(await window.webContents.capturePage()).toPNG());
 for(const name of ['首页','新对话','随手记','日程计划','人生地图','账单','我的成就','设置']){await js(`[...document.querySelectorAll('#navigation button')].find(b=>b.textContent.includes(${JSON.stringify(name)})).click()`);await delay(250);check(await js(`document.getElementById('page-title').textContent===${JSON.stringify(name)}`),'navigation '+name);}
 dialog.showOpenDialog=async()=>({canceled:false,filePaths:[config.wallpaper]});await js("act('chooseBackground')");await delay(400);
 check(await js("document.getElementById('wallpaper').getAttribute('sandbox')===''"),'background opaque sandbox');check(await js("typeof window.wallpaperAttack==='undefined'"),'HTML script cannot mutate parent');check(await js("(()=>{try{return !document.getElementById('wallpaper').contentDocument}catch{return true}})()"),'background cannot share parent origin');
 check(await js("typeof require==='undefined'"),'renderer has no node');
 await js("page='首页';tab='概览';render()");await delay(300);await writeFile(join(config.outputPath,'windows-home.png'),(await window.webContents.capturePage()).toPNG());
 window.setSize(980,720);await invoke('settings',{theme:'mist'});await js("page='新对话';tab='概览';render()");await delay(500);await writeFile(join(config.outputPath,'windows-chat-compact.png'),(await window.webContents.capturePage()).toPNG());check(await js('document.documentElement.scrollWidth<=window.innerWidth'),'compact width no horizontal overflow');
 await invoke('clearBackground');const before=controller.snapshot().records;controller.fetcher=async()=>{throw Error('OFFLINE');};check(!(await js("window.whale.invoke('sync')")).ok,'offline reports failure');check(JSON.stringify(controller.snapshot().records)===JSON.stringify(before),'offline preserves visible cache');
 await writeFile(join(config.outputPath,'native.json'),JSON.stringify({passed:true,checks,real_tls_fixture:true,public_server_tested:false},null,2));
}
