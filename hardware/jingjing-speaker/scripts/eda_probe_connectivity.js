// Temporary, identified probes in our new project only; removed after evidence capture.
const project=await eda.dmt_Project.getCurrentProjectInfo();
if(project?.friendlyName!=='Jingjing-Speaker-H1')throw new Error('WRONG_PROJECT');
const wait=ms=>new Promise(r=>setTimeout(r,ms));
const board=(await eda.dmt_Board.getAllBoardsInfo()).find(b=>b.name==='MainPower');
await eda.dmt_EditorControl.openDocument(board.schematic.page[0].uuid);
const devices=await eda.lib_Device.search('C25804',undefined,undefined,undefined,10,1);
const device=devices.find(d=>d.supplierId==='C25804');
if(!device)throw new Error('NO_PART');
const out={device,parts:[],netlist:null};
const compIds=[],wireIds=[];
for(let i=0;i<2;i++){
 const c=await eda.sch_PrimitiveComponent.create(device,300+i*400,400,undefined,0,false,true,true);
 const id=c.getState_PrimitiveId();compIds.push(id);
 await eda.sch_PrimitiveComponent.modify(id,{designator:'R990'+(i+1)});
 const pins=await eda.sch_PrimitiveComponent.getAllPinsByPrimitiveId(id);
 for(let j=0;j<pins.length;j++){
  const p=pins[j],a=p.rotation*Math.PI/180;
  const w=await eda.sch_PrimitiveWire.create([p.x,p.y,p.x+40*Math.round(Math.cos(a)),p.y+40*Math.round(Math.sin(a))],j===0?'PROBE_A':'PROBE_B');
  wireIds.push(w.getState_PrimitiveId());
 }
 out.parts.push({id,pins,refAfterModify:(await eda.sch_PrimitiveComponent.get(id)).getState_Designator(),methods:Object.getOwnPropertyNames(Object.getPrototypeOf(pins[0]))});
}
await eda.sch_Document.save();await wait(5000);
out.refsBeforeExport=(await eda.sch_PrimitiveComponent.getAll()).map(c=>({ref:c.getState_Designator(),id:c.getState_PrimitiveId(),properties:c.getState_OtherProperty()}));
try{const file=await eda.sch_ManufactureData.getNetlistFile('h1-connectivity-probe','JLCEDA');out.netlist=await file.text();}
catch(e){out.error=String(e);}
out.drc=await eda.sch_Drc.check(true,false,true);
await eda.sch_PrimitiveWire.delete(wireIds);
await eda.sch_PrimitiveComponent.delete(compIds);
await eda.sch_Document.save();await wait(5000);
out.remainingRefs=(await eda.sch_PrimitiveComponent.getAll()).map(c=>c.getState_Designator()).filter(Boolean);
return out;
