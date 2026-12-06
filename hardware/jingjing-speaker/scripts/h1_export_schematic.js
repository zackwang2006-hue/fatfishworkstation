// BOARD is supplied by the caller. Export only the actual saved native state.
if((await eda.dmt_Project.getCurrentProjectInfo())?.friendlyName!=='Jingjing-Speaker-H1')throw new Error('WRONG_PROJECT');
const wait=ms=>new Promise(r=>setTimeout(r,ms));
const board=(await eda.dmt_Board.getAllBoardsInfo()).find(b=>b.name===BOARD);
const out={board:BOARD,schematic:board.schematic.uuid,components:[],pages:[]};
for(const page of board.schematic.page){
 const tab=await eda.dmt_EditorControl.openDocument(page.uuid);await wait(500);
 await eda.sch_Document.save();
 const cc=await eda.sch_PrimitiveComponent.getAll();
 const real=cc.filter(c=>c.getState_SupplierId()||/^TP[1-4]$/.test(c.getState_Designator()||''));
 for(const c of real){
  const pins=await eda.sch_PrimitiveComponent.getAllPinsByPrimitiveId(c.getState_PrimitiveId());
  out.components.push({ref:c.getState_Designator(),code:c.getState_SupplierId()||'',page:page.uuid,
   pins:pins.map(p=>({pinNumber:String(p.pinNumber),pinName:p.pinName,noConnected:p.noConnected,pinType:p.pinType}))});
 }
 out.pages.push({name:page.name,uuid:page.uuid,components:real.length,wires:(await eda.sch_PrimitiveWire.getAll()).length,
  ports:cc.filter(c=>c.getState_ComponentType()==='netport').length});
}
await wait(5000);
const file=await eda.sch_ManufactureData.getNetlistFile(BOARD+'-native-netlist','JLCEDA');
if(!file)throw new Error('NO_NATIVE_NETLIST');
out.netlist=await file.text();
out.drc=await eda.sch_Drc.check(true,false,true);
return out;
