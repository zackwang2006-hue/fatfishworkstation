export const sizes = Object.freeze({small:[260,360],medium:[320,440],large:[400,550]});
export function safeBounds(saved, areas) {
  const valid=areas.filter(a=>[a.x,a.y,a.width,a.height].every(Number.isFinite)&&a.width>0&&a.height>0);
  if(!valid.length)throw Error('NO_DISPLAY');
  const s=saved??{}, overlap=a=>Math.max(0,Math.min((s.x??0)+(s.width??320),a.x+a.width)-Math.max(s.x??0,a.x))*Math.max(0,Math.min((s.y??0)+(s.height??440),a.y+a.height)-Math.max(s.y??0,a.y));
  const area=valid.reduce((a,b)=>overlap(b)>overlap(a)?b:a);
  const width=Math.min(area.width,Math.max(240,Math.min(500,Number.isFinite(s.width)?Math.round(s.width):320)));
  const height=Math.min(area.height,Math.max(300,Math.min(650,Number.isFinite(s.height)?Math.round(s.height):440)));
  return {x:Math.round(Math.max(area.x,Math.min(area.x+area.width-width,Number.isFinite(s.x)?s.x:area.x+area.width-width-24))),y:Math.round(Math.max(area.y,Math.min(area.y+area.height-height,Number.isFinite(s.y)?s.y:area.y+area.height-height-24))),width,height};
}
export function presentation(snapshot={},wake={},voice={}) {
  const state={kind:'idle',conversation_id:null,proposal_id:null};
  if(voice.recording)return {...state,kind:'recording',conversation_id:voice.conversation_id??null};
  if(wake.state==='listening')return {...state,kind:'listening'};
  const proposal=snapshot.agent?.proposals?.find(p=>p.status==='pending');
  if(proposal)return {...state,kind:'confirmation',conversation_id:proposal.conversation_id,proposal_id:proposal.id};
  const run=snapshot.chat?.runs?.find(r=>['queued','running'].includes(r.status));
  if(run)return {...state,kind:'generating',conversation_id:run.conversation_id};
  return state;
}
