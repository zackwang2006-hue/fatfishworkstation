"""H5-only shallow underside relief for raisedMain nylon heads; immutableS4 input."""
from pathlib import Path
import cadquery as cq,json,numpy as np,hashlib,sys
R=Path(__file__).resolve().parent;S=R.parent/'H4-slim/support';O=R/'support/output';O.mkdir(exist_ok=True,parents=True)
dz=float(sys.argv[1]) if len(sys.argv)>1 else 2.;assert 0<=dz<=2
d=json.loads((S/'cad-report.json').read_text());name='S4_05_hidden_upper_fork';p=next(p for p in d['parts'] if p['name']==name)
src=S/'output'/(name+'.step');old=cq.importers.importStep(str(src)).val();new=old
cut_top=86.6+dz+.5
for x in [-21,21]:new=new.cut(cq.Workplane('XY',origin=(x,21,85)).circle(2.65).extrude(cut_top-85).val())
new=new.clean();assert new.isValid() and len(new.Solids())==1
cq.exporters.export(new,str(O/(name+'.step')));cq.exporters.export(new,str(O/(name+'.stl')),tolerance=.025,angularTolerance=.08)
reread=cq.importers.importStep(str(O/(name+'.step'))).val();assert reread.isValid() and len(reread.Solids())==1
c=new.Center();b=new.BoundingBox();p.update(volume_mm3=new.Volume(),mass_estimate_g=new.Volume()*p['density_g_cm3']/1000,com_mm=[c.x,c.y,c.z],bounds_mm=[[b.xmin,b.ymin,b.zmin],[b.xmax,b.ymax,b.zmax]],note='H5derivative ofS4 fork:two2.65R underside shallow pockets for raisedMainM2.5 heads;originalS4axes/material/upperM3 holes unchanged. Machine fromunderside beforeassembly;strength/torque untested.')
mass=sum(x['mass_estimate_g'] for x in d['parts']);com=sum(x['mass_estimate_g']*np.array(x['com_mm']) for x in d['parts'])/mass
d.update(revision='S5-P0-derived-from-frozenS4',mass_g=mass,com_mm=com.tolist(),derivation=dict(source_path=str(src.relative_to(R.parents[1])),source_sha256=hashlib.sha256(src.read_bytes()).hexdigest(),removed_mm3=old.Volume()-new.Volume(),main_lift_mm=dz,pocket_radius_mm=2.65,pocket_top_world_z=cut_top,minimum_remaining_original4mm_bridge_thickness_mm=92-cut_top,clearance_to_lowest_M3_hole_mm=(94-1.7)-cut_top),nominal_physical_overlap_pairs=[])
d['limits'].append('H5only subtracts material fromone previouslyvalid part;no newinterpart overlaps possible under unchangedposes. Minimum2.9mm lowerbridge section isgeometry,not a strengthqualification.')
(R/'support/cad-report.json').write_text(json.dumps(d,indent=2),encoding='utf8')
assy=cq.Assembly(name='S5_support_with_Main_head_relief')
for part in d['parts']:assy.add(cq.importers.importStep(str(O/(part['name']+'.step'))).val(),name=part['name'],color=cq.Color(*part['color']))
assy.save(str(O/'S5_support_assembly.step'))
print(json.dumps({'mass_g':mass,'removed_mm3':old.Volume()-new.Volume(),'bridge_remaining_mm':92-cut_top,'valid':new.isValid()}))
