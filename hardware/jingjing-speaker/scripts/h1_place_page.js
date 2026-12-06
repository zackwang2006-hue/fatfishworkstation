// SPEC and DEVICES are prepended by make_h1_jobs.py. Native source is archived by eda_cli.py.
if((await eda.dmt_Project.getCurrentProjectInfo())?.friendlyName!=='Jingjing-Speaker-H1')throw new Error('WRONG_PROJECT');
const wait=ms=>new Promise(r=>setTimeout(r,ms));
const board=(await eda.dmt_Board.getAllBoardsInfo()).find(b=>b.name===SPEC.board);
if(!board)throw new Error('BOARD_MISSING');
let page=board.schematic.page.find(p=>p.name.toLowerCase()===SPEC.page.toLowerCase());
let created=false;
if(!page){
 const available=board.schematic.page.find(p=>p.name==='P1');
 const uuid=available?.uuid||await eda.dmt_Schematic.createSchematicPage(board.schematic.uuid);
 await wait(1500);
 await eda.dmt_Schematic.modifySchematicPageName(uuid,SPEC.page);
 await wait(1500);page={uuid,name:SPEC.page};created=true;
}
await eda.dmt_EditorControl.openDocument(page.uuid);await wait(1000);
if(created){
 await eda.dmt_Schematic.modifySchematicPageTitleBlock(false,{});
 await eda.sch_PrimitiveText.create(40,790,'JINGJING H1 | '+SPEC.board+' | '+SPEC.page,0,'#183A52','Arial',16,true);
 await eda.sch_PrimitiveText.create(40,760,'Named nets connect across sheets. H1 DRAFT - NOT FABRICATION READY.',0,'#A03020','Arial',10);
}
const result={board:SPEC.board,page:SPEC.page,pageUuid:page.uuid,components:[],pinMismatches:[]};
for(const part of SPEC.components){
 const all=await eda.sch_PrimitiveComponent.getAll();
 let c=all.find(c=>c.getState_Designator()===part.ref);
 const existing=!!c;
 if(c&&(c.getState_SupplierId()||'')!==part.code)throw new Error('EXISTING_PART_CODE_MISMATCH_'+part.ref);
 if(!c){
  const device=DEVICES[part.code];if(!device)throw new Error('LIBRARY_DEVICE_MISSING_'+part.code);
  c=await eda.sch_PrimitiveComponent.create(device,part.x,part.y,undefined,0,false,part.add_into_bom!==false,true);
  await eda.sch_PrimitiveComponent.modify(c.getState_PrimitiveId(),{
   designator:part.ref,name:device.otherProperty?.Name||device.name,
   otherProperty:{...c.getState_OtherProperty(),'Jingjing Group':part.group,'Jingjing DNP':part.dnp?'YES':'NO','Jingjing Revision':'H1','Jingjing Value':part.value}
  });
 }
 let pins=await eda.sch_PrimitiveComponent.getAllPinsByPrimitiveId(c.getState_PrimitiveId());
 // Orient two-pin passives horizontally for legible adjacent net names.
 if(!existing&&pins.length===2&&/^[RCL]/.test(part.ref)&&pins.every(p=>p.rotation%180===90)){
  await eda.sch_PrimitiveComponent.modify(c.getState_PrimitiveId(),{rotation:90});
  pins=await eda.sch_PrimitiveComponent.getAllPinsByPrimitiveId(c.getState_PrimitiveId());
 }
 const actual=[...new Set(pins.map(p=>String(p.pinNumber)))].sort();
 const expected=[...new Set([...Object.keys(part.pins),...(part.nc_pins||[])].map(String))].sort();
 if(JSON.stringify(actual)!==JSON.stringify(expected))result.pinMismatches.push({ref:part.ref,actual,expected});
 result.components.push({ref:part.ref,code:part.code,id:c.getState_PrimitiveId(),existing,pins});
}
await eda.sch_Document.save();await wait(5000);
return result;
