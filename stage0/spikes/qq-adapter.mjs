// Transport-neutral simulation. No QQ account login or actual messages.
export class QQAdapter {
  constructor({ownerId,gate}){this.ownerId=ownerId;this.gate=gate;this.seen=new Map();}
  receive(event){
    if(event.type!=='private'||String(event.senderId)!==String(this.ownerId))return {status:'ignored'};
    if(this.seen.has(String(event.messageId)))return this.seen.get(String(event.messageId));
    const m=event.text.match(/^(确认|取消)\s+([\w-]+)$/);let result;
    if(m){try{result=this.gate.decide({proposalId:m[2],decision:m[1]==='确认'?'confirm':'cancel',commandId:'qq:'+event.messageId});}catch(e){result={status:'rejected',reason:e.message};}}
    else result={status:'input',text:event.text};
    this.seen.set(String(event.messageId),result);return result;
  }
}
