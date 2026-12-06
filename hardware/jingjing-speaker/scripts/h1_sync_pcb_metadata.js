// Synchronize editor-internal schematic identities after the visual-only repair.
// Preserve every native placement and verify the resulting physical networks.
if((await eda.dmt_Project.getCurrentProjectInfo())?.friendlyName!=='Jingjing-Speaker-H1')throw new Error('WRONG_PROJECT');
const b=(await eda.dmt_Board.getAllBoardsInfo()).find(b=>b.name==='MainPower');
await eda.dmt_EditorControl.openDocument(b.pcb.uuid);
const before=(await eda.pcb_PrimitiveComponent.getAll()).map(c=>({ref:c.getState_Designator(),x:c.getState_X(),y:c.getState_Y(),layer:c.getState_Layer(),rotation:c.getState_Rotation(),id:c.getState_PrimitiveId()}));
const imported=await eda.pcb_Document.importChanges(b.schematic.uuid,true);
const after=await eda.pcb_PrimitiveComponent.getAll();
if(after.length!==before.length)throw new Error('COUNT_CHANGED_'+after.length);
for(const p of before){
 const matches=after.filter(c=>c.getState_Designator()===p.ref);
 if(matches.length!==1)throw new Error('REF_MISMATCH_'+p.ref);
 await eda.pcb_PrimitiveComponent.modify(matches[0].getState_PrimitiveId(),{x:p.x,y:p.y,layer:p.layer,rotation:p.rotation});
}
await eda.pcb_Document.save();
await new Promise(r=>setTimeout(r,5000));
return {board:b.name,imported,placementsBefore:before,componentCount:after.length,drc:await eda.pcb_Drc.check(true,false,true)};
