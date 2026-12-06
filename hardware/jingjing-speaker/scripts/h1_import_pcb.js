// SPEC is injected from the reviewed board interface. This imports connectivity,
// board outline and mounting holes; it is NOT a routed manufacturing release.
if((await eda.dmt_Project.getCurrentProjectInfo())?.friendlyName!=='Jingjing-Speaker-H1')throw new Error('WRONG_PROJECT');
const wait=ms=>new Promise(r=>setTimeout(r,ms)),mil=mm=>mm/0.0254;
const b=(await eda.dmt_Board.getAllBoardsInfo()).find(b=>b.name===SPEC.board);
const tab=await eda.dmt_EditorControl.openDocument(b.pcb.uuid);await wait(1000);
if((await eda.pcb_PrimitiveComponent.getAll()).length)throw new Error('PCB_ALREADY_HAS_COMPONENTS');
if(!await eda.pcb_Layer.setTheNumberOfCopperLayers(4))throw new Error('LAYER_SETUP_FAILED');
const polygon=eda.pcb_MathPolygon.createPolygon([0,0,'L',mil(SPEC.width),0,mil(SPEC.width),mil(SPEC.height),0,mil(SPEC.height),0,0]);
await eda.pcb_PrimitivePolyline.create('',11,polygon,4,true);
for(let i=0;i<SPEC.holes.length;i++){
 const [x,y]=SPEC.holes[i];
 await eda.pcb_PrimitivePad.create(12,'H'+(i+1),mil(x),mil(y),0,['ELLIPSE',mil(2.7),mil(2.7)],'', ['ROUND',mil(2.7)],0,0,0,false,0,undefined,null,null,true);
}
await eda.pcb_PrimitiveString.create(3,mil(8),mil(3),'H1 UNROUTED / DO NOT FAB','default',24,4,3,0,false,0,false,true);
if(!await eda.pcb_Document.importChanges(b.schematic.uuid,true))throw new Error('SCHEMATIC_IMPORT_FAILED');
await wait(5000);
const comps=await eda.pcb_PrimitiveComponent.getAll();
if(comps.length!==SPEC.component_count)throw new Error('PCB_COMPONENT_COUNT_'+comps.length);
await eda.pcb_Document.save();await wait(5000);
const out={board:SPEC.board,pcb:b.pcb.uuid,stage:'CONNECTED_UNROUTED_PCB',fabricationReady:false,
 dimensions_mm:[SPEC.width,SPEC.height],copperLayers:await eda.pcb_Layer.getTheNumberOfCopperLayers(),components:[]};
for(const c of await eda.pcb_PrimitiveComponent.getAll()){
 out.components.push({ref:c.getState_Designator(),code:c.getState_SupplierId(),id:c.getState_PrimitiveId(),x_mm:c.getState_X()*0.0254,y_mm:c.getState_Y()*0.0254,rotation:c.getState_Rotation(),
 pins:await eda.pcb_PrimitiveComponent.getAllPinsByPrimitiveId(c.getState_PrimitiveId())});
}
out.holes=(await eda.pcb_PrimitivePad.getAll()).filter(p=>/^H[1-4]$/.test(p.getState_PadNumber())).map(p=>({ref:p.getState_PadNumber(),x_mm:p.getState_X()*0.0254,y_mm:p.getState_Y()*0.0254,hole:p.getState_Hole(),metallization:p.getState_Metallization()}));
out.drc=await eda.pcb_Drc.check(true,false,true);
await eda.dmt_EditorControl.zoomToAllPrimitives(tab);await wait(1000);
const img=await eda.dmt_EditorControl.getCurrentRenderedAreaImage(tab);
out.previewSaved=await eda.sys_FileSystem.saveFileToFileSystem('C:/Users/27726/Documents/LCEDA-Pro/projects/Jingjing-Speaker-H1/'+SPEC.board+'-imported-unrouted.png',img,undefined,true);
return out;
