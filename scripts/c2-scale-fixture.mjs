import {mkdirSync,writeFileSync,readFileSync,mkdtempSync,statSync} from 'node:fs';
import {resolve,join} from 'node:path';
import {createHash} from 'node:crypto';
import {Readable} from 'node:stream';
import {once} from 'node:events';
import {Store} from '../foundation/store.mjs';
import {Attachments} from '../foundation/attachments.mjs';
import {createServer} from '../foundation/server.mjs';
import {validatePayload} from '../foundation/contracts/record.mjs';
import {lifeNodePayload} from '../foundation/contracts/life.mjs';
import {billAccountPayload,billEntryPayload} from '../foundation/contracts/bill.mjs';
import {fixturePng} from './native-cross-fixtures.mjs';
const out=resolve('foundation/evidence/0.8C2A');mkdirSync(join(out,'private'),{recursive:true});const dir=mkdtempSync(join(out,'private/scale-')),store=new Store(join(dir,'jingjing.sqlite'),{clock:()=>1796428800000}),device=store.issueDevice('C2 isolated scale'),actor=store.authenticate(device.token),attachments=new Attachments(store,{directory:join(dir,'attachments')});
const hashes=[],payloads=[];for(let i=0;i<100;i++){const bytes=fixturePng(i),id=createHash('sha256').update(bytes).digest('hex');await attachments.upload(actor,Readable.from([bytes]),{epoch:store.epoch,expectedSha256:id,filename:`scale-${i}.png`,mime:'image/png'});hashes.push(id);}
const add=(id,payload)=>{validatePayload(payload);payloads.push({id,payload});};
add('scale-account',billAccountPayload('规模现金账户'));
for(let i=0;i<500;i++)add('scale-node-'+i,lifeNodePayload('方向 '+i,i===0?null:'scale-node-'+Math.floor((i-1)/4),{description:'完整知识结构 '+i,attention:i%101,knowledge:[{id:'k',title:'知识点 '+i,completed:i%2===0}]}));
const rich=JSON.parse(readFileSync('foundation/contracts/rich-editor-fixtures.json','utf8')).cases[0].payload;
for(let i=0;i<500;i++){const p=structuredClone(rich);p.title='规模笔记 '+String(i).padStart(4,'0');p.content.blocks=[{id:'body',type:'paragraph',runs:[{text:('完整保留的学习笔记与引用 🐳 '+i+' ').repeat(256),marks:{bold:true,color:'#3388ff',font_size:18,href:null}}]},{id:'image',type:'image',attachment_id:hashes[i%100],alt:'照片 '+i}];add('scale-note-'+i,p);}
let total=0;for(let i=0;i<50000;i++){const amount=100+i%10000;total+=amount;add('scale-bill-'+String(i).padStart(5,'0'),billEntryPayload('规模消费 '+i,{date:'2026-12-'+String(1+i%28).padStart(2,'0'),amount_minor:amount,account_id:'scale-account',category:i%2?'学习':'生活',description:'完整流水语义 '+i}));}
const canonical=payloads.map(x=>JSON.stringify(x)).join('\n')+'\n';writeFileSync(join(dir,'dataset.jsonl'),canonical);let timings=[];
for(let start=0;start<payloads.length;start+=500){const began=performance.now();store.tx(()=>{const changed=[];for(const x of payloads.slice(start,start+500))changed.push(store.apply({entity_id:x.id,base_version:0,action:'create',payload:x.payload},'seed-'+x.id).next);store.validateDependencies(changed);});timings.push(performance.now()-began);if(start%10000===0)console.log('seeded '+Math.min(payloads.length,start+500));}
const server=createServer(store,{attachments,logger:()=>{}});server.listen(0,'127.0.0.1');await once(server,'listening');const url='http://127.0.0.1:'+server.address().port;
const manifest={version:1,dir,counts:{records:payloads.length,notes:500,nodes:500,bills:50000,attachments:100},expected_expense_minor:total,dataset_sha256:createHash('sha256').update(canonical).digest('hex'),dataset_bytes:Buffer.byteLength(canonical),seed_batch_ms:timings,fixture_seed_uses_validated_transaction_api:true,seed_is_not_user_command_performance:true,database_bytes:statSync(join(dir,'jingjing.sqlite')).size,platform:process.platform};writeFileSync(join(out,'dataset.json'),JSON.stringify(manifest,null,2));writeFileSync(join(out,'private/credentials.local.json'),JSON.stringify({...device,url,epoch:store.epoch,dir}),{mode:0o600});console.log('READY '+url);
const stop=()=>{server.chatRuntime.close();server.closeAllConnections();server.close(()=>{store.close();process.exit(0);});};process.on('SIGTERM',stop);process.on('SIGINT',stop);
