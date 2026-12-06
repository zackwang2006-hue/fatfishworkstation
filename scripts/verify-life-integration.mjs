/** Independent HTTP-level acceptance of 0.4 version/branch/rollback boundaries. */
import assert from 'node:assert/strict';
import { createHash, randomUUID } from 'node:crypto';
import { mkdir, mkdtemp, readFile, writeFile } from 'node:fs/promises';
import { dirname, join, resolve } from 'node:path';
import { fileURLToPath } from 'node:url';
import { Store } from '../foundation/store.mjs';
import { Attachments } from '../foundation/attachments.mjs';
import { createServer } from '../foundation/server.mjs';
import { lifeNodePayload, achievementPayload } from '../foundation/contracts/life.mjs';
import { fixturePng } from './native-cross-fixtures.mjs';

const root=resolve(dirname(fileURLToPath(import.meta.url)),'..'),version='0.4.0-alpha.1';
const directory=join(root,'foundation/evidence',version),privateRoot=join(root,'foundation/evidence/private');
await mkdir(directory,{recursive:true});await mkdir(privateRoot,{recursive:true});
const runId=randomUUID(),privatePath=await mkdtemp(join(privateRoot,'life-integration-'));
const files=['store.mjs','server.mjs','attachments.mjs','contracts/record.mjs','contracts/life.mjs'];
async function hashes(){return Object.fromEntries(await Promise.all(files.map(async name=>[name,createHash('sha256').update(await readFile(join(root,'foundation',name))).digest('hex')])));}
const before=await hashes();let now=Date.parse('2026-12-02T12:00:00+08:00');
const store=new Store(join(privatePath,'jingjing.sqlite'),{clock:()=>now}),device=store.issueDevice('independent-life-review');
const actor=store.authenticate(device.token),attachments=new Attachments(store,{directory:join(privatePath,'attachments')});
const server=createServer(store,{attachments,logger:()=>{}});await new Promise(done=>server.listen(0,'127.0.0.1',done));
const baseUrl=`http://127.0.0.1:${server.address().port}`,checks=[];let failure;
async function request(method,path,body,expected=200,protocol='3'){
  const response=await fetch(baseUrl+path,{method,headers:{Authorization:`Bearer ${device.token}`,'X-Jingjing-Protocol':protocol,Connection:'close',...(body?{'Content-Type':'application/json'}:{})},...(body?{body:JSON.stringify(body)}:{}),signal:AbortSignal.timeout(10000)});
  const value=await response.json();assert.equal(response.status,expected,`${path}: ${JSON.stringify(value)}`);return value;
}
async function create(id,payload){return request('POST','/v1/records',{epoch:store.epoch,command_id:randomUUID(),entity_id:id,action:'create',base_version:0,payload});}
async function update(id,payload){return request('POST','/v1/records',{epoch:store.epoch,command_id:randomUUID(),entity_id:id,action:'update',base_version:store.record(id).version,payload});}
async function remove(id){return request('POST','/v1/records',{epoch:store.epoch,command_id:randomUUID(),entity_id:id,action:'delete',base_version:store.record(id).version,payload:{}});}
const branchBody=plan=>({epoch:plan.epoch,command_id:randomUUID(),expected:plan.records.map(r=>({id:r.id,version:r.version}))});
try{
  await create('root',lifeNodePayload('我'));await create('course',lifeNodePayload('课程','root'));
  await create('research',lifeNodePayload('科研','root'));await create('graphics',lifeNodePayload('图形学','course',{knowledge:[{id:'projection',title:'透视投影',completed:false}]}));
  const original=store.record('graphics');
  assert.equal((await request('GET','/v1/records',null,426,'2')).error,'CLIENT_UPGRADE_REQUIRED');
  assert.equal((await request('POST','/v1/records',{epoch:store.epoch,command_id:randomUUID(),entity_id:'graphics',action:'delete',base_version:1,payload:{}},426,'2')).error,'CLIENT_UPGRADE_REQUIRED');
  assert.deepEqual(store.record('graphics'),original);checks.push('Protocol2 cannot read or delete new records; existing content unchanged');

  await create('reference',{title:'课程资料关联',type:'relation',content_version:1,content:{source_id:'graphics',target:{kind:'record',id:'research'},relation:'reference'}});
  const oldPlan=await request('GET','/v1/life-nodes/course/branch?action=archive'),oldRequest=branchBody(oldPlan);
  await create('newcomer',lifeNodePayload('预览后新增','course'));
  const conflict=await request('POST','/v1/life-nodes/course/archive',oldRequest,409);
  assert.equal(conflict.status,'conflict');assert.equal(conflict.details.reason,'LIFE_BRANCH_CHANGED');
  for(const id of ['course','graphics','newcomer'])assert.equal(store.record(id).deleted,false);
  await remove('newcomer');assert.deepEqual(await request('POST','/v1/life-nodes/course/archive',oldRequest,409),conflict);
  checks.push('Preview race never archives unseen child; conflict is bound to immutable request after tree changes back');

  const plan=await request('GET','/v1/life-nodes/course/branch?action=archive'),archiveRequest=branchBody(plan);
  assert.deepEqual(plan.records.map(r=>r.id).sort(),['course','graphics']);
  const archived=await request('POST','/v1/life-nodes/course/archive',archiveRequest);
  assert(archived.records.every(r=>r.deleted));assert.deepEqual(await request('POST','/v1/life-nodes/course/archive',archiveRequest),archived);
  assert.equal(store.record('reference').deleted,false);assert.equal(store.record('research').deleted,false);
  now+=73*3600000;
  const restorePlan=await request('GET',`/v1/life-nodes/course/branch?action=restore&archive_command_id=${archiveRequest.command_id}`);
  const restoreRequest={...branchBody(restorePlan),archive_command_id:archiveRequest.command_id};
  const restored=await request('POST','/v1/life-nodes/course/restore-branch',restoreRequest);
  assert.deepEqual(restored.records.map(r=>r.id).sort(),['course','graphics']);assert(restored.records.every(r=>!r.deleted));
  assert.equal(store.record('newcomer').deleted,true);assert.equal(store.record('reference').version,1);
  checks.push('Archive/replay/73-hour original-group restore keeps independent deleted node, reference and unrelated branch intact');

  const courseBefore=store.record('course'),graphicsBefore=store.record('graphics');
  const cycle=await request('POST','/v1/records',{epoch:store.epoch,command_id:randomUUID(),entity_id:'course',action:'update',base_version:courseBefore.version,payload:lifeNodePayload('课程','graphics')},409);
  assert.equal(cycle.status,'conflict');assert.equal(cycle.details.reason,'LIFE_CYCLE');
  assert.deepEqual(store.record('course'),courseBefore);assert.deepEqual(store.record('graphics'),graphicsBefore);
  checks.push('Concurrent-compatible versions cannot bypass cycle validation; entire mutation rolls back');

  const png=fixturePng(0),sha=createHash('sha256').update(png).digest('hex');
  const uploaded=await fetch(`${baseUrl}/v1/attachments/${sha}?filename=achievement.png&epoch=${store.epoch}`,{method:'PUT',headers:{Authorization:`Bearer ${device.token}`,'X-Jingjing-Protocol':'3','Content-Type':'image/png',Connection:'close'},body:png,signal:AbortSignal.timeout(10000)});
  assert.equal(uploaded.status,200);await uploaded.json();
  await create('goal',achievementPayload('完成图形学',{description:'目标记录',photos:[{attachment_id:sha,alt:'成果截图'}]}));
  const achieved=await update('goal',achievementPayload('完成图形学',{description:'目标记录',achieved:true,date:'2026-12-02',photos:[{attachment_id:sha,alt:'成果截图'}]}));
  const undone=await request('POST',`/v1/commands/${achieved.command_id}/undo`,{epoch:store.epoch,command_id:randomUUID()});
  assert.equal(undone.status,'undone');assert.equal(store.record('goal').content.achieved,false);assert.equal(store.record('goal').content.date,null);
  assert.equal(store.record('graphics').content.knowledge[0].completed,false);assert.equal(attachments.get(actor,sha).metadata.id,sha);
  checks.push('Goal attainment undo preserves photo bytes and independent course knowledge state');

  const after=await hashes();assert.deepEqual(after,before,'Foundation source changed during independent execution');
}catch(error){failure=error;}
finally{await new Promise(done=>{server.close(done);server.closeAllConnections();});store.close();}
const report={version,run_id:runId,verified_at:new Date().toISOString(),passed:!failure,checks,error:failure?.stack??null,source_hashes:before,private_evidence:privatePath,
  scope:'Independent real HTTP boundary checks with synthetic data and controlled time. Not native UI, S23 or public-server validation.'};
await writeFile(join(directory,`life-independent-${runId}.json`),JSON.stringify(report,null,2)+'\n');
if(!failure)await writeFile(join(directory,'life-independent.json'),JSON.stringify(report,null,2)+'\n');
console.log(JSON.stringify({passed:report.passed,checks:checks.length,error:failure?.message??null,run_id:runId}));if(failure)process.exitCode=1;
