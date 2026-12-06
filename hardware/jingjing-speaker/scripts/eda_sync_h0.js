// Dedicated H0 native project only. Align PCB holes/mics to mechanical/parameters.json.
const project = await eda.dmt_Project.getCurrentProjectInfo();
if (project?.friendlyName !== 'Jingjing-Speaker-H0') throw new Error('WRONG_PROJECT');
const wait = ms => new Promise(resolve => setTimeout(resolve, ms));
const boards = await eda.dmt_Board.getAllBoardsInfo();
const audio = boards.find(b=>b.name==='AudioFrontEnd');
await eda.dmt_EditorControl.openDocument(audio.pcb.uuid);
await wait(1000);
const pads = await eda.pcb_PrimitivePad.getAll();
const positions=[[4,4],[56,4],[4,21],[56,21]];
const changes=[];
for(let i=0;i<4;i++){
  const p=pads.find(p=>p.getState_PadNumber()==='H'+(i+1));
  if(!p)throw new Error('MISSING_HOLE_'+i);
  const target={x:positions[i][0]/0.0254,y:positions[i][1]/0.0254};
  changes.push({kind:'hole',ref:'H'+(i+1),old_mm:[p.getState_X()*0.0254,p.getState_Y()*0.0254],new_mm:positions[i]});
  await eda.pcb_PrimitivePad.modify(p.getState_PrimitiveId(),target);
}
const components=await eda.pcb_PrimitiveComponent.getAll();
for(const [ref,x,y] of [['MIC101',8,16],['MIC102',52,16]]){
  const c=components.find(c=>c.getState_Designator()===ref);
  if(!c)throw new Error('MISSING_MIC_'+ref);
  changes.push({kind:'microphone',ref,old_mm:[c.getState_X()*0.0254,c.getState_Y()*0.0254],new_mm:[x,y]});
  await eda.pcb_PrimitiveComponent.modify(c.getState_PrimitiveId(),{x:x/0.0254,y:y/0.0254});
}
await eda.pcb_Document.save();
await wait(5000);
return {status:'H0_COORDINATES_SYNCHRONIZED',fabricationReady:false,changes};
