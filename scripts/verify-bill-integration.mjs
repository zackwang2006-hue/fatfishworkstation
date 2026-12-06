/** Independent real parser + HTTP + SQLite billing integration. Synthetic only. */
import assert from 'node:assert/strict';
import {createHash,randomUUID} from 'node:crypto';
import {mkdtemp,mkdir,writeFile,readFile} from 'node:fs/promises';
import {join,resolve} from 'node:path';
import {setTimeout as delay} from 'node:timers/promises';
import {Store} from '../foundation/store.mjs';
import {Attachments} from '../foundation/attachments.mjs';
import {createServer} from '../foundation/server.mjs';
import {billAccountPayload} from '../foundation/contracts/bill.mjs';
import {cpus} from 'node:os';

const version='0.5.0-alpha.1',directory=resolve('foundation/evidence',version),privateRoot=resolve('foundation/evidence/private');
const sourceFiles=['scripts/verify-bill-integration.mjs','foundation/billing-parser.mjs','foundation/billing-parser-helper.py','foundation/billing-store.mjs','foundation/store.mjs','foundation/server.mjs','foundation/attachments.mjs','foundation/contracts/record.mjs','foundation/contracts/bill.mjs'];
const hashFiles=async()=>Object.fromEntries(await Promise.all(sourceFiles.map(async file=>[file,createHash('sha256').update(await readFile(file)).digest('hex')])));
const frozenSources=await hashFiles();
await mkdir(directory,{recursive:true});await mkdir(privateRoot,{recursive:true});
const runId=randomUUID(),work=await mkdtemp(join(privateRoot,'bill-integration-')),store=new Store(join(work,'test.sqlite'));
const device=store.issueDevice('synthetic-integration'),actor=store.authenticate(device.token),attachments=new Attachments(store,{directory:join(work,'attachments')}),server=createServer(store,{attachments,logger:()=>{}});
await new Promise(done=>server.listen(0,'127.0.0.1',done));
const origin=`http://127.0.0.1:${server.address().port}`,checks={},metrics={};let failure;
async function request(path,body,{expected=200,method=body===undefined?'GET':'POST',binary=false}={}){
  const response=await fetch(origin+path,{method,headers:{Authorization:`Bearer ${device.token}`,'X-Jingjing-Protocol':'4',...(body===undefined?{}:{'Content-Type':binary?'text/csv':'application/json'})},body:body===undefined?undefined:binary?body:JSON.stringify({epoch:store.epoch,...body}),signal:AbortSignal.timeout(120000)});
  const bytes=Buffer.from(await response.arrayBuffer()),value=JSON.parse(bytes.toString('utf8'));
  assert.equal(response.status,expected,`${path}: ${JSON.stringify(value).slice(0,600)}`);return {value,bytes:bytes.length};
}
async function upload(text,name='synthetic.csv'){
  const bytes=Buffer.from(text),id=createHash('sha256').update(bytes).digest('hex');await request(`/v1/attachments/${id}?epoch=${store.epoch}&filename=${encodeURIComponent(name)}`,bytes,{method:'PUT',binary:true});return id;
}
async function start(attachment,account='cash',source='wechat'){
  const body={request_id:randomUUID(),attachment_id:attachment,account_id:account,source};const response=(await request('/v1/bills/imports',body)).value;
  const replay=(await request('/v1/bills/imports',body)).value;assert.deepEqual(replay,response);
  let imp=response.import,started=performance.now();
  while(imp.status==='parsing'&&performance.now()-started<90000){await delay(20);imp=(await request('/v1/bills/imports/'+imp.id)).value.import;}
  assert.equal(imp.status,'draft',JSON.stringify(imp));return imp;
}
async function pages(imp){
  const rows=[];let cursor=0,more=true,maxBytes=0;
  while(more){const {value,bytes}=await request(`/v1/bills/imports/${imp.id}/rows?epoch=${store.epoch}&revision=${imp.revision}&cursor=${cursor}&limit=200`);assert.equal(value.hash,imp.hash);assert(value.rows.length<=200);assert(bytes<=512*1024);assert(value.cursor>cursor||!value.has_more);rows.push(...value.rows);cursor=value.cursor;more=value.has_more;maxBytes=Math.max(bytes,maxBytes);}
  assert.equal(rows.length,imp.row_count);return {rows,maxBytes};
}
async function confirm(imp){
  const command={command_id:randomUUID(),revision:imp.revision,hash:imp.hash};const receipt=await request(`/v1/bills/imports/${imp.id}/confirm`,command);assert(receipt.bytes<4096);assert.deepEqual((await request(`/v1/bills/imports/${imp.id}/confirm`,command)).value,receipt.value);return receipt.value;
}
async function results(receipt){let cursor=0,more=true,count=0,maxBytes=0;const ids=new Set();while(more){const {value,bytes}=await request(`/v1/bills/commands/${receipt.command_id}/records?epoch=${store.epoch}&cursor=${cursor}&limit=200`);assert(value.records.length<=200);assert(bytes<=512*1024);for(const record of value.records){assert(!ids.has(record.id));ids.add(record.id);}count+=value.records.length;cursor=value.cursor;more=value.has_more;maxBytes=Math.max(maxBytes,bytes);}assert.equal(count,receipt.bill_batch.record_count);return {count,maxBytes};}
try{
  await request('/v1/records',{command_id:'seed-account',entity_id:'cash',base_version:0,action:'create',payload:billAccountPayload('合成现金')});
  const head='Date,Direction,Amount,Currency,TransactionId,Description';
  const attachment=await upload(head+'\n2026-12-01,out,0.29,CNY,first,coffee\n2026-12-02,in,20.00,CNY,,income');
  const imp=await start(attachment),preview=await pages(imp);assert.equal(preview.rows.length,2);assert.equal(imp.summary.counts.create,2);assert.equal(store.list(actor).filter(r=>r.type==='bill_entry').length,0);
  const booked=await confirm(imp);assert.equal((await results(booked)).count,2);checks.confirmation_and_response_loss_idempotency=true;
  const duplicate=await start(attachment);assert.equal(duplicate.summary.counts.link,2);assert.equal((await confirm(duplicate)).bill_batch.record_count,0);checks.same_file_without_transaction_id_deduplicates=true;
  const forced=await start(attachment),forceRow=(await pages(forced)).rows[0],forcePayload=structuredClone(preview.rows[0].decision.payload);forcePayload.content.sources=[{import_id:forced.id,row_id:forceRow.row.row_id}];
  const forcedRevision=(await request(`/v1/bills/imports/${forced.id}/rows/${forceRow.row.row_id}`,{request_id:randomUUID(),revision:forced.revision,hash:forced.hash,decision:{action:'create',payload:forcePayload,entry_id:null,reason:'合成测试：手工不能绕过去重强键'}})).value.import;
  const countBeforeForced=store.list(actor).filter(r=>r.type==='bill_entry'&&!r.deleted).length;
  await request(`/v1/bills/imports/${forced.id}/confirm`,{command_id:randomUUID(),revision:forcedRevision.revision,hash:forcedRevision.hash},{expected:409});
  assert.equal(store.list(actor).filter(r=>r.type==='bill_entry'&&!r.deleted).length,countBeforeForced);assert.equal(store.db.prepare('SELECT COUNT(*) AS n FROM bill_links WHERE import_id=?').get(forced.id).n,0);checks.manual_create_cannot_bypass_strong_duplicate_keys=true;
  // An older creator batch cannot be undone while another active import owns its evidence.
  await request(`/v1/bills/imports/${imp.id}/undo`,{command_id:randomUUID(),target_command_id:booked.command_id},{expected:409});checks.shared_provenance_protects_undo=true;
  const changedFile=await upload(head+'\n2026-12-01,out,0.29,CNY,first,coffee\n2026-12-03,out,1.01,CNY,other,new');
  const overlap=await start(changedFile);assert.equal(overlap.summary.counts.link,1);assert.equal(overlap.summary.counts.create,1);const overlapReceipt=await confirm(overlap);assert.equal((await results(overlapReceipt)).count,1);checks.overlap_keeps_evidence_without_double_expense=true;
  const old=await start(await upload(head+'\n2026-12-04,out,2.00,CNY,review,editable'));
  const oldRow=(await pages(old)).rows[0],edit={...oldRow.decision,payload:structuredClone(oldRow.decision.payload)};edit.payload.content.category='人工核对';
  const current=(await request(`/v1/bills/imports/${old.id}/rows/${oldRow.row.row_id}`,{request_id:randomUUID(),revision:old.revision,hash:old.hash,decision:edit})).value.import;
  await request(`/v1/bills/imports/${old.id}/confirm`,{command_id:randomUUID(),revision:old.revision,hash:old.hash},{expected:409});assert.deepEqual((await pages(old)).rows[0],oldRow);const fixed=await confirm(current);assert.equal((await results(fixed)).count,1);checks.immutable_revision_and_stale_preview_rejected=true;
  const undone=(await request(`/v1/bills/imports/${current.id}/undo`,{command_id:randomUUID(),target_command_id:fixed.command_id})).value;assert.equal((await results(undone)).count,1);
  const redo=await start(current.attachment_id);assert.equal(redo.summary.counts.create,1);await confirm(redo);checks.undo_and_reimport_releases_occupancy=true;
  const pending=await start(await upload('交易时间,收支,金额,币种,交易单号,交易类型,支付方式,商品\n2026-12-01,支出,10.00,CNY,bankfund,消费,中国银行储蓄卡,午饭\n2026-12-02,收入,5.00,CNY,refund,退款,零钱,部分退款\n2026-12-03,支出,20.00,CNY,transfer,转账,零钱,本人转账'));
  assert.equal(pending.summary.counts.pending,3);assert.equal((await confirm(pending)).bill_batch.record_count,0);const report=(await request('/v1/bills/report?month=2026-12&currency=CNY')).value;assert(report.pending_rows>=3);assert.equal(report.account_balance_available,false);checks.uncertain_channel_refund_transfer_visible_not_booked=true;
  const lines=[head];for(let i=0;i<50000;i++)lines.push(`2026-12-10,out,1.01,CNY,large-${i},synthetic-${i}`);
  const file=await upload(lines.join('\n'),'synthetic-50000.csv'),began=performance.now(),large=await start(file);metrics.parse_and_materialize_ms=performance.now()-began;assert.equal(large.row_count,50000);assert.equal(large.summary.counts.create,50000);assert.equal(large.summary.currencies[0].expense_minor,5050000);
  const pageStart=performance.now(),largePages=await pages(large);metrics.preview_all_pages_ms=performance.now()-pageStart;metrics.max_preview_page_bytes=largePages.maxBytes;assert.equal(new Set(largePages.rows.map(x=>x.row.row_id)).size,50000);
  const countBefore=store.list(actor).filter(r=>r.type==='bill_entry'&&!r.deleted).length,confirmationStart=performance.now(),largeReceipt=await confirm(large);metrics.confirm_and_replay_ms=performance.now()-confirmationStart;
  const paged=await results(largeReceipt);metrics.result_records=paged.count;metrics.max_result_page_bytes=paged.maxBytes;assert.equal(paged.count,50000);assert.equal(store.list(actor).filter(r=>r.type==='bill_entry'&&!r.deleted).length,countBefore+50000);checks.full_50000_atomic_confirm_bounded_pages_exact_total=true;
  const undoStart=performance.now(),largeUndo=(await request(`/v1/bills/imports/${large.id}/undo`,{command_id:randomUUID(),target_command_id:largeReceipt.command_id})).value;metrics.undo_ms=performance.now()-undoStart;assert.equal((await results(largeUndo)).count,50000);assert.equal(store.list(actor).filter(r=>r.type==='bill_entry'&&!r.deleted).length,countBefore);checks.full_50000_atomic_undo=true;
  assert.deepEqual(await hashFiles(),frozenSources);checks.runtime_sources_unchanged_during_test=true;
}catch(error){failure=error;console.error(error.stack);}
finally{await new Promise(done=>{server.close(done);server.closeAllConnections();});store.close();}
const evidence={version,run_id:runId,verified_at:new Date().toISOString(),passed:!failure,error:failure?.message??null,checks,metrics,private_evidence:work,scope:'Real parser/helper + authenticated HTTP + SQLite; synthetic fixtures only. Native UI and five real-source templates are verified separately. Other regression processes may share this host.',environment:{node:process.version,platform:process.platform,cpu:cpus()[0]?.model},source_sha256:frozenSources};
await writeFile(join(directory,`billing-integration-${runId}.json`),JSON.stringify(evidence,null,2)+'\n');if(!failure)await writeFile(join(directory,'billing-integration.json'),JSON.stringify(evidence,null,2)+'\n');console.log(JSON.stringify(evidence));if(failure)process.exitCode=1;
