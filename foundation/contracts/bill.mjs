/** Pure billing semantics shared by server and desktop. No floating point money. */
export const BILL_SOURCES = ['wechat','alipay','boc','cmb','jxrcb'];
export const BILL_CURRENCIES = { CNY: 2, USD: 2, EUR: 2, HKD: 2, JPY: 0 };
export const BILL_KINDS = ['expense','income','refund','transfer','fee'];
export const BILL_MAX_AMOUNT = 9_000_000_000_000;
const ID=/^[A-Za-z0-9_-]{1,100}$/;
const obj=x=>x!==null&&typeof x==='object'&&!Array.isArray(x);
const clone=x=>JSON.parse(JSON.stringify(x));
const invalid=field=>{const e=Error('INVALID_BILL_CONTENT');e.code='INVALID_BILL_CONTENT';e.field=field;throw e;};
function fields(x,keys,fail,field){if(!obj(x)||keys.some(k=>!Object.hasOwn(x,k))||Object.keys(x).some(k=>!keys.includes(k)))fail(field);}
function str(x,max,fail,field,nonempty=false){if(typeof x!=='string'||x.length>max||(nonempty&&!x.trim()))fail(field);}
export function billDate(x){if(typeof x!=='string'||!/^\d{4}-\d{2}-\d{2}$/.test(x)||x<'0001-01-01')return false;const n=Date.parse(x+'T00:00:00Z');return Number.isFinite(n)&&new Date(n).toISOString().slice(0,10)===x;}
export function validateBillContent(content,type,fail=invalid){
  if(type==='bill_account'){
    fields(content,['institution','kind','currency','owned','description'],fail,'bill_account');
    if(![...BILL_SOURCES,'cash','other'].includes(content.institution)||!['bank','wallet','cash','other'].includes(content.kind)||!Object.hasOwn(BILL_CURRENCIES,content.currency)||typeof content.owned!=='boolean')fail('bill_account');
    str(content.description,20000,fail,'description');
  }else if(type==='bill_entry'){
    fields(content,['kind','date','amount_minor','currency','account_id','counter_account_id','related_entry_id','category','description','sources'],fail,'bill_entry');
    if(!BILL_KINDS.includes(content.kind)||!billDate(content.date)||!Number.isSafeInteger(content.amount_minor)||content.amount_minor<=0||content.amount_minor>BILL_MAX_AMOUNT||!Object.hasOwn(BILL_CURRENCIES,content.currency)||typeof content.account_id!=='string'||!ID.test(content.account_id))fail('bill_entry');
    for(const key of ['counter_account_id','related_entry_id'])if(content[key]!==null&&(typeof content[key]!=='string'||!ID.test(content[key])))fail(key);
    if(content.kind==='transfer'?(content.counter_account_id===null||content.counter_account_id===content.account_id||content.related_entry_id!==null):content.counter_account_id!==null)fail('counter_account_id');
    if(content.kind==='refund'?content.related_entry_id===null:content.related_entry_id!==null)fail('related_entry_id');
    str(content.category,100,fail,'category');str(content.description,20000,fail,'description');
    if(!Array.isArray(content.sources)||content.sources.length>100)fail('sources');
    const seen=new Set();for(const source of content.sources){fields(source,['import_id','row_id'],fail,'source');if(typeof source.import_id!=='string'||!ID.test(source.import_id)||typeof source.row_id!=='string'||!ID.test(source.row_id))fail('source');const key=source.import_id+'/'+source.row_id;if(seen.has(key))fail('source.duplicate');seen.add(key);}
  }else fail('bill.type');
  return clone(content);
}
export function validateBillRawRow(row){
  fields(row,['row_id','line','page','raw_text','occurred_on','amount_minor','currency','direction','transaction_id','kind_hint','counterparty','description','reference_id','payment_channel','issues'],invalid,'raw_row');
  if(typeof row.row_id!=='string'||!ID.test(row.row_id)||!Number.isSafeInteger(row.line)||row.line<1||(row.page!==null&&(!Number.isSafeInteger(row.page)||row.page<1)))invalid('raw.position');
  str(row.raw_text,20000,invalid,'raw_text');if(row.occurred_on!==null&&!billDate(row.occurred_on))invalid('occurred_on');
  if(row.amount_minor!==null&&(!Number.isSafeInteger(row.amount_minor)||row.amount_minor<=0||row.amount_minor>BILL_MAX_AMOUNT))invalid('amount_minor');
  if(row.currency!==null&&!Object.hasOwn(BILL_CURRENCIES,row.currency))invalid('currency');
  if(!['out','in','unknown'].includes(row.direction)||![...BILL_KINDS,'unknown'].includes(row.kind_hint)||![null,'wechat','alipay'].includes(row.payment_channel))invalid('raw.kind');
  for(const key of ['transaction_id','reference_id'])if(row[key]!==null)str(row[key],200,invalid,key,true);
  str(row.counterparty,500,invalid,'counterparty');str(row.description,2000,invalid,'description');
  if(!Array.isArray(row.issues)||row.issues.length>100)invalid('issues');for(const issue of row.issues)str(issue,200,invalid,'issue',true);
  return clone(row);
}
export function billAccountPayload(title,{institution='cash',kind='cash',currency='CNY',owned=true,description=''}={}){return {title,type:'bill_account',content_version:1,content:{institution,kind,currency,owned,description}};}
export function billEntryPayload(title,{kind='expense',date,amount_minor,currency='CNY',account_id,counter_account_id=null,related_entry_id=null,category='',description='',sources=[]}){return {title,type:'bill_entry',content_version:1,content:{kind,date,amount_minor,currency,account_id,counter_account_id,related_entry_id,category,description,sources}};}
function add(a,b){const value=a+b;if(!Number.isSafeInteger(value))invalid('total.out_of_range');return value;}
export function emptyBillTotals(currency){return {currency,income_minor:0,expense_minor:0,fee_minor:0,refund_minor:0,net_expense_minor:0,transfer_minor:0,pending_minor:0};}
export function addBillTotal(target,content){const key={income:'income_minor',expense:'expense_minor',fee:'fee_minor',refund:'refund_minor',transfer:'transfer_minor'}[content.kind];if(key)target[key]=add(target[key],content.amount_minor);target.net_expense_minor=add(add(target.expense_minor,target.fee_minor),-target.refund_minor);return target;}
export function billReport(records,{month=null,currency=null}={}){
  if(month!==null&&(!/^\d{4}-\d{2}$/.test(month)||!billDate(month+'-01')))invalid('month');
  if(currency!==null&&!Object.hasOwn(BILL_CURRENCIES,currency))invalid('currency');
  const totals=new Map(),categories=new Map(),entries=[];
  for(const record of records){if(record.deleted||record.type!=='bill_entry')continue;const c=record.content;validateBillContent(c,'bill_entry');if(month&&c.date.slice(0,7)!==month||currency&&c.currency!==currency)continue;
    if(!totals.has(c.currency))totals.set(c.currency,emptyBillTotals(c.currency));addBillTotal(totals.get(c.currency),c);entries.push(record.id);
    if(['expense','fee','refund'].includes(c.kind)){const key=c.currency+'\0'+(c.category||'未分类');if(!categories.has(key))categories.set(key,{currency:c.currency,category:c.category||'未分类',expense_minor:0,refund_minor:0,net_expense_minor:0,entry_count:0});const value=categories.get(key);value[c.kind==='refund'?'refund_minor':'expense_minor']=add(value[c.kind==='refund'?'refund_minor':'expense_minor'],c.amount_minor);value.net_expense_minor=add(value.expense_minor,-value.refund_minor);value.entry_count++;}
  }
  return {month,currency,currencies:[...totals.values()].sort((a,b)=>a.currency.localeCompare(b.currency)),categories:[...categories.values()].sort((a,b)=>a.currency.localeCompare(b.currency)||a.category.localeCompare(b.category)),entry_count:entries.length};
}
