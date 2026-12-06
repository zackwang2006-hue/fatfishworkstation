from geometry_core import *
from triangle_prism_trial import tr
B=R.parent;src=O/'H6_curved_cover_waist_seam_candidate.stl';q=mm(trimesh.load_mesh(src));rows=[]
rep=B/'cover-hardware-report.json'
for row in json.loads(rep.read_text())['parts']:
 if 'screw'not in row['name'].lower()and'M2x'not in row['name']:continue
 p=B/'cover-hardware'/(row['name']+'.stl');m=trimesh.load_mesh(p);bb=m.bounds;x,z=(bb[0]+bb[1])[[0,2]]/2;under=float(bb[1,1]-2.0);c=mf.Manifold.cylinder(105-under,2.2,2.2,64).rotate([-90,0,0]).translate([x,under,z]);shaft=mf.Manifold.cylinder(115,1.2,1.2,64).rotate([-90,0,0]).translate([x,-10,z]);v=q.volume();q=q-c-shaft;rows.append({'actual_screw':str(p),'sha256':sha(p),'center_xz_mm':[x,z],'actual_head_under_Y_mm':under,'head_top_Y_mm':float(bb[1,1]),'tool_radius_mm':2.2,'continuous_shaft_radius_mm':1.2,'removed_mm3':float(v-q.volume()),'actual_screw_overlap_after_mm3':float((q^mm(m)).volume())})
parts=sorted(q.decompose(),key=lambda a:a.volume(),reverse=True);F=R/'construction/actual-cover-screw-clearance';F.mkdir(parents=True,exist_ok=True);res=[]
for i,a in enumerate(parts[1:],1):
 p=F/f'residual{i:03d}.stl';tr(a).export(p);res.append({'path':str(p.relative_to(R)),'volume_mm3':a.volume()});assert abs(a.volume())<.01,(i,a.volume())
q=parts[0];p=O/'H6_curved_cover_actual_fastener_clearance.stl';p.write_text(trimesh.exchange.stl.export_stl_ascii(tr(q)));m=trimesh.load_mesh(p);assert m.is_volume
report={'status':'ACTUAL_HEAD_AND_CONTINUOUS_SHANK_CLEARANCE','source':str(src.relative_to(R)),'source_sha256':sha(src),'hardware_report':str(rep),'hardware_report_sha256':sha(rep),'part':{'path':str(p.relative_to(R)),'sha256':sha(p),'closed':True,'volume_mm3':float(m.volume),'center_mass_mm':m.center_mass.tolist()},'screw_channels':rows,'numeric_residuals':res,'failure_retained':'First head-only cut did not clear the newly filled shaft channel beneath the underhead plane. Its inference that the old seat datum was stale was incorrect and is withdrawn; exact actual heads match the datum. This revision cuts the continuous2.4mm shaft hole as well as4.4mm head/tool opening.'};(E/'cover-actual-fastener-clearance.json').write_text(json.dumps(report,indent=2));print(json.dumps(report['part']),flush=True)
