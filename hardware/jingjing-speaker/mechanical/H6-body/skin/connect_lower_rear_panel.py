from geometry_core import *
from triangle_prism_trial import tr
from scipy.spatial import cKDTree
from separate_stl_contact_fans import fix_contact_fans
B=R.parent;F=R/'construction/lower-rear-service-panel'
def load(p):
 m=trimesh.load_mesh(p);return mf.Manifold(mf.Mesh64(np.asarray(m.vertices,np.float64),np.asarray(m.faces,np.uint64)))
def mesh(q):
 a=q.to_mesh64();return trimesh.Trimesh(a.vert_properties[:,:3],a.tri_verts,process=False)
def save(q,p):p.write_text(trimesh.exchange.stl.export_stl_ascii(mesh(q)));return trimesh.load_mesh(p)
panelp=F/'panel_component_000.stl';coverp=B/'joints/output/H6_curved_cover_thermal_side_relief.stl';panel=load(panelp);cover=load(coverp)
panel_before=panel
# Separate collapsed coincident art contacts by a tiny explicit seam internally;
# the finite two ribs below, not those tangencies, carry the lower extension.
clip=cover^mf.Manifold.cube([68,60,5]).translate([-34,20,85.5])
separation=clip.minkowski_sum(mf.Manifold.cube([.06,.06,.06]).translate([-.03,-.03,-.03]))
panel=panel-separation
negative=load(F/'cover_panel_relative_fixed_50mm_negative.stl')
bridges=[]
for lo,hi in [([-21.5,38.5,86.3],[-18.5,39.35,88.3]),([18.5,39.1,86.3],[21.5,39.9,88.3])]:bridges.append(mf.Manifold.cube(np.array(hi)-lo).translate(lo))
bridge=mf.Manifold.batch_boolean(bridges,mf.OpType.Add)-negative
combined=panel+cover+bridge
saved=save(combined,F/'cover_with_panel_raw_union.stl');groups=trimesh.graph.connected_components(saved.face_adjacency,nodes=np.arange(len(saved.faces)),engine='scipy')
parts=[]
for i,ids in enumerate(groups):
 m=saved.submesh([ids],append=True,repair=False);p=F/f'cover_union_component_{i:03d}.stl';p.write_text(trimesh.exchange.stl.export_stl_ascii(m));parts.append({'id':i,'faces':len(m.faces),'closed':bool(m.is_volume),'volume_mm3':float(m.volume),'bounds_mm':m.bounds.tolist()})
out={'status':'REAL_PANEL_TO_COVER_UNION_INTERMEDIATE','contact_overlap_mm3':float((panel^cover).volume()),'panel_contact_relief_mm':.03,'panel_contact_relief_volume_mm3':float(panel_before.volume()-panel.volume()),'bridge_union_volume_mm3':float(bridge.volume()),'bridge_overlap_panel_mm3':float((bridge^panel).volume()),'bridge_overlap_cover_mm3':float((bridge^cover).volume()),'bridge_original_interface_negative_overlap':float((bridge^negative).volume()),'parts':parts};(E/'lower-panel-cover-union.json').write_text(json.dumps(out,indent=2));print(json.dumps(out,indent=2),flush=True)
if all(abs(a['volume_mm3'])<.01 and max(np.array(a['bounds_mm'])[1]-np.array(a['bounds_mm'])[0])<.8 for a in parts[1:]):
 if len(groups)>1:saved=saved.submesh([groups[0]],append=True,repair=False)
 if not saved.is_volume:
  saved,repair=fix_contact_fans(saved);(F/'joined_cover_fan_repair.json').write_text(json.dumps(repair,indent=2))
 dest=O/'H6_curved_cover_lower_panel_service.stl'
 if dest.exists():(F/('prior_joined_'+sha(dest)+'.stl')).write_bytes(dest.read_bytes())
 dest.write_text(trimesh.exchange.stl.export_stl_ascii(saved));r=trimesh.load_mesh(dest);print('COVER_JOINED',r.is_volume,len(r.faces),r.volume,sha(dest),flush=True)
