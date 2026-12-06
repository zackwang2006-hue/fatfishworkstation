"""Headless editable BRep calibration coupons. Never modifies character geometry."""
from pathlib import Path
import json, math, hashlib, datetime
import cadquery as cq
import trimesh
import numpy as np

ROOT=Path(__file__).resolve().parent
P=json.loads((ROOT/'parameters.json').read_text(encoding='utf-8'))
OUT=ROOT/'output'; OUT.mkdir(exist_ok=True)
(ROOT/'evidence').mkdir(exist_ok=True)
GAPS=P['clearance_per_side_or_radial_mm']
PARTS=[]; TESTS=[]
def sha(p): return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def box(x,y,z,dx,dy,dz): return cq.Workplane('XY').box(dx,dy,dz,centered=False).translate((x,y,z)).val()
def cyl(x,y,z,r,h): return cq.Solid.makeCylinder(r,h,cq.Vector(x,y,z),cq.Vector(0,0,1))
def base(x,y,z):
    s=box(0,0,0,x,y,z)
    # Deliberate 2 mm clipped lower-left corner is the physical orientation key.
    cut=cq.Workplane('XY').polyline([(0,0),(2,0),(0,2)]).close().extrude(z+2).translate((0,0,-1)).val()
    return s.cut(cut)
SEG={0:'ab cdef'.replace(' ',''),1:'bc',2:'abdeg',3:'abcdg',4:'bcfg',5:'acdfg',6:'acdefg',7:'abc',8:'abcdefg',9:'abcdfg'}
def digit(s,n,x,y,z):
    # 4x7 mm number, 1 mm wide, .8 mm deep. Every cut has a sound 1 mm feature.
    r={'a':(x,y+6,4,1),'b':(x+3,y+3.5,1,2.5),'c':(x+3,y+1,1,2.5),'d':(x,y,4,1),'e':(x,y+1,1,2.5),'f':(x,y+3.5,1,2.5),'g':(x,y+3,4,1)}
    for k in SEG[n]:
        a,b,w,h=r[k]; s=s.cut(box(a,b,z-.8,w,h,.9))
    return s
def label(s,num,z): return digit(digit(s,num//10,3,2,z),num%10,9,2,z)
def feat(cid,i,kind,**kw):
    f={'id':f'{cid}-F{i:02}','kind':kind,**kw}
    TESTS.append({'feature_id':f['id'],'coupon_id':cid,'nominal':f,'actual_measurements':[],'fit_result':None,'crack_or_damage':None,'notes':None})
    return f
def emit(num,name,solid,features,build_note):
    cid=f'C{num:02}'; solid=solid.clean()
    assert solid.isValid(), (cid,'invalid')
    assert len(solid.Solids())==1, (cid,'multiple bodies',len(solid.Solids()))
    step=OUT/f'{cid}_{name}.step'; stl=OUT/f'{cid}_{name}.stl'
    cq.exporters.export(solid,str(step))
    cq.exporters.export(solid,str(stl),tolerance=.01,angularTolerance=.1)
    # Re-import STEP and re-weld STL; do not trust only the generator's in-memory body.
    rd=cq.importers.importStep(str(step)).val()
    m=trimesh.load_mesh(stl,process=True)
    comps=m.split(only_watertight=False)
    assert rd.isValid() and len(rd.Solids())==1
    assert m.is_watertight and m.is_winding_consistent and len(comps)==1 and m.volume>0,(cid,'STL readback')
    q={'id':cid,'name':name,'step':{'path':str(step.relative_to(ROOT)).replace('\\','/'),'sha256':sha(step)},'stl':{'path':str(stl.relative_to(ROOT)).replace('\\','/'),'sha256':sha(stl)},'volume_cad_mm3':solid.Volume(),'volume_stl_mm3':m.volume,'bounds_mm':m.bounds.tolist(),'STEP_valid':rd.isValid(),'STEP_solids':len(rd.Solids()),'STL_watertight':m.is_watertight,'STL_connected_components':len(comps),'features':features,'build_note':build_note,'label':f'Engraved {num:02}, notch at min-X/min-Y corner; all features are local coupon mm'}
    PARTS.append(q); print(cid,name,'PASS',round(m.volume,3),flush=True)

# C01/C03 female bores; each row has five candidate clearances in increasing X.
for num,key,name in [(1,'locator_pin','locator_holes'),(3,'arm_pin','arm_holes')]:
    spec=P[key]; height=spec['blind_hole_depth']+2
    s=label(base(90,27,height),num,height); fs=[]
    for i,c in enumerate(GAPS):
        x=16+16*i; y=18; d=spec['diameter']+2*c
        s=s.cut(cyl(x,y,2,d/2,height-2+.2))
        fs.append(feat(f'C{num:02}',i+1,'blind_round_hole',centre_top_mm=[x,y,height],axis_into_part=[0,0,-1],diameter_mm=d,depth_mm=spec['blind_hole_depth'],nominal_mate_diameter_mm=spec['diameter'],radial_clearance_mm=c,bottom_floor_mm=2))
    emit(num,name,s,fs,'Print same batch as matching pin; no support in bores; tilt/open bores to wash. Blind coupon holes are accessible, not sealed cavities.')
for num,key,name in [(2,'locator_pin','locator_pin'),(4,'arm_pin','arm_pin')]:
    sp=P[key]; s=label(base(22,20,3),num,3).fuse(cyl(16,14,3,sp['diameter']/2,sp['length']))
    f=feat(f'C{num:02}',1,'printed_pin',axis=[0,0,1],base_centre_mm=[16,14,3],diameter_mm=sp['diameter'],free_length_mm=sp['length'])
    emit(num,name,s,[f],'Measure printed pin independently; repeat female fit with measured commercial gauge pin to separate hole and pin errors.')

# C05: M2 side-load hex pockets. Hex circumradius AF/sqrt(3), rotated so flats face +/-X.
s=label(base(90,30,5),5,5); fs=[]
for i,c in enumerate(GAPS):
    x=16+16*i; y=19; af=4+2*c; r=af/math.sqrt(3)
    pts=[(x+r*math.cos(math.radians(30+60*j)),y+r*math.sin(math.radians(30+60*j))) for j in range(6)]
    pocket=cq.Workplane('XY').polyline(pts).close().extrude(1.9).translate((0,0,1.4)).val()
    entry=box(x-af/2,0,1.4,af,y,1.9)
    s=s.cut(pocket.fuse(entry)).cut(cyl(x,y,-.1,1.2,5.2))
    fs.append(feat('C05',i+1,'side_entry_M2_nut_pocket',centre_mm=[x,y,2.35],axis=[0,0,1],entry_direction=[0,1,0],AF_mm=af,height_mm=1.9,nominal_metal_AF_mm=4,nominal_metal_thickness_mm=1.6,clearance_per_flat_mm=c,axial_extra_total_mm=.3,through_hole_diameter_mm=2.4,pocket_Z_interval_mm=[1.4,3.3]))
emit(5,'M2_captured_nut',s,fs,'Use purchased M2 nut, no printed thread. Side entry remains open; pocket wash/fit and wrench/rotation retention are tested separately.')

# C06: pockets for both real magnet sizes. Their procurement tolerances are not printer tolerances.
s=label(base(90,41,4),6,4); fs=[]
for row,mag in enumerate(P['magnets']):
    for i,c in enumerate(GAPS):
        x=16+16*i; y=18+16*row; d=mag['diameter']+2*c
        s=s.cut(cyl(x,y,2.8,d/2,1.3))
        fs.append(feat('C06',row*5+i+1,'magnet_pocket',centre_top_mm=[x,y,4],axis_into_part=[0,0,-1],diameter_mm=d,depth_mm=1.2,nominal_magnet_diameter_mm=mag['diameter'],nominal_magnet_thickness_mm=1,radial_clearance_mm=c,nominal_axial_extra_mm=.2,manufacturer_dim_tolerance_mm=.1,SKU=mag['source']))
emit(6,'magnet_pockets',s,fs,'Trial adhesive and polarity on coupon; 1.2 depth is calibration candidate, not exact copy of all curved magnet seats or approved retention.')

s=label(base(90,29,6),7,6); fs=[]
for i,c in enumerate(GAPS):
    x=16+16*i; y=19; d=2+2*c; hd=3.8+2*c
    s=s.cut(cyl(x,y,-.1,d/2,6.2)).cut(cyl(x,y,3.8,hd/2,2.3))
    fs.append(feat('C07',i+1,'M2_screw_through_and_head',axis=[0,0,1],centre_top_mm=[x,y,6],through_diameter_mm=d,head_counterbore_diameter_mm=hd,counterbore_depth_mm=2.2,nominal_screw_body_diameter_mm=2,nominal_head_diameter_mm=3.8,nominal_head_height_mm=2,radial_clearance_mm=c))
emit(7,'M2_screw_clearances',s,fs,'Actual metal head size must be measured; head bearing contact, tool entry, and fit are separate results. Do not cut or print M2 threads.')

s=label(base(90,27,8.2),8,8.2); fs=[]
for i,c in enumerate(GAPS):
    x=16+16*i; y=18; w=10+2*c; t=3+2*c
    s=s.cut(box(x-w/2,y-t/2,2,w,t,6.3))
    fs.append(feat('C08',i+1,'rectangular_blind_socket',centre_top_mm=[x,y,8.2],axis_into_part=[0,0,-1],width_X_mm=w,thickness_Y_mm=t,depth_mm=6.2,nominal_tongue_width_mm=10,nominal_tongue_thickness_mm=3,clearance_per_side_mm=c))
emit(8,'tongue_socket_ladder',s,fs,'Generic concealed joint calibration; does not replace full curved seam warp/pitch test. No paint on fit surfaces unless testing paint accumulation intentionally.')
s=label(base(26,23,3),9,3).fuse(box(13,15,3,10,3,6))
emit(9,'tongue_key',s,[feat('C09',1,'rectangular_tongue',bounds_mm=[[13,15,3],[23,18,9]],width_X_mm=10,thickness_Y_mm=3,free_length_mm=6,axis=[0,0,1])],'Fit separately into each C08 socket, never force all five as one assembly.')

s=label(base(90,30,5),10,5); fs=[]
for i,c in enumerate(GAPS):
    x=18+16*i
    s=s.cut(box(x-c/2,13,2,c,13,3.2))
    fs.append(feat('C10',i+1,'visible_seam_slit',centre_mm=[x,19.5,5],gap_total_mm=c,depth_mm=3,length_mm=13,bottom_floor_mm=2,definition='TOTAL face-to-face gap, not radial/per-side clearance'))
emit(10,'seam_paint_slits',s,fs,'This is a paint-closing/cleanability challenge slit, NOT a moving joint. Smallest .15 may not resolve. Spray test only after unpainted measurements.')

s=label(base(72,38,3),11,3); fs=[]
for i in range(3):
    x0=16+18*i
    fs.append(feat('C11',i+1,'paint_measurement_zone',rectangle_XY_mm=[[x0,13],[x0+14,34]],nominal_thickness_mm=3,intended_finish=['masked bare control','primer only','primer + color + clear'][i],measure_points_XY_mm=[[x0+3,18],[x0+7,24],[x0+11,30]]))
    if i<2: s=s.cut(box(x0+15.5,12,2.2,1,23,1))
emit(11,'paint_mask_swatch',s,fs,'Keep control zone masked; use same substrate/cure as character. Record before/after thickness at same points and paint adhesion observation. No assumed coating thickness.')

s=label(base(100,43,3),12,3); fs=[]
for i,t in enumerate(P['thin_walls']['thicknesses']):
    x=16+10*i; s=s.fuse(box(x-t/2,14,3,t,8,8))
    fs.append(feat('C12',i+1,'thin_wall_challenge',bounds_mm=[[x-t/2,14,3],[x+t/2,22,11]],thickness_X_mm=t,free_height_mm=8,length_Y_mm=8))
for i,d in enumerate(P['thin_pins']['diameters']):
    x=20+16*i; s=s.fuse(cyl(x,33,3,d/2,6))
    fs.append(feat('C12',9+i,'thin_column_challenge',base_centre_mm=[x,33,3],axis=[0,0,1],diameter_mm=d,free_height_mm=6))
emit(12,'thin_feature_challenges',s,fs,'Fragile challenge features, not approved body minima. Handle with eye protection. Separate support-removal and cured-bend observations; no unsupported strength claims.')

report={'revision':P['revision'],'status':'CAD_AND_FILE_READBACK_PASS_NOT_PRINTED','created_utc':datetime.datetime.now(datetime.timezone.utc).isoformat(),'parameters_sha256':sha(ROOT/'parameters.json'),'generator_sha256':sha(__file__),'units':'mm','parts':sorted(PARTS,key=lambda x:x['id']),'count':len(PARTS),'physical_label_scheme':P['labels'],'limits':['No actual material SKU, printer, layer, wash or cure selected.','No global compensation or role-model geometry change.','Nominal coupons do not validate full curved parts, creep, thermal performance or support removal.','Each STL is one connected closed body; printed gauge pins and purchased metal dimensions require separate measurements.']}
(ROOT/'coupon-manifest.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
template={'status':'UNMEASURED','batch':{'resin_manufacturer':None,'resin_SKU':None,'resin_lot':None,'machine':None,'layer_mm':None,'orientation':None,'support_strategy':None,'slicer_version':None,'scale_XYZ':None,'wash_solution':None,'wash_minutes':None,'dry_minutes':None,'post_cure_device':None,'post_cure_minutes':None,'post_cure_temperature_C':None,'print_date':None,'measurement_tool':None,'tool_resolution_mm':None,'paint_system':None},'protocol':{'replicas_minimum_candidate':3,'measurement_days':[1,3,7],'record_each_replica_separately':True,'do_not_force_fit':True,'criterion':'Select only after measured dimensions, assembly force, repeated fit and supplier review; blanks are not pass.'},'observation_record_schema':{'replica_id':None,'days_after_post_cure':None,'before_or_after_paint':None,'dimension_name':None,'measured_mm':None,'mating_item_actual_dimension_mm':None,'assembly_force_N':None,'retention_force_N':None,'damage':None,'photo_path':None,'operator':None,'notes':None},'features':TESTS}
(ROOT/'measurement-template.json').write_text(json.dumps(template,ensure_ascii=False,indent=2),encoding='utf-8')
print('COMPLETE',len(PARTS),'parts',len(TESTS),'features',flush=True)
