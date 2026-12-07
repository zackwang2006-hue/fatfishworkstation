import {chromium} from '../ops/evidence/private/web-tools/node_modules/playwright-core/index.mjs';
import {mkdir,writeFile,readFile} from 'node:fs/promises';
import {createHash} from 'node:crypto';
import assert from 'node:assert/strict';
const origin='https://106.52.92.29:8443',dir='ops/evidence/demo-video-20261207';
await mkdir(dir,{recursive:true});
const local=await readFile('deliverables/demo-video-20261207/jingjing-demo.mp4');
const remote=Buffer.from(await (await fetch(origin+'/demo-video.mp4')).arrayBuffer());
assert.equal(createHash('sha256').update(remote).digest('hex'),createHash('sha256').update(local).digest('hex'));
const range=await fetch(origin+'/demo-video.mp4',{headers:{Range:'bytes=0-1023'}});assert.equal(range.status,206);assert.equal((await range.arrayBuffer()).byteLength,1024);
const browser=await chromium.launch({headless:true,executablePath:'C:/Users/27726/AppData/Local/ms-playwright/chromium_headless_shell-1243/chrome-headless-shell-win64/chrome-headless-shell.exe'});
const context=await browser.newContext({viewport:{width:1440,height:1000}});const page=await context.newPage();const errors=[];page.on('pageerror',e=>errors.push(e.message));
try{
 await page.goto(origin+'/video');await page.waitForFunction(()=>{const v=document.querySelector('video');return v&&v.readyState>=1&&v.duration>0;});
 const duration=await page.locator('video').evaluate(v=>v.duration);
 await page.locator('video').evaluate(async v=>{v.muted=true;await v.play();});await page.waitForTimeout(2000);
 assert(await page.locator('video').evaluate(v=>v.currentTime>0&&!v.paused));
 await page.locator('video').evaluate(v=>{v.currentTime=v.duration*.65;});await page.waitForTimeout(1800);
 assert(await page.locator('video').evaluate(v=>v.currentTime>=v.duration*.65&&v.error===null));
 await page.screenshot({path:dir+'/published-desktop.png'});await page.setViewportSize({width:390,height:844});await page.waitForTimeout(500);
 assert(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth));await page.screenshot({path:dir+'/published-mobile.png'});
 assert.equal(errors.length,0);const result={passed:true,duration,bytes:local.length,sha256:createHash('sha256').update(local).digest('hex'),playback:true,seek:true,range:true,download_hash_match:true,mobile_no_overflow:true,errors};await writeFile(dir+'/publication.json',JSON.stringify(result,null,2));console.log(JSON.stringify(result));
}finally{await context.close();await browser.close();}
