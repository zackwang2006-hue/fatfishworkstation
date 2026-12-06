"""S4 hidden fork, heavier low ballast, explicit bottom fasteners; headless mm CAD."""
from pathlib import Path
import cadquery as cq, json, math, hashlib, numpy as np
R=Path(__file__).resolve().parent;O=R/'output';O.mkdir(exist_ok=True)
P=json.loads((R/'parameters.json').read_text());parts=[]
def box(a,b,c,p):return cq.Workplane('XY').box(a,b,c).translate(p).val()
def zc(x,y,z0,z1,r):return cq.Workplane('XY',origin=(x,y,z0)).circle(r).extrude(z1-z0).val()
def yc(x,z,y0,y1,r):return cq.Workplane(cq.Plane(origin=(x,y0,z),xDir=(1,0,0),normal=(0,1,0))).circle(r).extrude(y1-y0).val()
def hexz(x,y,z0,z1,af):return cq.Workplane('XY',origin=(x,y,z0)).polygon(6,af/math.cos(math.pi/6)).extrude(z1-z0).val()
def hexy(x,z,y0,y1,af):return cq.Workplane(cq.Plane(origin=(x,y0,z),xDir=(1,0,0),normal=(0,1,0))).polygon(6,af/math.cos(math.pi/6)).extrude(y1-y0).val()
def rr(w,d,h,z,cy,r):return cq.Workplane('XY').box(w,d,h).edges('|Z').fillet(r).translate((0,cy,z+h/2)).val()
def cone_y(x,z,y0,r0,r1,h):return cq.Solid.makeCone(r0,r1,h,cq.Vector(x,y0,z),cq.Vector(0,1,0))
def add(n,s,k,rho=1.15,col=(.018,.035,.085),note=''):
 s=s.clean();assert s.isValid() and len(s.Solids())==1,(n,len(s.Solids()))
 cq.exporters.export(s,str(O/(n+'.step')));cq.exporters.export(s,str(O/(n+'.stl')),tolerance=.05,angularTolerance=.1)
 v=s.Volume();q=cq.importers.importStep(str(O/(n+'.step'))).val();assert q.isValid() and len(q.Solids())==1 and abs(q.Volume()-v)<max(.01,v*1e-6)
 c=s.Center();b=s.BoundingBox();parts.append({'name':n,'shape':s,'kind':k,'density_g_cm3':rho,'volume_mm3':v,'mass_estimate_g':v*rho/1000,'com_mm':[c.x,c.y,c.z],'bounds_mm':[[b.xmin,b.ymin,b.zmin],[b.xmax,b.ymax,b.zmax]],'color':col,'note':note});return s
navy=(.018,.035,.085);metal=(.30,.34,.40);b=P['base'];a=P['angle'];s=P['spine'];feet=P['feet_xy'];fix=P['cover_fix_xy']
upper=rr(b['width'],b['depth'],-b['shell_bottom_z'],b['shell_bottom_z'],b['center_y'],12).cut(rr(120,110,12,-14,10,8))
for x,y in feet:
 upper=upper.fuse(zc(x,y,-14,-2,4.5)).cut(hexz(x,y,-14.1,-10,5.8)).cut(zc(x,y,-14.2,-1.5,1.7))
for x,y in fix:
 upper=upper.fuse(zc(x,y,-14,-2,3.7)).cut(zc(x,y,-14.1,-1.5,1.4)).cut(hexz(x,y,-12.6,-10.3,5.2))
 # Nut enters horizontally from the inner cavity; leave the roof/outer wall intact.
 dx,dy=(-1 if x>0 else 1,0) if abs(x)>50 else (0,-1 if y>10 else 1)
 upper=upper.cut(box(7 if dx else 6.2,6.2 if dx else 7,2.3,(x+3*dx,y+3*dy,-11.45)))
upper=upper.cut(box(22,24,17,(0,41.8, -5.5)))
upper=upper.fuse(box(14,5,5,(23,52,2.5)).cut(box(8,7,2.4,(23,52,2.4))))
add('S4_01_upper_case',upper,'polymer')
cover=rr(130,120,2,-16,10,12)
for x,y in feet:cover=cover.cut(zc(x,y,-16.1,-13,1.8))
for x,y in fix:
 cover=cover.cut(zc(x,y,-16.1,-13,1.4)).cut(zc(x,y,-16.1,-15.75,2.6)).cut(cq.Solid.makeCone(2.6,1.4,1.2,cq.Vector(x,y,-15.75),cq.Vector(0,0,1)))
for x in [-48,48]:
 for y in [-25,45]:cover=cover.fuse(box(8,8,1,(x,y,-13.5)))
for x,y in a['root_holes_xy']:cover=cover.cut(zc(x,y,-16.1,-12.9,3.3))
add('S4_02_bottom_cover',cover,'polymer')
q=P['ballast'];plate=rr(q['width'],q['depth'],q['thickness'],q['bottom_z'],q['center_y'],4)
for x,y in a['root_holes_xy']:plate=plate.cut(zc(x,y,-14,-3,1.7))
add('S4_03_steel_ballast_9mm',plate,'steel',7.9,metal,'9mm nominal low ballast; material/waterjet or CNC fabrication unqualified.')
angle=box(20,22,6,(0,41.8,-1)).fuse(box(20,6,28,(0,33.8,10)))
for x,y in a['root_holes_xy']:angle=angle.cut(zc(x,y,-5,3,1.5))
for z in s['root_holes_z']:angle=angle.cut(yc(0,z,30,38,1.5))
add('S4_04_rear_angle',angle,'aluminium',2.7,metal,'M3 thread-major cylinders for reference; real threaded aluminium engagement must be machined and tested.')
# Single steel fork: all upper arms sit inside the skirt; central opening is reserved for FFC.
profile=[(-8,0),(8,0),(8,76),(24.5,88),(24.5,92),(17.5,92),(17.5,90),(0,81),(-17.5,90),(-17.5,92),(-24.5,92),(-24.5,88),(-8,76)]
pl=cq.Plane(origin=(0,27.8,0),xDir=(1,0,0),normal=(0,1,0))
fork=cq.Workplane(pl).polyline([(x,-z) for x,z in profile]).close().extrude(3).val()
# Local rear offset gives the provisional USB plug 1.4mm instead of0.2mm.
# Keep the root bolted interface and the concealed fork unchanged.
fork=fork.cut(box(70,20,81,(0,29.3,40.5)))
stem=cq.Workplane('XY').workplane(offset=0).center(0,29.3).rect(16,3)
stem=stem.workplane(offset=30).rect(16,3).workplane(offset=6).center(0,1.2).rect(16,3)
stem=stem.workplane(offset=40).rect(16,3).workplane(offset=5).center(0,-1.2).rect(29.75,3).loft(ruled=True).val()
fork=fork.fuse(stem)
for xx in [-21,21]:
 arm=cq.Workplane(cq.Plane(origin=(xx-3.5,0,0),xDir=(0,1,0),normal=(1,0,0))).polyline([(20,88),(23,88),(23,107),(21,110),(18,110),(20,107)]).close().extrude(7).val()
 fork=fork.fuse(box(7,10.8,4,(xx,25.4,90))).fuse(arm)
for x,z in s['upper_holes_xz']:
 fork=fork.cut(yc(x,z,19,24,1.7)).cut(cone_y(x,z,21.4,1.7,3.1,1.4)).cut(yc(x,z,22.8,23.1,3.1))
for z in s['root_holes_z']:
 fork=fork.cut(yc(0,z,27,32,1.7)).cut(yc(0,z,27.7,28.0,3.1)).cut(cone_y(0,z,28.0,3.1,1.7,1.4))
add('S4_05_hidden_upper_fork',fork,'steel',7.9,navy,'Rear face upper countersinks/ front face root countersinks for named6mm-head DIN7991 candidate; keep central FFC corridor free.')
# Actual represented lower clamping fasteners: washers, screws, bottom cover hardware.
for i,(x,y) in enumerate(a['root_holes_xy'],1):
 add(f'S4_10_root_washer_{i}',zc(x,y,-13.5,-13,3).cut(zc(x,y,-14,-12.5,1.6)),'steel',7.9,metal)
 screw=zc(x,y,-13.5,2.5,1.5).fuse(zc(x,y,-16.5,-13.5,2.75)).cut(hexz(x,y,-16.6,-15,2.5))
 add(f'S4_11_M3x16_root_screw_{i}',screw,'steel',7.9,metal,'16mm under-head length; washer0.5 + ballast9 + angle6; angle engagement6mm, tip protrusion0.5mm.')
for i,z in enumerate(s['root_holes_z'],1):
 screw=yc(0,z,29.5,37.8,1.5).fuse(cone_y(0,z,28,3,1.5,1.5)).fuse(yc(0,z,27.8,28,3)).cut(hexy(0,z,27.7,29,2))
 add(f'S4_12_M3x10_root_countersunk_{i}',screw,'steel',7.9,metal,'Length includes head; six mm angle engagement, one mm tip protrusion. Actual head per BN20, not genericISO.')
for i,(x,y) in enumerate(fix,1):
 add(f'S4_13_cover_nut_{i}',hexz(x,y,-12.5,-10.5,5).cut(zc(x,y,-13,-10,1.25)),'steel',7.9,metal)
 screw=zc(x,y,-14.5,-10,1.25).fuse(cq.Solid.makeCone(2.5,1.25,1.25,cq.Vector(x,y,-15.75),cq.Vector(0,0,1))).fuse(zc(x,y,-16,-15.75,2.5)).cut(hexz(x,y,-16.1,-15.2,1.5))
 add(f'S4_14_M2p5x6_cover_screw_{i}',screw,'steel',7.9,metal,'NamedBN20 d5/k1.5 flush countersunk cover screw:0.25rim+1.25cone. Head2.5mm aboveground atminimum foot setting; actual thread/preload untested.')
for i,(x,y) in enumerate(feet,1):
 add(f'S4_06_foot_pad_{i}',zc(x,y,-19,-17,5),'rubber',1.15,(.10,.11,.13))
 add(f'S4_07_level_stud_{i}',zc(x,y,-17,-16,4).fuse(zc(x,y,-16,-6,1.5)),'steel',7.9,metal,'M3 stud/lockable nut reference; nominal +/-0.5mm travel; exact commercial foot and contact not measured.')
 add(f'S4_08_level_nut_{i}',hexz(x,y,-12.5,-10.1,5.5).cut(zc(x,y,-12.6,-10,1.6)),'steel',7.9,metal)
# Upper four clamps provided separately for the future load-carrier interface.
for i,(x,z) in enumerate(s['upper_holes_xz'],1):
 add(f'S4_20_upper_spacer_{i}',yc(x,z,18,20,3).cut(yc(x,z,17,21,1.7)),'aluminium',2.7,metal,'OD6 ID3.4 length2; avoids the top forward relief.')
 add(f'S4_21_upper_M3_nut_{i}',hexy(x,z,12.3,14.7,5.5).cut(yc(x,z,12,15,1.5)),'steel',7.9,metal)
 screw=yc(x,z,11,21.3,1.5).fuse(cone_y(x,z,21.3,1.5,3,1.5)).fuse(yc(x,z,22.8,23,3)).cut(hexy(x,z,21.8,23.1,2))
 add(f'S4_22_M3x12_upper_screw_{i}',screw,'steel',7.9,metal,'Upper screw length includes6mm head;2.4mm nut engagement and1.3mm front protrusion; load carrier must provide side nut entry.')
assembly=cq.Assembly(name='S4_slim_body_support_candidate')
for p in parts:assembly.add(p['shape'],name=p['name'],color=cq.Color(*p['color']))
assembly.save(str(O/'S4_support_assembly.step'))
intersections=[]
for i,pa in enumerate(parts):
 for pb in parts[i+1:]:
  ba=np.array(pa['bounds_mm']);bb=np.array(pb['bounds_mm'])
  if np.any(np.minimum(ba[1],bb[1])-np.maximum(ba[0],bb[0])<1e-5):continue
  v=pa['shape'].intersect(pb['shape']).Volume()
  if v>.01:intersections.append({'a':pa['name'],'b':pb['name'],'volume_mm3':v})
mass=sum(p['mass_estimate_g'] for p in parts);com=sum(p['mass_estimate_g']*np.array(p['com_mm']) for p in parts)/mass
report={'revision':P['revision'],'source_parameters_sha256':hashlib.sha256((R/'parameters.json').read_bytes()).hexdigest(),'parts':[{k:v for k,v in p.items() if k!='shape'} for p in parts],'all_single_solids_valid_STEP_reread':True,'nominal_physical_overlap_pairs':intersections,'mass_g':mass,'com_mm':com.tolist(),'ground_z':b['ground_z'],'foot_centres_xy':feet,'stability_target':P['stability_target'],'limits':P['limits']}
(R/'cad-report.json').write_text(json.dumps(report,indent=2),encoding='utf-8')
print(json.dumps({'parts':len(parts),'mass_g':mass,'com':com.tolist(),'overlaps':intersections}),flush=True)
