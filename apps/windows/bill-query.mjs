const order=(a,b)=>b.updated_at-a.updated_at||a.id.localeCompare(b.id);
export function billQuery(c,input={}) {
 const {scope,epoch,section='entries',selected=null,query='',kind='',deleted=false,offset=0,month=new Date(Date.now()+28800000).toISOString().slice(0,7),currency='CNY',category='',reportOffset=0}=input;
 if(scope!==c.meta.settings.baseUrl||epoch!==c.cache.epoch)throw Error('AGENT_HISTORY_CHANGED');
 if(!['entries','accounts','imports','report','picker'].includes(section)||typeof deleted!=='boolean'||typeof kind!=='string'||!['','expense','income','refund','transfer','fee'].includes(kind)||typeof category!=='string'||category.length>100||!/^\d{4}-(0[1-9]|1[0-2])$/.test(month)||!['CNY','USD','EUR','HKD','JPY'].includes(currency)||!Number.isSafeInteger(reportOffset)||reportOffset<0||selected!==null&&typeof selected!=='string')throw Error('INVALID_BILL_QUERY');
 const awaiting=c.billImports.awaitingRecordIds(),page=c.bills.query({type:section==='picker'?(input.pickType??'bill_entry'):section==='accounts'?'bill_account':'bill_entry',query,kind,kinds:section==='picker'?(input.kinds??[]):[],deleted,offset,limit:200});
 if(section==='picker')return {...page,rows:page.rows.map(r=>({...r,awaitingRefresh:awaiting.has(r.id)}))};
 const accounts=c.bills.query({type:'bill_account',limit:200}).rows,detail=selected?c.bills.list({ids:new Set([selected])})[0]:null;
 const records=[...new Map([...accounts,...page.rows,...(detail?[detail]:[])].map(r=>[r.id,{...r,awaitingRefresh:awaiting.has(r.id)}])).values()];
 let refund=0n,report=null;
 if(detail?.type==='bill_entry')refund=c.cache.aggregate((n,r)=>r.type==='bill_entry'&&!r.deleted&&!awaiting.has(r.id)&&r.content.kind==='refund'&&r.content.related_entry_id===selected&&r.content.currency===detail.content.currency?n+BigInt(r.content.amount_minor):n,0n);
 if(section==='report'){
  const totals={income:0n,expense:0n,refund:0n,transfer:0n},categories=new Map(),matches=[];let waiting=0;
  c.cache.aggregate((_,r)=>{if(r.type!=='bill_entry'||r.deleted)return null;if(awaiting.has(r.id)){waiting++;return null;}const v=r.content;if(v.currency!==currency||!v.date.startsWith(month))return null;const n=BigInt(v.amount_minor),k=v.kind==='fee'?'expense':v.kind;totals[k]+=n;if(['expense','fee','refund'].includes(v.kind))categories.set(v.category,(categories.get(v.category)??0n)+(v.kind==='refund'?-n:n));if(!category||v.category.includes(category))matches.push({id:r.id,updated_at:r.updated_at});return null;},null);
  matches.sort(order);const actual=reportOffset>=matches.length?0:reportOffset;
  report={totals:Object.fromEntries(Object.entries(totals).map(([k,v])=>[k,String(v)])),categories:[...categories].map(([k,v])=>[k,String(v)]),awaiting:waiting,total:matches.length,offset:actual,entries:c.cache.list({includeDeleted:true,ids:new Set(matches.slice(actual,actual+200).map(r=>r.id))}).sort(order)};
 }
 return {scope,epoch,page:{total:page.total,offset:page.offset,ids:page.rows.map(r=>r.id)},records,report,refund_minor:String(refund),hasPending:c.bills.db.listDrafts().some(({document:d})=>d.conflict||d.inflight||d.revision!==d.ack_revision)};
}
