"""H8 C16-C20, real frozen S6 interface profiles, headless and source read-only."""
from pathlib import Path
import json,hashlib,math,datetime
import cadquery as cq
import trimesh
from OCP.BRepAdaptor import BRepAdaptor_Surface
from OCP.GeomAbs import GeomAbs_Cylinder,GeomAbs_Cone
ROOT=Path(__file__).resolve().parent;MECH=ROOT.parent;PROJ=MECH.parent
OUT=ROOT/'output';OUT.mkdir(parents=True,exist_ok=True)
(ROOT/'evidence').mkdir(exist_ok=True)
BASE=MECH/'H6-body/support'; GAPS=[.15,.2,.25,.3,.4]
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def dump(p,d):Path(p).write_text(json.dumps(d,ensure_ascii=False,indent=2),encoding='utf-8')
def box(x,y,z,w,d,h):return cq.Workplane('XY').box(w,d,h,centered=False).translate((x,y,z)).val()
def cyl(x,y,z0,z1,r):return cq.Solid.makeCylinder(r,z1-z0,cq.Vector(x,y,z0),cq.Vector(0,0,1))
def hx(x,y,z0,z1,af):return cq.Workplane('XY',origin=(x,y,z0)).polygon(6,af/math.cos(math.pi/6)).extrude(z1-z0).val()
def plate(w,d,h):return box(0,0,0,w,d,h).cut(cq.Workplane('XY').polyline([(0,0),(2,0),(0,2)]).close().extrude(h+2).translate((0,0,-1)).val())
SEG={0:'abcdef',1:'bc',2:'abdeg',3:'abcdg',4:'bcfg',5:'acdfg',6:'acdefg',7:'abc',8:'abcdefg',9:'abcdfg'}
def number(s,n,z):
 for nn,x in [(n//10,3),(n%10,9)]:
  r={'a':(x,8,4,1),'b':(x+3,5.5,1,2.5),'c':(x+3,3,1,2.5),'d':(x,2,4,1),'e':(x,3,1,2.5),'f':(x,5.5,1,2.5),'g':(x,5,4,1)}
  for k in SEG[nn]:
   a,b,w,h=r[k];s=s.cut(box(a,b,z-.8,w,h,.9))
 return s
SOURCE_NAMES=['S6_01_upper_case','S6_02_bottom_cover','S6_03_steel_ballast_12mm','S6_13_cover_nut_1','S6_14_M2p5x6_cover_screw_1','S6_11_M3x18_root_screw_1','S6_10_root_washer_1','S6_07_M3x12_hex_foot_bolt_1','S6_08_level_nut_1','S6_09_foot_spacer_1']
sources=[];shapes={}
for n in SOURCE_NAMES:
 p=BASE/'output'/f'{n}.step';q=cq.importers.importStep(str(p)).val();assert q.isValid() and len(q.Solids())==1
 shapes[n]=q;sources.append({'name':n,'path_from_project':str(p.relative_to(PROJ)).replace('\\','/'),'sha256':sha(p),'valid_single_STEP':True,'volume_mm3':q.Volume()})
# Read analytic surfaces in the real cover at the four-fastener baseline, rather than trusting a box.
analytic=[]
for f in shapes['S6_02_bottom_cover'].Faces():
 a=BRepAdaptor_Surface(f.wrapped);c=f.Center()
 if abs(c.x+62)<3 and abs(c.y+53)<3:
  if a.GetType()==GeomAbs_Cylinder:analytic.append({'type':'cylinder','radius_mm':a.Cylinder().Radius(),'surface_centroid_mm':list(c.toTuple()),'area_mm2':f.Area()})
  if a.GetType()==GeomAbs_Cone:analytic.append({'type':'cone','reference_radius_mm':a.Cone().RefRadius(),'semiangle_rad':a.Cone().SemiAngle(),'surface_centroid_mm':list(c.toTuple()),'area_mm2':f.Area()})
assert sorted(round(x['radius_mm'],5) for x in analytic if x['type']=='cylinder')==[1.4,2.6]
assert abs(next(x['semiangle_rad'] for x in analytic if x['type']=='cone')-math.pi/4)<1e-10
interfaces={
 'M2p5_cover':{'role':'printed upper nut pocket and printed bottom-cover screw clearance','world_axes_xy':[[-62,-53],[62,-53],[-62,73],[62,73]],'axis':[0,0,1],'upper_pocket_AF_mm':5.2,'upper_pocket_Z_mm':[-15.6,-13.3],'metal_nut_AF_mm':5,'metal_nut_Z_mm':[-15.5,-13.5],'upper_shank_diameter_mm':2.8,'upper_pocket_entry_direction_first_mount':[1,0,0],'lower_cover_Z_mm':[-19,-17],'lower_through_diameter_mm':2.8,'lower_mouth_diameter_mm':5.2,'mouth_cyl_Z_mm':[-19,-18.75],'cone_Z_mm':[-18.75,-17.55],'cone_included_angle_deg':90,'screw_head_max_diameter_mm':5,'screw_shank_diameter_mm':2.5,'screw_head_bottom_Z_mm':-19,'screw_head_cone_Z_mm':[-18.75,-17.5],'screw_tip_Z_mm':-13},
 'M3_root':{'role':'steel ballast shank hole plus printed cover tool access; NOT a printed bearing replacement','world_axes_xy':[[-5,36],[5,36],[-5,48],[5,48]],'axis':[0,0,1],'steel_shank_hole_diameter_mm':3.4,'printed_cover_tool_hole_diameter_mm':6.6,'cap_head_diameter_mm':5.5,'cap_head_height_mm':3,'washer_OD_mm':6,'washer_ID_mm':3.2,'washer_thickness_mm':.5,'cover_tool_radial_clearance_to_head_mm':.55,'cover_tool_radial_clearance_to_washer_mm':.3},
 'M3_foot':{'role':'steel captured nut/steel spacer load path, plastic cover only clearance','world_axes_xy':[[-67,-30],[67,-30],[0,73.5]],'axis':[0,0,1],'steel_pocket_AF_mm':5.8,'steel_pocket_opening_Z_mm':-16,'steel_pocket_roof_Z_mm':-12.6,'actual_pocket_depth_mm':3.4,'metal_nut_AF_mm':5.5,'metal_nut_thickness_mm':2.4,'steel_hole_diameter_mm':3.4,'spacer_OD_mm':8,'spacer_ID_mm':3.4,'spacer_length_mm':3,'printed_cover_hole_diameter_mm':8.7,'nominal_spacer_radial_clearance_mm':.35,'hex_head_AF_mm':5.5,'hex_head_height_mm':2,'load_rule':'Rubber→metal hex head→3mm steel spacer→steel ballast. Polymer coupon cannot qualify this compression path.'}}
dump(ROOT/'base-interface-source.json',{'status':'FROZEN_STEP_PROFILE_EXTRACTION_AND_SOURCE_DIMENSION_MAP','sources':sources,'support_parameters':{'path':str((BASE/'parameters.json').relative_to(PROJ)).replace('\\','/'),'sha256':sha(BASE/'parameters.json')},'analytic_M2p5_cover_faces':analytic,'interfaces':interfaces,'source_script':{'path':str((MECH/'H6-body/build_support.py').relative_to(PROJ)).replace('\\','/'),'sha256':sha(MECH/'H6-body/build_support.py')},'limits':['Threads remain nominal CAD envelopes; actual purchased thread/head tolerance is unknown.','Profile coupons do not reproduce entire base warp, tool ergonomics or structural load.','SLA calibration c is per-flat/per-radius; no role-part geometry changes.']})
PARTS=[];MEAS=[]
def emit(n,name,s,fs,role,note):
 s=s.clean();assert s.isValid() and len(s.Solids())==1
 a=OUT/f'C{n:02}_{name}.step';b=a.with_suffix('.stl')
 cq.exporters.export(s,str(a));cq.exporters.export(s,str(b),tolerance=.01,angularTolerance=.1)
 rd=cq.importers.importStep(str(a)).val();m=trimesh.load_mesh(b,process=True)
 assert rd.isValid() and len(rd.Solids())==1 and m.is_watertight and m.volume>0 and len(m.split(only_watertight=False))==1
 p={'id':f'C{n:02}','name':name,'role':role,'step':{'path':a.relative_to(ROOT).as_posix(),'sha256':sha(a)},'stl':{'path':b.relative_to(ROOT).as_posix(),'sha256':sha(b)},'volume_cad_mm3':s.Volume(),'volume_stl_mm3':m.volume,'bounds_mm':m.bounds.tolist(),'STEP_valid':True,'STEP_solids':1,'STL_watertight':True,'STL_components':1,'features':fs,'note':note};PARTS.append(p)
 for f in fs:MEAS.append({'coupon_id':p['id'],'feature_id':f['id'],'nominal':f,'actual_observations':[],'fit_result':None,'antirotation_result':None,'damage':None,'notes':None})
 print(p['id'],'PASS',len(fs),'features',flush=True)

# C16: true M2.5 captured-nut profile plus five calibration widths. Nut enters along +X.
s=number(plate(34,112,7),16,7);fs=[]
for i,c in enumerate([.10]+GAPS):
 x=16;y=18+16*i;af=5+2*c
 s=s.cut(hx(x,y,1.4,3.7,af)).cut(box(x-.5,y-3.1,1.4,34-(x-.5)+.1,6.2,2.3)).cut(cyl(x,y,-.1,5.5,1.4))
 fs.append({'id':f'C16-F{i+1:02}','kind':'M2p5_printed_captured_nut_pocket','mode':'current_baseline' if i==0 else 'calibration_candidate','centre_mm':[x,y,2.55],'nut_axis':[0,0,1],'entry_from':[1,0,0],'AF_mm':af,'depth_Z_mm':2.3,'pocket_Z_interval_mm':[1.4,3.7],'nominal_nut_AF_mm':5,'nominal_nut_thickness_mm':2,'clearance_per_flat_mm':c,'hole_diameter_mm':2.8,'closed_roof_thickness_over_hole_mm':1.5,'original_world_axis_mm':[-62,-53],'profile_translation_from_source_Z_mm':18.4 if False else 17,'note':'Pocket Z maps actual -15.6..-13.3 plus17. Coupon roof shortened from original17-high post, pocket and entry section retained.'})
emit(16,'M2p5_captive_nut',s,fs,'polymer_fit_coupon','Baseline AF5.2 is only .1 per flat and may bind. Largest AF5.8 exceeds AF5 nut corner diameter5.7735: may lose antirotation. No printed threads.')

# C17: actual 2 mm cover and 90-degree conical profile, then five radial clearance candidates.
s=number(plate(112,29,2),17,2);fs=[]
for i,c in enumerate([None]+GAPS):
 x=16+16*i;y=19;small=2.8 if c is None else 2.5+2*c;big=5.2 if c is None else 5+2*c;rise=(big-small)/2
 s=s.cut(cyl(x,y,-.1,2.1,small/2)).cut(cyl(x,y,-.1,.25,big/2)).cut(cq.Solid.makeCone(big/2,small/2,rise,cq.Vector(x,y,.25),cq.Vector(0,0,1)))
 fs.append({'id':f'C17-F{i+1:02}','kind':'M2p5_90deg_countersink','mode':'current_baseline' if c is None else 'calibration_candidate','centre_lower_face_mm':[x,y,0],'axis_into_plate':[0,0,1],'plate_thickness_mm':2,'through_diameter_mm':small,'mouth_diameter_mm':big,'mouth_cyl_depth_mm':.25,'cone_height_mm':rise,'cone_included_angle_deg':90,'body_radial_clearance_mm':(small-2.5)/2,'head_radial_clearance_mm':(big-5)/2,'nominal_metal_head_OD_mm':5,'nominal_metal_shank_OD_mm':2.5,'source_lower_face_Z_mm':-19})
emit(17,'M2p5_cover_countersink',s,fs,'polymer_screw_clearance_coupon','Actual baseline keeps unequal body .15/head .10 radial clearances. Inspect flushness and remaining annular material; do not substitute a cylindrical head pocket.')

# C18: steel shank-hole dimensions and plastic tool access reproduced in a resin GAUGE only.
s=number(plate(72,38,3),18,3);fs=[]
for i,(x,d,role) in enumerate([(20,3.4,'steel_M3_shank_hole_gauge'),(40,6.6,'printed_cover_cap_tool_opening'),(60,3.2,'metal_washer_ID_gauge')]):
 y=24;s=s.cut(cyl(x,y,-.1,3.1,d/2));fs.append({'id':f'C18-F{i+1:02}','kind':role,'centre_mm':[x,y,0],'axis':[0,0,1],'diameter_mm':d,'depth_mm':3,'real_functional_thickness_mm':{'steel_M3_shank_hole_gauge':12,'printed_cover_cap_tool_opening':2,'metal_washer_ID_gauge':.5}[role],'thickness_not_reproduced':True,'mating_head_diameter_mm':5.5 if i==1 else None,'mating_washer_OD_mm':6 if i==1 else None})
emit(18,'M3_root_access_gauge',s,fs,'mixed_interface_clearance_gauge_NO_LOAD','Only cross-section clearance tested. Resin 3mm gauge does NOT replace 12mm steel, washer bearing, screw preload, full tool path or thread engagement.')

# C19: actual steel captured-nut hole/profile as a clearly non-load-bearing inspection gauge.
s=number(plate(30,30,6.4),19,6.4).cut(hx(20,20,-.1,3.4,5.8)).cut(cyl(20,20,-.1,6.5,1.7))
emit(19,'M3_steel_nut_profile_gauge',s,[{'id':'C19-F01','kind':'steel_M3_captured_nut_profile_gauge','opening_centre_mm':[20,20,0],'axis_into_part':[0,0,1],'pocket_AF_mm':5.8,'depth_mm':3.4,'through_diameter_mm':3.4,'nominal_metal_nut_AF_mm':5.5,'nominal_metal_nut_thickness_mm':2.4,'clearance_per_flat_mm':.15,'nominal_axial_free_space_mm':1,'source_world_axis_mm':[-67,-30],'source_steel_bottom_Z_mm':-16,'source_bearing_roof_Z_mm':-12.6}],'metal_profile_gauge_NO_LOAD','Replicates steel pocket shape for actual M3 nut fit only. The real nut bears steel at -12.6; do not use this resin gauge in the base load path.')

# C20: cover-to-steel-spacer opening and five printing calibration choices.
s=number(plate(112,31,2),20,2);fs=[]
for i,c in enumerate([.35]+GAPS):
 x=16+16*i;y=20;d=8+2*c;s=s.cut(cyl(x,y,-.1,2.1,d/2))
 fs.append({'id':f'C20-F{i+1:02}','kind':'printed_cover_spacer_clearance','mode':'current_baseline' if i==0 else 'calibration_candidate','centre_mm':[x,y,0],'axis':[0,0,1],'diameter_mm':d,'plate_thickness_mm':2,'nominal_spacer_OD_mm':8,'radial_clearance_mm':c,'nominal_hex_head_AF_mm':5.5,'nominal_hex_corner_diameter_mm':5.5/math.cos(math.pi/6),'source_world_axis_mm':[-67,-30]})
emit(20,'M3_foot_spacer_opening',s,fs,'polymer_cover_clearance_coupon','Contact must remain metal head→steel spacer→steel plate, not resin cover. Verify real spacer OD, hole size and centre error together; no load claim.')

dump(ROOT/'coupon-manifest.json',{'revision':'H8-base-coupons-01','status':'CAD_READBACK_ONLY_NOT_PRINTED','units':'mm','created_utc':datetime.datetime.now(datetime.timezone.utc).isoformat(),'generator_sha256':sha(__file__),'interface_source_sha256':sha(ROOT/'base-interface-source.json'),'reuses_H7_without_regeneration':{'delivery_manifest_sha256':sha(MECH/'H7-print-prep/delivery-manifest.json'),'existing_ids':'C01-C15'},'parts':PARTS,'count':len(PARTS),'limits':['Actual fasteners are CAD nominal envelopes, not certified purchased dimensions.','C18/C19 metal interface gauges cannot demonstrate resin load capacity or authorize replacing steel.','No frozen production part was changed; calibration choices remain unselected.']})
dump(ROOT/'measurement-template.json',{'status':'UNMEASURED','batch':{'resin_SKU':None,'lot':None,'machine':None,'layer_mm':None,'orientation':None,'wash':None,'cure':None,'temperature_C':None,'date':None,'measuring_instrument':None,'purchased_fastener_batch':None},'observation_schema':{'replica':None,'days_after_cure':None,'before_after_paint':None,'dimension':None,'units':None,'value':None,'metal_mate_value':None,'assembly_force_N':None,'free_rotation_deg':None,'damage':None,'photo':None},'measurement_days':[1,3,7],'features':MEAS})
print('DONE',len(PARTS),'single-body coupons',sum(len(p['features']) for p in PARTS),'feature groups')
