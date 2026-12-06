"""Three bounded additions. Does not regenerate or alter C01-C12."""
from pathlib import Path
import json,hashlib,datetime
import cadquery as cq
import trimesh
ROOT=Path(__file__).resolve().parent; OUT=ROOT/'output'; PARTS=[]; TESTS=[]
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def box(x,y,z,a,b,c):return cq.Workplane('XY').box(a,b,c,centered=False).translate((x,y,z)).val()
def cyl(x,y,z,r,h):return cq.Solid.makeCylinder(r,h,cq.Vector(x,y,z),cq.Vector(0,0,1))
def base(a,b,c):
 s=box(0,0,0,a,b,c);cut=cq.Workplane('XY').polyline([(0,0),(2,0),(0,2)]).close().extrude(c+2).translate((0,0,-1)).val();return s.cut(cut)
def label(s,n,z):
 seg={1:'bc',3:'abcdg',4:'bcfg',5:'acdfg'}
 for num,x in [(1,3),(n%10,9)]:
  r={'a':(x,8,4,1),'b':(x+3,5.5,1,2.5),'c':(x+3,3,1,2.5),'d':(x,2,4,1),'e':(x,3,1,2.5),'f':(x,5.5,1,2.5),'g':(x,5,4,1)}
  for k in seg[num]:
   a,b,w,h=r[k];s=s.cut(box(a,b,z-.8,w,h,.9))
 return s
def emit(n,name,s,fs,note):
 s=s.clean();assert s.isValid() and len(s.Solids())==1
 a=OUT/f'C{n:02}_{name}.step';b=a.with_suffix('.stl')
 cq.exporters.export(s,str(a));cq.exporters.export(s,str(b),tolerance=.01,angularTolerance=.1)
 r=cq.importers.importStep(str(a)).val();m=trimesh.load_mesh(b,process=True)
 assert r.isValid() and len(r.Solids())==1 and m.is_watertight and len(m.split(only_watertight=False))==1
 PARTS.append({'id':f'C{n:02}','name':name,'step':{'path':str(a.relative_to(ROOT)).replace('\\','/'),'sha256':sha(a)},'stl':{'path':str(b.relative_to(ROOT)).replace('\\','/'),'sha256':sha(b)},'volume_cad_mm3':s.Volume(),'volume_stl_mm3':m.volume,'bounds_mm':m.bounds.tolist(),'STEP_valid':True,'STEP_solids':1,'STL_watertight':True,'STL_connected_components':1,'features':fs,'build_note':note})
 for f in fs:TESTS.append({'feature_id':f['id'],'coupon_id':f'C{n:02}','nominal':f,'actual_measurements':[],'fit_result':None,'damage':None,'notes':None})
 print(n,name,'PASS',flush=True)

s=label(base(90,30,10),13,10);fs=[]
for i,c in enumerate([.15,.20,.25,.30,.40]):
 x=16+16*i;y=19;d=3+2*c
 s=s.cut(cyl(x,y-2.5,6,d/2,4.2)).cut(cyl(x,y+2.5,2,d/2,8.2))
 fs.append({'id':f'C13-F{i+1:02}','kind':'actual_leg_dual_round_sockets','pair_centre_top_mm':[x,y,10],'axis_into_part':[0,0,-1],'pitch_Y_mm':5,'diameter_mm':d,'radial_clearance_mm':c,'short_hole_top_centre_mm':[x,y-2.5,10],'short_depth_mm':4,'long_hole_top_centre_mm':[x,y+2.5,10],'long_depth_mm':8,'web_between_holes_mm':5-d,'assembly_C14_rotation_matrix':[[-1,0,0],[0,1,0],[0,0,-1]],'assembly_C14_translation_mm':[x+16,y-16,13.2],'intended_endface_gap_mm':.2,'intended_tip_bottom_gap_mm':.2,'spacer':'Use separately measured 0.2 mm feeler/foil at shoulder; no fragile integral printed spacer.'})
emit(13,'dual_leg_hole_ladder',s,fs,'Actual five-millimetre pitch and front-short/rear-long depths from H6 leg interface. .40 radial leaves 1.2 mm web: challenge, not approved production geometry. Nominal tip gap assumes actual measured shoulder separation .2 mm.')
s=label(base(24,25,3),14,3).fuse(cyl(16,13.5,3,1.5,4)).fuse(cyl(16,18.5,3,1.5,8))
emit(14,'dual_leg_pin_key',s,[{'id':'C14-F01','kind':'actual_leg_dual_printed_pins','axis':[0,0,1],'diameter_mm':3,'pitch_Y_mm':5,'short_base_centre_mm':[16,13.5,3],'long_base_centre_mm':[16,18.5,3],'short_length_mm':4,'long_length_mm':8,'assembly_endface_gap_mm':.2,'source_note':'H6 pins actually span76.2..80.2 /72.2..80.2; paired leg top80 and holes76/72. This local rigid pair reproduces those relative depths.'}],'Two pins are fixed on one rigid body to expose real pitch/alignment binding; test each C13 pair separately. Measure axes/pitch, not only diameters.')
s=label(base(26,27,6),15,6).cut(cyl(18,19,-.1,1.1,6.2)).cut(cyl(18,19,4,2.15,2.2))
emit(15,'current_neck_M2_baseline',s,[{'id':'C15-F01','kind':'current_neck_screw_baseline','centre_top_mm':[18,19,6],'axis':[0,0,1],'through_diameter_mm':2.2,'head_counterbore_diameter_mm':4.3,'counterbore_depth_mm':2,'nominal_head_diameter_mm':3.8,'nominal_head_height_mm':2,'body_radial_clearance_mm':.1,'head_radial_clearance_mm':.25,'purpose':'Current throat/head diameter control, NOT a new enlarged choice. 2 mm local counterbore reproduces nominal metal head height; original neck front access length is curved and not reproduced.'}],'Current Ø2.2/Ø4.3 neck combination; deliberately tighter throat than C07. No printed thread. Real neck tool passage and bearing are still separate final-part checks.')
r={'revision':'H7-coupon-addendum-01','status':'CAD_AND_FILE_READBACK_PASS_NOT_PRINTED','created_utc':datetime.datetime.now(datetime.timezone.utc).isoformat(),'base_manifest_sha256':sha(ROOT/'coupon-manifest.json'),'generator_sha256':sha(__file__),'count':len(PARTS),'units':'mm','parts':PARTS,'limits':['Addendum does not change C01-C12.','Blind two-pin depths/pitch are actual interface analogues; endface gap requires separate measured shim.','No compensation applied to frozen character/engineering files.']}
(ROOT/'coupon-addendum-manifest.json').write_text(json.dumps(r,indent=2,ensure_ascii=False),encoding='utf-8')
(ROOT/'measurement-addendum-template.json').write_text(json.dumps({'status':'UNMEASURED','protocol_inherits':'measurement-template.json','features':TESTS},indent=2,ensure_ascii=False),encoding='utf-8')
