"""Restore actual inherited airways after decorative fusion, without drilling remote tails."""
from geometry_core import *
from triangle_prism_trial import tr
F=R/'construction/cover-airway-restoration';F.mkdir(parents=True,exist_ok=True)
p=O/'H6_curved_cover_actual_fastener_clearance.stl';m=trimesh.load_mesh(p);assert m.is_volume
q=mf.Manifold(mf.Mesh64(np.asarray(m.vertices,dtype=np.float64),np.asarray(m.faces,dtype=np.uint64)))
defs=json.loads((H/'evidence/finished-cover-parts-report.json').read_text())
d=np.load(R.parents[1]/'H4-slim/skin/evidence/curved-cover-closed-blank.npz');v=d['outer_vertices'];f=d['outer_faces'];n=len(v);back=v.copy();back[:,1]=-40;counts={};direct={}
for tri in f:
 for a,b in zip(tri,np.roll(tri,-1)):
  key=tuple(sorted((int(a),int(b))));counts[key]=counts.get(key,0)+1;direct[key]=(int(a),int(b))
side=[]
for key,c in counts.items():
 if c==1:
  a,b=direct[key];side.extend([[a,b+n,b],[a,a+n,b+n]])
outer=trimesh.Trimesh(np.vstack([v,back]),np.vstack([f,f[:,::-1]+n,side]),process=True)
if outer.volume<0:outer.invert()
assert outer.is_volume
outerq=mf.Manifold(mf.Mesh64(np.asarray(outer.vertices,dtype=np.float64),np.asarray(outer.faces,dtype=np.uint64))).translate([0,.10,0])
speaker_cuts=[];vent_cuts=[]
for x,z in defs['grille_hole_centers_XZ']:speaker_cuts.append(mf.Manifold.cylinder(49.2,1.2,1.2,48).rotate([-90,0,0]).translate([x,10.8,z]))
for a in defs['vents']:
 lo=np.array([a['x']-a['width']/2,-20,a['z']-a['height']/2]);hi=np.array([a['x']+a['width']/2,60,a['z']+a['height']/2]);vent_cuts.append(mf.Manifold.cube(hi-lo).translate(lo))
cutter=(mf.Manifold.batch_boolean(speaker_cuts,mf.OpType.Add)^outerq.translate([0,5.,0]))+(mf.Manifold.batch_boolean(vent_cuts,mf.OpType.Add)^outerq)
tr(cutter).export(F/'actual_airway_negative.stl')
out=q-cutter
raw=out.to_mesh64();mesh=trimesh.Trimesh(raw.vert_properties[:,:3],raw.tri_verts,process=False)
dest=O/'H6_curved_cover_restored_airways.stl'
if dest.exists():(F/('previous_'+sha(dest)+'.stl')).write_bytes(dest.read_bytes())
if(E/'cover-airway-restoration.json').exists():(F/('previous_report_'+sha(E/'cover-airway-restoration.json')+'.json')).write_bytes((E/'cover-airway-restoration.json').read_bytes())
dest.write_text(trimesh.exchange.stl.export_stl_ascii(mesh));saved=trimesh.load_mesh(dest)
groups=trimesh.graph.connected_components(saved.face_adjacency,nodes=np.arange(len(saved.faces)),engine='scipy')
raw_path=F/'airway_difference_raw_before_STL_residual_cleanup.stl';raw_path.write_bytes(dest.read_bytes());raw_sha=sha(raw_path);residuals=[];physical=[]
for i,ids in enumerate(groups):
 a=saved.submesh([ids],append=True,repair=False)
 if a.is_volume and a.volume>1:physical.append(a)
 else:
  assert abs(a.volume)<1e-8 and len(a.faces)<=2,(i,a.volume,len(a.faces))
  rp=F/f'zero_volume_export_facet_{i:03d}.stl';rp.write_text(trimesh.exchange.stl.export_stl_ascii(a));residuals.append({'path':str(rp.relative_to(R)),'sha256':sha(rp),'signed_volume_mm3':float(a.volume),'faces':len(a.faces),'bounds_mm':a.bounds.tolist()})
assert len(physical)==1
dest.write_text(trimesh.exchange.stl.export_stl_ascii(physical[0]));saved=trimesh.load_mesh(dest);groups=trimesh.graph.connected_components(saved.face_adjacency,nodes=np.arange(len(saved.faces)),engine='scipy')
rec={'status':'AUTHOR_AIRWAY_RESTORATION_REQUIRES_INDEPENDENT_COMPLETE_AIR_REVIEW','source_path':str(p.relative_to(R)),'source_sha256':sha(p),'output_path':str(dest.relative_to(R)),'sha256':sha(dest),'closed':bool(saved.is_volume),'components':len(groups),'volume_mm3':float(saved.volume),'removed_volume_mm3':float(q.volume()-out.volume()),'negative_path':str((F/'actual_airway_negative.stl').relative_to(R)),'negative_sha256':sha(F/'actual_airway_negative.stl'),'speaker_holes':81,'speaker_diameter_mm':2.4,'vents':defs['vents'],'method':'Subtract original exact hole axes and thermal rectangles through their entire inside passage, clipped at the original curved outer surface translated rearward0.10mm. This clears internal infill without drilling distant original ribbons/tails.','limits':['Near-field material beyond the clipped exterior remains subject to independent area-ray review.','No acoustic SPL/response or convective heat performance is inferred.','Old e645 input and all blockage evidence remain unchanged.']}
rec['method']='Subtract original exact speaker axes to original curved outer surface+5.10mm (the original artwork5mm near-field-clear region), restoring the thickened decoration underside while retaining more remote tail surfaces. Thermal rectangles restore the complete internal passage only to original outer surface+0.10mm; external near-decoration obstruction is separately quantified, not claimed clear.'
rec['raw_before_export_residual_cleanup']={'path':str(raw_path.relative_to(R)),'sha256':raw_sha};rec['zero_volume_STL_residuals_retained']=residuals;rec['cleanup']='Keep the already-closed full-volume surface; archive only1/2-face exact-zero-volume export residuals. No smoothing, remesh or positive-volume fragment deletion.'
(E/'cover-airway-restoration.json').write_text(json.dumps(rec,indent=2));print(json.dumps(rec,indent=2),flush=True)
assert saved.is_volume and len(groups)==1,'Restored cover must re-open as a single closed solid'
