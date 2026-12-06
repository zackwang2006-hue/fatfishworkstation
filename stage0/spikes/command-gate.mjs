// In-memory contract spike. Not production authentication or persistence.
import {randomUUID} from 'node:crypto';
export class Gate {
  constructor({clock=()=>Date.now()}={}){this.clock=clock;this.proposals=new Map();this.records=new Map();this.receipts=new Map();}
  propose({actor='owner',title,baseVersion=0,recordId=randomUUID()}){
    if(actor!=='owner')throw Error('FORBIDDEN');
    const p={id:randomUUID(),actor,title,recordId,baseVersion,createdAt:this.clock(),expiresAt:this.clock()+1800000,status:'pending'};
    this.proposals.set(p.id,p);return structuredClone(p);
  }
  decide({actor='owner',proposalId,decision,commandId}){
    if(actor!=='owner')throw Error('FORBIDDEN');
    const fingerprint=JSON.stringify({actor,proposalId,decision});
    if(this.receipts.has(commandId)){const r=this.receipts.get(commandId);if(r.fingerprint!==fingerprint)throw Error('IDEMPOTENCY_CONFLICT');return structuredClone(r.result);}
    const p=this.proposals.get(proposalId);if(!p)throw Error('NOT_FOUND');
    if(p.status==='completed'&&decision==='confirm')return structuredClone(p.result);
    if(p.status!=='pending')throw Error('ALREADY_RESOLVED');
    if(this.clock()>=p.expiresAt){p.status='expired';throw Error('EXPIRED');}
    if(decision==='cancel'){p.status='cancelled';return {status:'cancelled'};}
    if(decision!=='confirm')throw Error('INVALID_DECISION');
    const old=this.records.get(p.recordId);
    if((old?.version||0)!==p.baseVersion)throw Error('VERSION_CONFLICT');
    const result={id:p.recordId,title:p.title,version:p.baseVersion+1};
    this.records.set(p.recordId,result);p.status='completed';p.result=result;
    this.receipts.set(commandId,{fingerprint,result,old,committedAt:this.clock(),undone:false});return structuredClone(result);
  }
  undo({actor='owner',commandId}){
    if(actor!=='owner')throw Error('FORBIDDEN');
    const r=this.receipts.get(commandId);if(!r)throw Error('NOT_FOUND');
    if(r.undone)return {status:'undone'};
    if(this.clock()-r.committedAt>72*3600000)throw Error('UNDO_EXPIRED');
    if(this.records.get(r.result.id)?.version!==r.result.version)throw Error('VERSION_CONFLICT');
    if(r.old)this.records.set(r.result.id,{...r.old,version:r.result.version+1});else this.records.delete(r.result.id);
    r.undone=true;return {status:'undone'};
  }
}
