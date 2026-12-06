// H0 device/library and mechanical baseline ONLY. No circuit connections yet.
// Run once in the dedicated Jingjing-Speaker-H0 local project.
const project = await eda.dmt_Project.getCurrentProjectInfo();
if (project?.friendlyName !== 'Jingjing-Speaker-H0') throw new Error('WRONG_PROJECT');
const wait = ms => new Promise(resolve => setTimeout(resolve, ms));
let boards = await eda.dmt_Board.getAllBoardsInfo();
if (boards.length !== 1 || boards[0].name !== 'Board1') throw new Error('EXPECTED_NEW_H0_PROJECT');
if (!await eda.dmt_Board.modifyBoardName('Board1','MainPower')) throw new Error('RENAME_FAILED');
await wait(1000);
const second = await eda.dmt_Board.createBoard();
await wait(1000);
if (!second || !await eda.dmt_Board.modifyBoardName(second,'AudioFrontEnd')) throw new Error('AUDIO_BOARD_FAILED');
await wait(3000);
boards = await eda.dmt_Board.getAllBoardsInfo();
const designs = [
  {name:'MainPower', w:65,h:55, holes:[[5,5],[60,5],[5,50],[60,50]], parts:[
    {ref:'U1',code:'C2913202',sx:230,sy:420,x:32.5,y:39},
    {ref:'U2',code:'C141836',sx:530,sy:580,x:14,y:15},
    {ref:'U3',code:'C80670',sx:800,sy:580,x:27,y:15},
    {ref:'U4',code:'C132554',sx:560,sy:320,x:48,y:15},
    {ref:'U5',code:'C112137',sx:820,sy:320,x:48,y:30}
  ]},
  {name:'AudioFrontEnd',w:60,h:25,holes:[[4,4],[56,4],[4,21],[56,21]],parts:[
    {ref:'U101',code:'C365743',sx:300,sy:440,x:26,y:13},
    {ref:'U102',code:'C962342',sx:700,sy:440,x:39,y:13},
    {ref:'MIC101',code:'C481302',sx:250,sy:150,x:8,y:16},
    {ref:'MIC102',code:'C481302',sx:650,sy:150,x:52,y:16}
  ]}
];
const out = {stage:'H0_UNWIRED_LIBRARY_AND_MECHANICAL_BASELINE',fabricationReady:false,boards:[]};
for (const spec of designs) {
  const b = boards.find(x => x.name === spec.name);
  if (!b) throw new Error('BOARD_MISSING_'+spec.name);
  await eda.dmt_EditorControl.openDocument(b.schematic.page[0].uuid);
  await wait(1000);
  const existing = (await eda.sch_PrimitiveComponent.getAll()).filter(c=>/^(U\d+|MIC\d+)$/.test(c.getState_Designator()));
  if (existing.length) throw new Error('SCHEMATIC_NOT_EMPTY_'+spec.name);
  await eda.sch_PrimitiveText.create(80,740,'H0 DEVICE INVENTORY - UNWIRED - NOT FABRICATION READY',0,'#C00000','Arial',16,true);
  const pinRecords=[];
  for (const part of spec.parts) {
    const found = await eda.lib_Device.search(part.code,undefined,undefined,undefined,5,1);
    const device = found.find(x=>x.supplierId===part.code);
    if (!device) throw new Error('EXACT_LCSC_PART_NOT_FOUND_'+part.code);
    const comp = await eda.sch_PrimitiveComponent.create(device,part.sx,part.sy,undefined,0,false,true,true);
    await eda.sch_PrimitiveComponent.modify(comp.getState_PrimitiveId(),{designator:part.ref});
    pinRecords.push({ref:part.ref,code:part.code,name:device.name,deviceUuid:device.uuid,
      footprintUuid:device.footprintUuid,footprintName:device.footprintName,
      pins:await eda.sch_PrimitiveComponent.getAllPinsByPrimitiveId(comp.getState_PrimitiveId())});
  }
  if (!await eda.sch_Document.save()) throw new Error('SCH_SAVE_FAILED');
  await wait(5000);
  await eda.dmt_EditorControl.openDocument(b.pcb.uuid);
  await wait(1000);
  if (!await eda.pcb_Layer.setTheNumberOfCopperLayers(4)) throw new Error('LAYER_SET_FAILED');
  const mil = mm => mm/0.0254;
  const poly = eda.pcb_MathPolygon.createPolygon([0,0,'L',mil(spec.w),0,mil(spec.w),mil(spec.h),0,mil(spec.h),0,0]);
  const outline = await eda.pcb_PrimitivePolyline.create('',11,poly,4,true);
  const holes=[];
  for (let i=0;i<spec.holes.length;i++) {
    const [x,y] = spec.holes[i];
    const p = await eda.pcb_PrimitivePad.create(12,'H'+(i+1),mil(x),mil(y),0,
      ['ELLIPSE',mil(2.7),mil(2.7)],'', ['ROUND',mil(2.7)],0,0,0,false,0,undefined,null,null,true);
    holes.push(p.getState_PrimitiveId());
  }
  await eda.pcb_PrimitiveString.create(3,mil(6),mil(7),'H0 UNROUTED - DO NOT FAB','default',32,5,3,0,false,0,false,true);
  if (!await eda.pcb_Document.importChanges(b.schematic.uuid,true)) throw new Error('IMPORT_FAILED');
  await wait(2000);
  let comps = await eda.pcb_PrimitiveComponent.getAll();
  for (const part of spec.parts) {
    const c = comps.find(x=>x.getState_Designator()===part.ref);
    if (!c) throw new Error('PCB_COMPONENT_MISSING_'+part.ref);
    await eda.pcb_PrimitiveComponent.modify(c.getState_PrimitiveId(),{x:mil(part.x),y:mil(part.y),rotation:0});
  }
  if (!await eda.pcb_Document.save()) throw new Error('PCB_SAVE_FAILED');
  await wait(5000);
  out.boards.push({name:spec.name,schematic:b.schematic.uuid,page:b.schematic.page[0].uuid,pcb:b.pcb.uuid,
    dimensions_mm:[spec.w,spec.h],holes_mm:spec.holes,holeDiameter_mm:2.7,
    copperLayers:await eda.pcb_Layer.getTheNumberOfCopperLayers(),outline: outline.getState_PrimitiveId(),
    pcbComponentCount:(await eda.pcb_PrimitiveComponent.getAll()).length,pinRecords});
}
return out;
