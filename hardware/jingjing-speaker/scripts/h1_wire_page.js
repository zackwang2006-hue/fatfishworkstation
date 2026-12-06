// SPEC is prepended by make_h1_jobs.py. Only names from the reviewed electrical table are used.
if((await eda.dmt_Project.getCurrentProjectInfo())?.friendlyName!=='Jingjing-Speaker-H1')throw new Error('WRONG_PROJECT');
const wait=ms=>new Promise(r=>setTimeout(r,ms));
const board=(await eda.dmt_Board.getAllBoardsInfo()).find(b=>b.name===SPEC.board);
const page=board.schematic.page.find(p=>p.name.toLowerCase()===SPEC.page.toLowerCase());
if(!page)throw new Error('PAGE_MISSING');
await eda.dmt_EditorControl.openDocument(page.uuid);await wait(1000);
if((await eda.sch_PrimitiveWire.getAll()).length)throw new Error('PAGE_ALREADY_HAS_WIRES_REVIEW_BEFORE_RERUN');
const all=await eda.sch_PrimitiveComponent.getAll();
const prepared=[];
for(const part of SPEC.components){
 const c=all.find(c=>c.getState_Designator()===part.ref);
 if(!c)throw new Error('MISSING_'+part.ref);
 const pins=await eda.sch_PrimitiveComponent.getAllPinsByPrimitiveId(c.getState_PrimitiveId());
 for(const pin of pins){
  const n=String(pin.pinNumber);
  if(!(n in part.pins)&&!(part.nc_pins||[]).map(String).includes(n))throw new Error('UNASSIGNED_PIN_'+part.ref+'_'+n);
 }
 prepared.push({part,c,pins});
}
const out={board:SPEC.board,page:SPEC.page,connections:[],nc:[],wires:[]};
for(const {part,c,pins} of prepared){
 for(const p of pins){
  const n=String(p.pinNumber);
  if((part.nc_pins||[]).map(String).includes(n)){
   p.noConnected=true;await p.done();out.nc.push({ref:part.ref,pin:n});continue;
  }
  const net=part.pins[n];if(!net)throw new Error('EMPTY_NET_'+part.ref+'_'+n);
  const a=p.rotation*Math.PI/180,dx=Math.round(Math.cos(a)),dy=Math.round(Math.sin(a));
  const x=p.x+30*dx,y=p.y+30*dy;
  const port=await eda.sch_PrimitiveComponent.createNetPort('BI',net,x,y,(360-p.rotation)%360,false);
  const attributes=await eda.sch_PrimitiveAttribute.get(await eda.sch_PrimitiveAttribute.getAllPrimitiveId(port.getState_PrimitiveId()));
  const label=attributes.find(a=>a.getState_Key()==='Name');
  if(!label)throw new Error('PORT_NAME_ATTRIBUTE_MISSING');
  // LCEDA 4.1.71 attribute API scales this input by 100 in persisted SCH units.
  // 0.07 produces a measured 7-unit label; unlike PrimitiveText's fontSize.
  await eda.sch_PrimitiveAttribute.modify(label.getState_PrimitiveId(),{valueVisible:true,keyVisible:false,fontSize:0.07,color:'#135C93'});
  const terminal=(await eda.sch_PrimitiveComponent.getAllPinsByPrimitiveId(port.getState_PrimitiveId()))[0];
  if(!terminal)throw new Error('PORT_WITHOUT_TERMINAL');
  const line=(p.x===terminal.x||p.y===terminal.y)?[p.x,p.y,terminal.x,terminal.y]:[p.x,p.y,x,p.y,terminal.x,terminal.y];
  const w=await eda.sch_PrimitiveWire.create(line);
  out.wires.push(w.getState_PrimitiveId());
  // A real net port terminates each stub; the port owns the electrical name.
  // Unnamed wire inherits that name and has no floating dangling endpoint.
  out.connections.push({ref:part.ref,pin:n,net,x:p.x,y:p.y});
 }
}
await eda.sch_Document.save();await wait(5000);
out.drc=await eda.sch_Drc.check(true,false,true);
const tab=await eda.dmt_EditorControl.openDocument(page.uuid);
await eda.dmt_EditorControl.zoomToAllPrimitives(tab);await wait(1000);
const image=await eda.dmt_EditorControl.getCurrentRenderedAreaImage(tab);
if(image)out.previewSaved=await eda.sys_FileSystem.saveFileToFileSystem('C:/Users/27726/Documents/LCEDA-Pro/projects/Jingjing-Speaker-H1/'+SPEC.page+'.png',image,undefined,true);
return out;
