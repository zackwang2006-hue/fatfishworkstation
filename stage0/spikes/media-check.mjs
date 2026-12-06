import {chromium} from 'playwright';import fs from 'node:fs';
const b=await chromium.launch({channel:'msedge',headless:true});const p=await b.newPage({viewport:{width:1000,height:950}});const errors=[];p.on('pageerror',e=>errors.push(e.message));
await p.goto('http://127.0.0.1:4173/media-probe.html',{waitUntil:'domcontentloaded',timeout:30000});
try{await p.waitForFunction(()=>window.probe?.model!=='loading'&&window.probe?.wallpaper!=='loading',{},{timeout:60000});}catch{}
const result=await p.evaluate(()=>({...window.probe,breach:document.body.dataset.wallpaperBreach||null,renderer:document.querySelector('canvas')?.getContext('webgl2')?.getParameter(7937)||null}));
await p.screenshot({path:'evidence/media-probe.png',fullPage:true});await b.close();fs.writeFileSync('evidence/media-probe.json',JSON.stringify({result,errors,scope:'Windows headless Edge; no Android hardware test'},null,2));console.log(JSON.stringify({result,errors}));
