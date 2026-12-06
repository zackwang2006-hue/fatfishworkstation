import {chromium} from '../ops/evidence/private/web-tools/node_modules/playwright-core/index.mjs';
import assert from 'node:assert/strict';import {mkdir,mkdtemp,writeFile} from 'node:fs/promises';import {resolve,join} from 'node:path';
import {createDemo} from '../apps/web-demo/server.mjs';
const out=resolve('ops/evidence/web-browser');await mkdir(out,{recursive:true});const directory=await mkdtemp(join(out,'private-'));const demo=await createDemo({directory});await new Promise(r=>demo.server.listen(0,'127.0.0.1',r));
let browser,error;const checks={},errors=[];
try{
 browser=await chromium.launch({headless:true,executablePath:'C:/Users/27726/AppData/Local/ms-playwright/chromium_headless_shell-1243/chrome-headless-shell-win64/chrome-headless-shell.exe'});
 const page=await browser.newPage({viewport:{width:1440,height:1000}});page.on('pageerror',e=>errors.push(e.message));
 await page.goto(`http://127.0.0.1:${demo.server.address().port}`);await page.locator('#start').click();await page.waitForFunction(()=>!document.querySelector('#send').disabled);
 await page.locator('#send').click();await page.getByRole('button',{name:'确认执行',exact:true}).waitFor({timeout:190000});
 await page.locator('#proposals details[data-source] summary').first().click();assert((await page.locator('#proposals details[data-source] pre').first().textContent()).includes('虚构演示'));
 await page.waitForTimeout(2000);assert(await page.locator('#proposals details[data-source]').first().getAttribute('open')!==null);checks.full_sources_and_poll_preserves_expansion=true;
 await page.getByRole('button',{name:'确认执行',exact:true}).click();await page.getByRole('button',{name:'标记完成',exact:true}).waitFor();
 const before=await page.evaluate(()=>fetch('/state').then(r=>r.json()));assert.equal(before.records.length,1);
 await page.locator('#input').fill('刚才的活动叫什么名字？只回答名称，不生成草案，不修改记录。');await page.locator('#send').click();await page.waitForFunction(()=>document.querySelector('#send').disabled===false,{},{timeout:190000});
 const after=await page.evaluate(()=>fetch('/state').then(r=>r.json()));assert.equal(after.conversation_id,before.conversation_id);assert.equal(new Set(after.messages.map(m=>m.conversation_id)).size,1);assert(after.messages.filter(m=>m.role==='assistant').at(-1).text.includes('鲸鲸分享会'));assert.equal(after.records.length,1);checks.real_continuous_conversation=true;
 await page.getByRole('button',{name:'标记完成',exact:true}).click();await page.waitForFunction(()=>document.querySelector('#events').textContent.includes('✓'));
 await page.reload();await page.waitForFunction(()=>document.querySelector('#status').textContent.includes('恢复'));assert((await page.locator('#chat').textContent()).includes('鲸鲸分享会'));checks.reload_resumes_session=true;
 await page.evaluate(()=>scrollTo(0,0));await page.screenshot({path:join(out,'desktop.png'),fullPage:true});await page.setViewportSize({width:390,height:844});await page.screenshot({path:join(out,'mobile.png'),fullPage:true});assert(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth));checks.mobile_no_horizontal_overflow=true;
 assert.equal(errors.length,0);checks.no_browser_script_errors=true;
}catch(e){error=e.message;}finally{await browser?.close();await demo.close();const report={passed:!error,error,checks,headless_shell:true,native_ui:false,real_model:true,errors};await writeFile(join(out,'result-'+Date.now()+'.json'),JSON.stringify(report,null,2));console.log(JSON.stringify(report));if(error)process.exitCode=1;}
