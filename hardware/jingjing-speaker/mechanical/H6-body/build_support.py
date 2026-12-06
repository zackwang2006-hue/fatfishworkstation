"""S6 low ballast and three-point support; no UI, no mutation of frozen H5.

Units mm. Threads are nominal envelopes, not a screw-strength qualification.
"""
from pathlib import Path
import cadquery as cq
import json, math, hashlib, shutil, numpy as np

R=Path(__file__).resolve().parent; OLD=R.parent/'H5-body'; O=R/'support/output'
O.mkdir(parents=True,exist_ok=True); (R/'evidence').mkdir(exist_ok=True)
parts=[]; old=json.loads((OLD/'support/cad-report.json').read_text())
P={'revision':'S6-three-point-01','units':'mm','base':{'width':160,'depth':150,'center_y':10,'corner_radius':18,'top_z':0,'shell_bottom_z':-17,'cover_bottom_z':-19,'ground_z':-22},'ballast':{'width':146,'depth':136,'thickness':12,'bottom_z':-16,'center_y':10,'corner_radius':12},'feet_xy':[[-67,-30],[67,-30],[0,76]],'cover_fix_xy':[[-62,-53],[62,-53],[-62,73],[62,73]],'root_holes_xy':[[-5,36],[5,36],[-5,48],[5,48]],'minimum_tipping_threshold_N':1.5,'force_world_z_mm':300,'minimum_incline_deg':10,'density_interval_fraction':.20,'notes':['Three specified contact centres form the support polygon; do not promise stability after losing one of three feet.','Steel insert carries the three captive foot nuts directly; printed cover is not the ballast-to-foot load path.','Keep the complete character and upper fork at their frozen H5 world coordinates.','Only the base grows from130x120x16 to160x150x19mm; ground moves from-19 to-22.','Density, material and thread envelopes are design assumptions; purchase tolerances, torque, friction and testing pending.']}
P.update(revision='S6-three-fixed-point-03-OD8-bearing',feet_xy=[[-67,-30],[67,-30],[0,73.5]])
P['base']['ground_z']=-23
P['notes']=[n.replace('from-19 to-22','from-19 to-23') for n in P['notes']]
P['notes'].append('Three fixed-height feet, not adjustable studs. Each clamp uses3mm steel spacer and external-hex M3x12 bolt with supplier pre-applied locking patch; torque and tolerance still require validation.')
(R/'support/parameters.json').write_text(json.dumps(P,indent=2),encoding='utf8')
navy=(.018,.035,.085);metal=(.30,.34,.40)
def box(a,b,c,p):return cq.Workplane('XY').box(a,b,c).translate(p).val()
def zc(x,y,z0,z1,r):return cq.Workplane('XY',origin=(x,y,z0)).circle(r).extrude(z1-z0).val()
def hexz(x,y,z0,z1,af):return cq.Workplane('XY',origin=(x,y,z0)).polygon(6,af/math.cos(math.pi/6)).extrude(z1-z0).val()
def rr(w,d,h,z,cy,r):return cq.Workplane('XY').box(w,d,h).edges('|Z').fillet(r).translate((0,cy,z+h/2)).val()
def add(n,s,k,rho=1.15,col=navy,note='',source=None):
 s=s.clean();assert s.isValid() and len(s.Solids())==1,(n,len(s.Solids()))
 cq.exporters.export(s,str(O/(n+'.step')));cq.exporters.export(s,str(O/(n+'.stl')),tolerance=.025,angularTolerance=.08)
 v=s.Volume();q=cq.importers.importStep(str(O/(n+'.step'))).val();assert q.isValid() and len(q.Solids())==1 and abs(q.Volume()-v)<max(.01,v*1e-6)
 c=s.Center();b=s.BoundingBox();parts.append({'name':n,'shape':s,'kind':k,'role':'physical','density_g_cm3':rho,'volume_mm3':v,'mass_estimate_g':v*rho/1000,'com_mm':[c.x,c.y,c.z],'bounds_mm':[[b.xmin,b.ymin,b.zmin],[b.xmax,b.ymax,b.zmax]],'color':col,'note':note,'source':source});return s

feet=P['feet_xy'];fix=P['cover_fix_xy'];roots=P['root_holes_xy']
# Skin cavity has2mm top and5mm sidewalls; a generous corner round keeps the base visually low.
upper=rr(160,150,17,-17,10,18).cut(rr(150,140,15.1,-17.1,10,14))
for x,y in fix:
 upper=upper.fuse(zc(x,y,-17,-2,3.7)).cut(zc(x,y,-17.1,-1.5,1.4)).cut(hexz(x,y,-15.6,-13.3,5.2))
 # Captive nut is inserted from the cavity before the steel insert; outer wall stays intact.
 dx=-1 if x>0 else 1
 upper=upper.cut(box(7,6.2,2.3,(x+3*dx,y,-14.45)))
upper=upper.cut(box(22,24,20,(0,41.8,-7)))
upper=upper.fuse(box(14,5,5,(23,52,2.5)).cut(box(8,7,2.4,(23,52,2.4))))
add('S6_01_upper_case',upper,'polymer',note='Flat top z0 unchanged; cavity-side captive nuts loaded before steel.2mm roof,5mm sidewalls; rounded18mm corners.')

cover=rr(160,150,2,-19,10,18)
for x,y in feet:cover=cover.cut(zc(x,y,-19.1,-16,4.35))
for x,y in fix:
 cover=cover.cut(zc(x,y,-19.1,-16,1.4)).cut(zc(x,y,-19.1,-18.75,2.6)).cut(cq.Solid.makeCone(2.6,1.4,1.2,cq.Vector(x,y,-18.75),cq.Vector(0,0,1)))
for x in [-48,48]:
 for y in [-25,45]:cover=cover.fuse(box(8,8,1,(x,y,-16.5)))
for x,y in roots:cover=cover.cut(zc(x,y,-19.1,-15.9,3.3))
add('S6_02_bottom_cover',cover,'polymer',note='Cover has three8.7mm stud-access openings, root-bolt access, and four captive-nut fixings. Nominal 0.35mm radial clearance to8mm foot stud heads.')

plate=rr(146,136,12,-16,10,12)
for x,y in roots:plate=plate.cut(zc(x,y,-16.1,-3.9,1.7))
for x,y in fix:plate=plate.cut(zc(x,y,-16.1,-3.9,4.2))
for x,y in feet:
 plate=plate.cut(zc(x,y,-16.1,-3.9,1.7)).cut(hexz(x,y,-16.1,-12.6,5.8))
add('S6_03_steel_ballast_12mm',plate,'steel',7.9,metal,'CNC/waterjet outline plus underside milled hex pockets. Nut top bears directly against steel roof atz-12.6; nominal radial nut clearance0.15mm. Flatness and pocket tolerances must be supplied to machinist.')

# Only these upper hardware parts are carried over: immutable geometry and world pose.
keep=['S4_04_','S4_05_','S4_12_','S4_20_','S4_21_','S4_22_']
for row in old['parts']:
 if not any(row['name'].startswith(a) for a in keep):continue
 p=OLD/'support/output'/(row['name']+'.step')
 add(row['name'],cq.importers.importStep(str(p)).val(),row['kind'],row['density_g_cm3'],tuple(row['color']),row['note'],{'path':str(p.relative_to(R.parents[1])).replace('\\','/'),'sha256':hashlib.sha256(p.read_bytes()).hexdigest()})
for i,(x,y) in enumerate(roots,1):
 add(f'S6_10_root_washer_{i}',zc(x,y,-16.5,-16,3).cut(zc(x,y,-17,-15.5,1.6)),'steel',7.9,metal)
 screw=zc(x,y,-16.5,1.5,1.5).fuse(zc(x,y,-19.5,-16.5,2.75)).cut(hexz(x,y,-19.6,-18,2.5))
 add(f'S6_11_M3x18_root_screw_{i}',screw,'steel',7.9,metal,'18mm under-head length:0.5 washer+12 steel+5.5 aluminium engagement; tip ends0.5mm below top of6mm angle foot. Nominal lowest headz-19.5 leaves2.5mm ground clearance. M3x18 DIN912 catalog candidate Accu SSC-M3-18-A2, https://www.accu.co.uk/metric-cap-head-screws/2801-SSC-M3-18-A2 ; actual thread/preload/tolerance pending.')
for i,(x,y) in enumerate(fix,1):
 add(f'S6_13_cover_nut_{i}',hexz(x,y,-15.5,-13.5,5).cut(zc(x,y,-16,-13,1.25)),'steel',7.9,metal)
 screw=zc(x,y,-17.5,-13,1.25).fuse(cq.Solid.makeCone(2.5,1.25,1.25,cq.Vector(x,y,-18.75),cq.Vector(0,0,1))).fuse(zc(x,y,-19,-18.75,2.5)).cut(hexz(x,y,-19.1,-18.2,1.5))
 add(f'S6_14_M2p5x6_cover_screw_{i}',screw,'steel',7.9,metal,'Original nominal BN20-style head envelope translated3mm down; flush with bottom cover,3mm above floor.')
for i,(x,y) in enumerate(feet,1):
 add(f'S6_06_foot_pad_{i}',zc(x,y,-23,-21,3),'rubber',1.15,(.10,.11,.13),'Bonded6mm contact pad; three centres define conservative polygon. Material friction, adhesive and compression are untested.')
 add(f'S6_07_M3x12_hex_foot_bolt_{i}',hexz(x,y,-21,-19,5.5).fuse(zc(x,y,-19,-7,1.5)),'steel',7.9,metal,'M3x12 DIN933 AF5.5 nominal2mm-high external hex. Candidate Accu SEBF-M3-12-A2-P80, https://www.accu.co.uk/full-thread-hexagon-bolts/801155-SEBF-M3-12-A2-P80 ; pre-applied threadlocking patch, tightening torque/reuse/purchase tolerance pending. Fixed shoulder height, not a loose adjustable stud.')
 add(f'S6_09_foot_spacer_{i}',zc(x,y,-19,-16,4).cut(zc(x,y,-19.1,-15.9,1.7)),'steel',7.9,metal,'OD8 ID3.4 length3 fixed spacer. Top face spans beyond5.8AF nut pocket for broad steel contact. Clamp path head to spacer to steel plate is independent of printed bottom cover. Rear foot has0.5mm nominal edge land.')
 add(f'S6_08_level_nut_{i}',hexz(x,y,-15,-12.6,5.5).cut(zc(x,y,-15.1,-12.5,1.5)),'steel',7.9,metal,'M3 nominal thread envelope; nut inserted from below before stud. Top face contacts steel pocket roof and transfers vertical load directly into ballast.')

assy=cq.Assembly(name='S6_three_point_low_ballast_support')
for p in parts:assy.add(p['shape'],name=p['name'],color=cq.Color(*p['color']))
assy.save(str(O/'S6_support_assembly.step'));reread=cq.importers.importStep(str(O/'S6_support_assembly.step')).val();assert len(reread.Solids())==len(parts)
intersections=[]
for i,a in enumerate(parts):
 for b in parts[i+1:]:
  ba=np.array(a['bounds_mm']);bb=np.array(b['bounds_mm'])
  if np.any(np.minimum(ba[1],bb[1])-np.maximum(ba[0],bb[0])<1e-5):continue
  v=a['shape'].intersect(b['shape']).Volume()
  if v>.01:intersections.append({'a':a['name'],'b':b['name'],'volume_mm3':v})
mass=sum(p['mass_estimate_g'] for p in parts);com=sum(p['mass_estimate_g']*np.array(p['com_mm']) for p in parts)/mass
report={'revision':P['revision'],'source_parameters_sha256':hashlib.sha256((R/'support/parameters.json').read_bytes()).hexdigest(),'source_H5_report_sha256':hashlib.sha256((OLD/'support/cad-report.json').read_bytes()).hexdigest(),'parts':[{k:v for k,v in p.items() if k!='shape'} for p in parts],'all_single_solids_valid_STEP_reread':True,'assembly_reread_solids':len(reread.Solids()),'nominal_physical_overlap_pairs':intersections,'mass_g':mass,'com_mm':com.tolist(),'ground_z':-22,'foot_centres_xy':feet,'stability_target':{'force_world_z':300,'minimum_calculated_tipping_threshold_N':1.5,'independent_incline_target_deg':10,'loaded_foot_model':'three specified contact centres; losing any one foot is a failure mode'},'limits':P['notes'],'assembly_order':['Fit the four captive cover nuts from the inner cavity.','Insert three M3 foot nuts into underside steel hex pockets; install studs/pads.','Place steel insert into case; fasten rear angle through12mm plate with fourM3x18 and0.5mm washers.','Install unchanged upper fork/carrier and electrical assembly.','Attach bottom cover using four M2.5x6 screws; verify all three pads contact, stud setting and tip/ground clearance.']}
report['ground_z']=-23
report['assembly_order'][1]='Insert three M3 foot nuts into underside steel hex pockets; temporarily retain during assembly.'
report['assembly_order'][-1]='Attach bottom cover using four M2.5x6 screws BEFORE final feet. Then install three3mm spacers and pre-coated M3x12 external-hex foot bolts; bond pads to bolt bottoms. Verify all three pads contact and foot tightening. Remove three feet before future cover removal.'
report['foot_clamp']={'spacer_mm':{'OD':8,'ID':3.4,'length':3},'hex_AF_mm':5.5,'head_nominal_height_mm':2,'nut_thread_nominal_engagement_mm':2.4,'locking':'Supplier pre-applied locking patch; exact purchased SKU, clamp torque, coating coverage at nut and reuse require verification.','tool_allocation':'5.5mm open-ended wrench, outer head allocation14mm diameter and1.5mm thickness. Independent swept approach required.','ground_clearance_root_screw_head_mm':3.5,'contact_pad_mm':{'diameter':6,'thickness':2},'references':['https://www.accu.co.uk/full-thread-hexagon-bolts/801155-SEBF-M3-12-A2-P80','https://www.accu.co.uk/metric-cap-head-screws/2801-SSC-M3-18-A2']}
for row in report['parts']:
 row['note']=row['note'].replace('2.5mm ground clearance','3.5mm ground clearance').replace('3mm above floor','4mm above floor').replace('Nominal 0.35mm radial clearance to8mm foot stud heads','Nominal1.17mm radial clearance toAF5.5 hex-head circumcircle')
(R/'support/cad-report.json').write_text(json.dumps(report,indent=2),encoding='utf8')
print(json.dumps({'parts':len(parts),'mass_g':mass,'com_mm':com.tolist(),'overlaps':intersections}),flush=True)
