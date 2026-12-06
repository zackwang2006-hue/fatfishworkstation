"""MatchedM2x8/M2x20 rear torso closure screws and captive nuts from actual shell seats."""
from pathlib import Path
import cadquery as cq,json,math,hashlib
R=Path(__file__).resolve().parent;O=R/'torso-hardware';O.mkdir(exist_ok=True)
P=R/'skin/evidence/torso-rear-fastener-coordinates.json';d=json.loads(P.read_text());parts=[]
def yc(x,z,a,b,r):return cq.Workplane(cq.Plane(origin=(x,a,z),xDir=(1,0,0),normal=(0,1,0))).circle(r).extrude(b-a).val()
def hx(x,z,a,b,af):return cq.Workplane(cq.Plane(origin=(x,a,z),xDir=(1,0,0),normal=(0,1,0))).polygon(6,af/math.cos(math.pi/6)).extrude(b-a).val()
for i,m in enumerate(d['mounts'],1):
 x,z=m['x'],m['z'];seat=m['head_contact_Y'];tip=m['shaft_tip_Y'];L=m['shaft_nominal_M2_length'];ny=m['nut_center_Y'];t=m['nut_thickness']
 assert abs((seat-tip)-L)<1e-7 and tip<=ny-t/2 and seat>ny+t/2
 screw=yc(x,z,tip,seat,1).fuse(yc(x,z,seat,seat+m['head_height'],m['head_diameter']/2)).cut(hx(x,z,seat+.8,seat+2.1,1.5))
 nut=hx(x,z,ny-t/2,ny+t/2,m['nut_AF']).cut(yc(x,z,ny-t/2-.1,ny+t/2+.1,1))
 for n,s in [(f'H5_torso_rear_M2x{L}_{i}',screw),(f'H5_torso_rear_M2nut_{i}',nut)]:
  s=s.clean();assert s.isValid() and len(s.Solids())==1
  cq.exporters.export(s,str(O/(n+'.step')));cq.exporters.export(s,str(O/(n+'.stl')),tolerance=.025,angularTolerance=.08)
  b=s.BoundingBox();c=s.Center();parts.append(dict(name=n,kind='steel',role='physical',density=7.9,color=[.22,.24,.27],volume_mm3=s.Volume(),mass_g=s.Volume()*7.9/1000,com_mm=[c.x,c.y,c.z],bounds_mm=[[b.xmin,b.ymin,b.zmin],[b.xmax,b.ymax,b.zmax]],note='NominalM2 threaded cylinder,AF4x1.6nut and3.8x2 sockethead;exact purchasedSKU,preload,thread/tolerance and printedboss strength unqualified. Separate rear cosmetic overlay/tool access must follow actual shell service sequence.'))
out=dict(status='MATCHED_REAR_TORSO_FASTENERS_NOMINAL_NOT_STRENGTH_RELEASE',parts=parts,mounts=d['mounts'],source_sha256=hashlib.sha256(P.read_bytes()).hexdigest(),minimum_nominal_nut_engagement_mm=1.6,limits=['Rearcover fasteners close thepanel;Main load path is fronttorso→verticalcarrierposts→stand.','1.5mm hexdrive access/head retrieval through rear overlay and surrounding hair remains assembly-dependent.'])
(R/'torso-hardware-report.json').write_text(json.dumps(out,indent=2),encoding='utf8');print(json.dumps({'parts':len(parts),'engagement_mm':1.6}))

