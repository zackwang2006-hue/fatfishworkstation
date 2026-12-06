const project=await eda.dmt_Project.getCurrentProjectInfo();
if(project?.friendlyName!=='Jingjing-Speaker-H1')throw new Error('WRONG_PROJECT');
const b=(await eda.dmt_Board.getAllBoardsInfo()).find(b=>b.name==='MainPower');
await eda.dmt_EditorControl.openDocument(b.schematic.page[0].uuid);
const d=(await eda.lib_Device.search('C25804',undefined,undefined,undefined,5,1)).find(d=>d.supplierId==='C25804');
const c=await eda.sch_PrimitiveComponent.create(d,300,400,undefined,0,false,true,true);
const id=c.getState_PrimitiveId();
await eda.sch_PrimitiveComponent.modify(id,{designator:'R9903'});
const pins=await eda.sch_PrimitiveComponent.getAllPinsByPrimitiveId(id);
for(const p of pins){p.noConnected=true;await p.done();}
await eda.sch_Document.save();await new Promise(r=>setTimeout(r,5000));
const out={pins:await eda.sch_PrimitiveComponent.getAllPinsByPrimitiveId(id),drc:await eda.sch_Drc.check(true,false,true)};
await eda.sch_PrimitiveComponent.delete([id]);
await eda.sch_Document.save();await new Promise(r=>setTimeout(r,5000));
return out;
