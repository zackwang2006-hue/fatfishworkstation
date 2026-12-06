// Read-only native verification. DRC is toolchain evidence, not functional approval.
const project = await eda.dmt_Project.getCurrentProjectInfo();
if(project?.friendlyName!=='Jingjing-Speaker-H0')throw new Error('WRONG_PROJECT');
const wait=ms=>new Promise(resolve=>setTimeout(resolve,ms));
const boards=await eda.dmt_Board.getAllBoardsInfo();
const result={project,stage:'H0_UNWIRED',fabricationReady:false,boards:[]};
for(const b of boards){
  const item={name:b.name,schematic:b.schematic.uuid,pcb:b.pcb.uuid};
  let tab=await eda.dmt_EditorControl.openDocument(b.schematic.page[0].uuid);
  await wait(1000);
  item.schematicComponents=(await eda.sch_PrimitiveComponent.getAll()).filter(c=>/^(U\d+|MIC\d+)$/.test(c.getState_Designator())).map(c=>({ref:c.getState_Designator(),id:c.getState_PrimitiveId()}));
  item.schematicDrc=await eda.sch_Drc.check(true,false,true);
  tab=await eda.dmt_EditorControl.openDocument(b.pcb.uuid);
  await wait(1000);
  item.copperLayers=await eda.pcb_Layer.getTheNumberOfCopperLayers();
  item.pcbComponents=(await eda.pcb_PrimitiveComponent.getAll()).map(c=>({ref:c.getState_Designator(),x_mm:c.getState_X()*0.0254,y_mm:c.getState_Y()*0.0254,rotation:c.getState_Rotation()}));
  item.holes=(await eda.pcb_PrimitivePad.getAll()).filter(p=>/^H[1-4]$/.test(p.getState_PadNumber())).map(p=>({ref:p.getState_PadNumber(),x_mm:p.getState_X()*0.0254,y_mm:p.getState_Y()*0.0254,hole:p.getState_Hole(),metallization:p.getState_Metallization()}));
  item.pcbDrc=await eda.pcb_Drc.check(true,false,true);
  item.bounds=await eda.dmt_EditorControl.zoomToAllPrimitives(tab);
  await wait(1500);
  const blob=await eda.dmt_EditorControl.getCurrentRenderedAreaImage(tab);
  if(blob){
    item.preview={size:blob.size,type:blob.type};
    try{item.preview.saved=await eda.sys_FileSystem.saveFileToFileSystem('C:/Users/27726/Documents/LCEDA-Pro/projects/Jingjing-Speaker-H0/'+b.name+'-H0.png',blob,undefined,true);}
    catch(e){item.preview.saveError=String(e);}
  }
  result.boards.push(item);
}
return result;
