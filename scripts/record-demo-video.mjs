import {chromium} from '../ops/evidence/private/web-tools/node_modules/playwright-core/index.mjs';
import {mkdir,writeFile} from 'node:fs/promises';import {resolve,join} from 'node:path';import assert from 'node:assert/strict';
const directory=resolve('ops/evidence/demo-video-20261207','take-'+Date.now());await mkdir(directory,{recursive:true});
const browser=await chromium.launch({headless:true,executablePath:'C:/Users/27726/AppData/Local/ms-playwright/chromium_headless_shell-1243/chrome-headless-shell-win64/chrome-headless-shell.exe'});
const context=await browser.newContext({viewport:{width:1600,height:900},recordVideo:{dir:directory,size:{width:1600,height:900}},locale:'zh-CN',timezoneId:'Asia/Shanghai'});
const started=Date.now(),page=await context.newPage(),segments=[],errors=[],checks={};let current,error;
page.on('pageerror',e=>errors.push(e.message));
const mark=(name,caption,maxSeconds=12)=>{const now=(Date.now()-started)/1000;if(current){current.end=now;segments.push(current);}current={name,caption,start:now,maxSeconds};};
const pause=ms=>page.waitForTimeout(ms);
async function click(locator){await locator.scrollIntoViewIfNeeded();const box=await locator.boundingBox();if(box)await page.evaluate(({x,y})=>{const ring=document.createElement('div');Object.assign(ring.style,{position:'fixed',left:x-20+'px',top:y-20+'px',width:'40px',height:'40px',border:'3px solid #f7cd71',borderRadius:'50%',pointerEvents:'none',zIndex:'2147483647',boxShadow:'0 0 20px #f7cd7166'});document.body.append(ring);setTimeout(()=>ring.remove(),850);},{x:box.x+box.width/2,y:box.y+box.height/2});await pause(300);await locator.click();}
const nav=async name=>{await click(page.locator('#navigation button').filter({hasText:name}));await pause(900);};
const state=()=>page.evaluate(()=>fetch('/state').then(r=>r.json()));
async function until(predicate){for(let n=0;n<240;n++){const s=await state();if(predicate(s))return s;const latest=s.runs?.at(-1);if(latest?.status==='failed')throw Error('MODEL_FAILED:'+latest.error?.code);await pause(750);}throw Error('MODEL_TIMEOUT');}
async function reviewAndConfirm(index){
 await page.getByRole('button',{name:'查看完整草案与来源',exact:true}).nth(index).waitFor({timeout:30000});
 mark(index?'review-change':'review','核对完整草案与原始来源；确认之前，日程尚未改变。',14);
 await click(page.getByRole('button',{name:'查看完整草案与来源',exact:true}).nth(index));await page.getByRole('button',{name:'确认全部操作',exact:true}).waitFor();
 await click(page.locator('.agent-review summary').filter({hasText:'查看实际来源全文'}).first());await pause(2800);
 await page.locator('.agent-review .record-preview').last().scrollIntoViewIfNeeded();await pause(3300);
 await page.screenshot({path:join(directory,`review-${index}.png`)});
 mark(index?'confirm-change':'confirm','点击「确认全部操作」，鲸鲸才执行这次安排。',6);
 await click(page.getByRole('button',{name:'确认全部操作',exact:true}));await pause(2000);
}
try{
 mark('entry','鲸鲸工作台｜把日常安排交给你的 AI 秘书',6);
 await page.goto('https://106.52.92.29:8443/');await page.getByRole('button',{name:'进入工作台'}).waitFor();await pause(1600);await click(page.getByRole('button',{name:'进入工作台'}));await page.getByRole('button',{name:'打开日程计划',exact:true}).waitFor();await pause(1800);
 mark('chat-input','① 聊天安排日程：说清活动时间、报名截止和提醒。',15);
 await nav('新对话');await click(page.getByRole('button',{name:'＋ 新对话',exact:true}));await page.getByLabel('服务器模型').selectOption('deepseek-main');
 const input=page.getByLabel('聊天消息',{exact:true});await input.pressSequentially('帮我安排鲸鲸分享会：2026年12月9日14:00—15:00，线上参加；报名截止12月8日18:00。都是北京时间，活动和报名截止都提前60分钟提醒。请生成日程草案。',{delay:45});await pause(1600);
 await click(page.getByRole('button',{name:'发送',exact:true}));
 mark('ai-wait','鲸鲸正在提取活动信息，整理时间与关键节点。（等待片段加速）',5);
 const proposed=await until(s=>s.proposals?.some(p=>p.status==='pending'));assert.equal(proposed.records.length,0);checks.no_write_before_confirmation=true;
 await until(s=>s.runs.every(r=>['completed','failed','cancelled','interrupted'].includes(r.status)));await pause(2000);
 await reviewAndConfirm(0);const created=await until(s=>s.records.some(r=>r.event));const event=created.records.find(r=>r.event);assert(event.event.checkpoints.some(p=>p.kind==='registration_deadline'));checks.first_confirmed=true;
 mark('schedule','② 日程已落地：活动与报名截止，分别显示在时间线上。',10);
 await nav('日程计划');await page.locator('#content').scrollIntoViewIfNeeded();await pause(4800);await page.screenshot({path:join(directory,'schedule-created.png')});
 mark('speaker','③ 虚拟音箱协同：文字指令送入同一个鲸鲸对话。',13);
 await click(page.getByRole('button',{name:'虚拟音箱',exact:true}));await pause(1200);await page.getByLabel('音箱文字指令').pressSequentially('把刚才的鲸鲸分享会改为12月9日15:00—16:00，报名截止和提醒保持不变。请生成修改草案。',{delay:50});await pause(1700);await click(page.getByRole('button',{name:'送入鲸鲸对话'}));await input.waitFor();assert((await input.inputValue()).includes('15:00'));await pause(2200);checks.virtual_speaker_same_composer=true;
 mark('speaker-send','音箱指令回到工作台；点击发送，继续同一段对话。',6);
 await click(page.getByRole('button',{name:'发送',exact:true}));
 mark('change-wait','鲸鲸读取已有日程，生成修改草案。（等待片段加速）',5);
 const pendingChange=await until(s=>s.proposals?.filter(p=>p.status==='pending').length===1&&s.proposals.length>=2);assert.equal(pendingChange.records.find(r=>r.id===event.id).event.start_at,event.event.start_at);checks.change_not_applied_before_confirm=true;
 await until(s=>s.runs.length>=2&&s.runs.every(r=>['completed','failed','cancelled','interrupted'].includes(r.status)));await pause(1500);
 await reviewAndConfirm(1);const changed=await until(s=>s.records.some(r=>r.id===event.id&&r.version>event.version));const final=changed.records.find(r=>r.id===event.id);assert.equal(final.event.start_at,event.event.start_at+3600000);assert.deepEqual(final.event.checkpoints,event.event.checkpoints);assert.equal(new Set(changed.messages.map(m=>m.conversation_id)).size,1);checks.same_conversation_and_one_hour_change=true;
 mark('result','确认后，分享会更新为 15:00—16:00，报名截止与提醒保持不变。',10);
 await nav('日程计划');await page.locator('#content').scrollIntoViewIfNeeded();await pause(5000);await page.screenshot({path:join(directory,'schedule-updated.png')});
 mark('end','鲸鲸工作台｜聊天提出安排，你来确认，鲸鲸执行。',6);
 await page.evaluate(()=>scrollTo(0,0));await pause(4000);assert.equal(errors.length,0);
}catch(e){error=e.stack;await page.screenshot({path:join(directory,'failure.png'),fullPage:true});}
finally{if(current){current.end=(Date.now()-started)/1000;segments.push(current);}await context.close();await browser.close();const video=await page.video().path();const result={passed:!error,error,video,directory,segments,checks,errors,real_model:true,real_public_site:true,headless:true,virtual_hardware:'text input',recording_overlay:'click highlight only'};await writeFile(join(directory,'capture.json'),JSON.stringify(result,null,2));console.log(JSON.stringify({passed:result.passed,error,directory,video,checks,raw_seconds:segments.at(-1)?.end}));if(error)process.exitCode=1;}
