// Read-only saved-project audit, reused after closing and reopening the copy.
const project=await eda.dmt_Project.getCurrentProjectInfo();
if(project?.friendlyName!=='Jingjing-Speaker-H1')throw new Error('WRONG_PROJECT');
const out={project,revision:'H1 connected schematic / preliminary key PCB placement',fabricationReady:false,boards:[]};
for(const b of await eda.dmt_Board.getAllBoardsInfo()){
 const item={board:b.name,schematic:b.schematic.uuid,pcb:b.pcb.uuid,schematicComponents:[],pages:[]};
 for(const page of b.schematic.page){
  await eda.dmt_EditorControl.openDocument(page.uuid);
  const real=(await eda.sch_PrimitiveComponent.getAll()).filter(c=>c.getState_SupplierId()||/^TP[1-4]$/.test(c.getState_Designator()||''));
  for(const c of real){
   const pp=await eda.sch_PrimitiveComponent.getAllPinsByPrimitiveId(c.getState_PrimitiveId());
   item.schematicComponents.push({ref:c.getState_Designator(),code:c.getState_SupplierId()||'',pins:pp.map(p=>({pinNumber:String(p.pinNumber),noConnected:p.noConnected,pinType:p.pinType}))});
  }
  item.pages.push({name:page.name,uuid:page.uuid,components:real.length,wires:(await eda.sch_PrimitiveWire.getAll()).length});
 }
 item.netlist=await (await eda.sch_ManufactureData.getNetlistFile(b.name+'-audit','JLCEDA')).text();
 // Escape non-ASCII JSON characters before the CLI transport. Its streaming
 // output can split multibyte UTF-8 vendor descriptions into replacement chars.
 // JSON.parse recovers identical native metadata; no property is omitted.
 item.netlist=item.netlist.replace(/[^\x00-\x7F]/g,c=>'\\u'+c.charCodeAt(0).toString(16).padStart(4,'0'));
 item.schematicDrc=await eda.sch_Drc.check(true,false,true);
 await eda.dmt_EditorControl.openDocument(b.pcb.uuid);
 item.copperLayers=await eda.pcb_Layer.getTheNumberOfCopperLayers();item.components=[];
 for(const c of await eda.pcb_PrimitiveComponent.getAll()){
  item.components.push({ref:c.getState_Designator(),code:c.getState_SupplierId()||'',layer:c.getState_Layer(),x_mm:c.getState_X()*.0254,y_mm:c.getState_Y()*.0254,rotation:c.getState_Rotation(),
    pins:await eda.pcb_PrimitiveComponent.getAllPinsByPrimitiveId(c.getState_PrimitiveId())});
 }
 item.holes=(await eda.pcb_PrimitivePad.getAll()).filter(p=>/^H[1-4]$/.test(p.getState_PadNumber())).map(p=>({ref:p.getState_PadNumber(),x_mm:p.getState_X()*.0254,y_mm:p.getState_Y()*.0254,hole:p.getState_Hole(),metallization:p.getState_Metallization()}));
 item.outlines=await eda.pcb_PrimitivePolyline.getAll(undefined,11);
 item.drc=await eda.pcb_Drc.check(true,false,true);
 out.boards.push(item);
}
return out;
