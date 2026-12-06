// BOARD and PLACEMENTS are caller-supplied reviewed preliminary coordinates.
if((await eda.dmt_Project.getCurrentProjectInfo())?.friendlyName!=='Jingjing-Speaker-H1')throw new Error('WRONG_PROJECT');
const wait=ms=>new Promise(r=>setTimeout(r,ms)),mil=mm=>mm/0.0254;
const board=(await eda.dmt_Board.getAllBoardsInfo()).find(b=>b.name===BOARD);
const tab=await eda.dmt_EditorControl.openDocument(board.pcb.uuid);
const comps=await eda.pcb_PrimitiveComponent.getAll();
const out={board:BOARD,stage:'PRELIMINARY_KEY_PLACEMENT_UNROUTED',fabricationReady:false,placed:[]};
// Keep unplaced components in an explicit off-board staging grid for review.
let index=0;
for(const c of comps){
 if(PLACEMENTS.some(p=>p.ref===c.getState_Designator()))continue;
 const x=80+(index%8)*10,y=8+Math.floor(index/8)*10;index++;
 await eda.pcb_PrimitiveComponent.modify(c.getState_PrimitiveId(),{x:mil(x),y:mil(y),rotation:0,layer:1});
}
for(const p of PLACEMENTS){
 const c=comps.find(c=>c.getState_Designator()===p.ref);if(!c)throw new Error('MISSING_'+p.ref);
 const [x,y]=p.native_origin_uv_mm;
 const nativeAngle=p.side==='B'?(p.rotation_deg+180)%360:p.rotation_deg;
 await eda.pcb_PrimitiveComponent.modify(c.getState_PrimitiveId(),{x:mil(x),y:mil(y),rotation:nativeAngle,layer:p.side==='B'?2:1});
 const actual=await eda.pcb_PrimitiveComponent.get(c.getState_PrimitiveId());
 out.placed.push({ref:p.ref,x_mm:actual.getState_X()*.0254,y_mm:actual.getState_Y()*.0254,rotation:actual.getState_Rotation(),layer:actual.getState_Layer(),
  pins:await eda.pcb_PrimitiveComponent.getAllPinsByPrimitiveId(c.getState_PrimitiveId())});
}
await eda.pcb_Document.save();await wait(5000);
out.staged=index;out.drc=await eda.pcb_Drc.check(true,false,true);
await eda.dmt_EditorControl.zoomToRegion(mil(-3),mil(BOARD==='MainPower'?68:63),mil(BOARD==='MainPower'?58:28),mil(-3),tab);await wait(1500);
const img=await eda.dmt_EditorControl.getCurrentRenderedAreaImage(tab);
out.previewSaved=await eda.sys_FileSystem.saveFileToFileSystem('C:/Users/27726/Documents/LCEDA-Pro/projects/Jingjing-Speaker-H1/'+BOARD+'-key-placement.png',img,undefined,true);
return out;
