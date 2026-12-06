"""Four matched cover screws/nuts from actual finished curved bearing seats."""
from pathlib import Path
import cadquery as cq,json,math
R=Path(__file__).resolve().parent;O=R/'cover-hardware';O.mkdir(exist_ok=True)
d=json.loads((R/'skin/evidence/finished-cover-parts-report.json').read_text());parts=[]
def yc(x,z,a,b,r):return cq.Workplane(cq.Plane(origin=(x,a,z),xDir=(1,0,0),normal=(0,1,0))).circle(r).extrude(b-a).val()
def hexy(x,z,a,b,af):return cq.Workplane(cq.Plane(origin=(x,a,z),xDir=(1,0,0),normal=(0,1,0))).polygon(6,af/math.cos(math.pi/6)).extrude(b-a).val()
for i,m in enumerate(d['mounts'],1):
 x,z=m['x'],m['z'];seat=m['outer_screw_flat_seat_Y'];lower=z<120;L=8 if lower else 10;ny=23.8 if lower else 2.3
 screw=yc(x,z,seat-L,seat,1).fuse(yc(x,z,seat,seat+2,1.9)).cut(hexy(x,z,seat+.8,seat+2.1,1.5))
 nut=hexy(x,z,ny,ny+1.6,4).cut(yc(x,z,ny-.1,ny+1.7,1))
 for n,s in [(f'H4_cover_M2x{L}_{i}',screw),(f'H4_cover_M2nut_{i}',nut)]:
  assert s.isValid() and len(s.Solids())==1
  cq.exporters.export(s,str(O/(n+'.step')));cq.exporters.export(s,str(O/(n+'.stl')),tolerance=.03)
  b=s.BoundingBox();c=s.Center();parts.append(dict(name=n,kind='steel',role='physical',density=7.9,color=[.22,.24,.27],volume_mm3=s.Volume(),mass_g=s.Volume()*7.9/1000,com_mm=[c.x,c.y,c.z],bounds_mm=[[b.xmin,b.ymin,b.zmin],[b.xmax,b.ymax,b.zmax]],note='AllocatedM2cap3.8x2/socket1.5 and nutAF4x1.6; actual SKU/grade/thread tolerance pending.'))
(R/'cover-hardware-report.json').write_text(json.dumps(dict(parts=parts,mounts=d['mounts'],status='MATCHED_NOMINAL_AXES_AND_LENGTHS_NOT_FACTORY_RELEASE',limits=['Screw/washer seating on real curved cover needs independent intersection check.','Lip-to-body permanent attachment and actual fastener thread/torque remain pending.']),indent=2),encoding='utf-8')
print(json.dumps({'parts':len(parts),'nut_engagement_min_mm':1.6,'cover_screw_lengths_mm':[8,8,10,10]}))
