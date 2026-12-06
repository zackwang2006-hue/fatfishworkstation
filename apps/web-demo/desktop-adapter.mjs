import {join,basename} from 'node:path';
import {mkdir,writeFile,unlink} from 'node:fs/promises';
import {randomUUID} from 'node:crypto';
import {DesktopController} from '../windows/controller.mjs';
import {AttachmentLibrary} from '../windows/attachment-library.mjs';

// Deliberate capability list: never expose native paths, credentials, pairing or arbitrary methods.
const allowed=new Set(`searchRecords queryBills readSummaries readRecord retainedSnapshots syncMemory memoryDetail prepareMemoryChange confirmMemoryChange retryMemoryRequest resetMemoryHistory retainedMemory retainedAgent syncAgent prepareAgentReview agentReviewPage agentResults agentAction retryAgentRequest resetAgentHistory refreshAgentBusiness saveChatDraft sendChat chatAction retryChatRequest resetChatHistory retainedChatDrafts syncChat saveBillRecord deleteBillRecord restoreBillRecord resolveBillRecord billImportAction billImportPage billSources billReport saveLifeRecord deleteLifeRecord copyLifeRecord restoreLifeRecord resolveLifeRecord previewLifeBranch applyLifeBranch saveNote deleteNote copyNote resolveNote restoreNote saveRelation deleteRelation saveRecord saveEvent changeEvent timeline deleteRecord retry resolve undo retryOperation`.split(' '));
export async function openDesktop({directory,origin,device,expires,beforeRequest}) {
 const vault={info:()=>({configured:true,name:'独立网页体验',id:device.id,expires_at:expires}),token:scope=>{if(scope!==origin)throw Error('SCOPE_REJECTED');return device.token;}};
 const fetcher=async(url,options={})=>{if(new URL(url).origin!==origin)throw Error('SCOPE_REJECTED');const release=await beforeRequest?.(new URL(url).pathname,options);try{return await fetch(url,options);}finally{release?.();}};
 const controller=await DesktopController.open({dataDir:join(directory,'desktop'),vault,fetcher});
 await controller.settings({baseUrl:origin});
 const attachments=await AttachmentLibrary.open({directory:join(directory,'desktop-attachments'),context:()=>({baseUrl:origin,epoch:controller.cache.epoch,token:device.token}),fetcher});controller.attachments=attachments;
 // A failed/limited model must not make schedules, notes or the whole workspace unreadable.
 const synchronize=async()=>{await attachments.uploadPending();await controller.sync();for(const action of ['syncChat','syncAgent','syncMemory'])try{await controller[action]();}catch{/* Client retains the specific error and original request in its snapshot. */}};
 await synchronize();
 const snapshot=payload=>({...controller.snapshot(payload),attachments:attachments.snapshot(),reminders:[],autoSync:{paused:false,failures:0}});
 return {controller,async close(){await attachments.drain();await controller.close();},async invoke(action,payload={}) {
  if(action==='snapshot'){await synchronize();return snapshot(payload);}
  if(action==='sync'||action==='networkOnline'){await synchronize();return snapshot();}
  if(action==='settings'){if(!['mist','ocean'].includes(payload.theme)||Object.keys(payload).some(k=>k!=='theme'))throw Error('WEB_FEATURE_UNAVAILABLE');await controller.settings({theme:payload.theme});return snapshot();}
  if(action==='connectionAction'&&payload.action==='refresh')return {configured:true,name:'独立网页体验'};
  if(action==='attachmentImage')return attachments.imageData(payload.id);
  if(action==='attachmentsRefresh'){await attachments.refresh();return snapshot();}
  if(action==='upload'){
   if(typeof payload.bytes!=='string'||payload.bytes.length>28*1024*1024||typeof payload.name!=='string'||!['image','chat','bill','attachment'].includes(payload.kind))throw Error('INVALID_UPLOAD');
   const bytes=Buffer.from(payload.bytes,'base64');if(bytes.length>20*1024*1024)throw Error('ATTACHMENT_TOO_LARGE');
   const folder=join(directory,'upload',randomUUID());await mkdir(folder,{recursive:true});const path=join(folder,basename(payload.name.replaceAll('\\','/'))||'file');
   await writeFile(path,bytes,{flag:'wx'});try{const file=await attachments.stageFile(path,{bill:payload.kind==='bill'});await attachments.uploadPending();return file;}finally{await unlink(path);}
  }
  if(!allowed.has(action))throw Error('WEB_FEATURE_UNAVAILABLE');
  const result=await controller[action](payload);
  return result;
 }};
}
