"""Rebuild from a clean unperforated wall and existing true duct, not by welding coplanar hole plugs."""
from pathlib import Path
import trimesh,numpy as np,json,hashlib,manifold3d as md,shutil
R=Path(__file__).resolve().parent;H4=R.parents[1]/'H4-slim';path=R/'output/H5_curved_perforated_cover_with_duct.stl';hist=R/'evidence/history-109-grille';hist.mkdir(exist_ok=True)
if path.exists():shutil.copy2(path,hist/'failed_coplanar_plug_repattern.stl')
olddef=json.loads((H4/'skin/evidence/finished-cover-parts-report.json').read_text());newdef=json.loads((R/'evidence/grille-layout-proposal.json').read_text());probe=json.loads((R/'evidence/speaker-grille-source-occlusion-new.json').read_text());assert probe['distance_summaries']['5']['projected_clear_fraction']==1
def man(m):return md.Manifold(md.Mesh64(np.ascontiguousarray(m.vertices,dtype=np.float64),np.ascontiguousarray(m.faces,dtype=np.uint64)))
def mesh(m):
 q=m.simplify(.003).to_mesh64();a=trimesh.Trimesh(q.vert_properties[:,:3],q.tri_verts,process=False);a.merge_vertices(digits_vertex=10);return a
def union(ls):return mesh(md.Manifold.batch_boolean([man(q)for q in ls],md.OpType.Add))
def diff(a,ls):return mesh(md.Manifold.batch_boolean([man(a),*[man(q)for q in ls]],md.OpType.Subtract))
def inter(a,b):return mesh(md.Manifold.batch_boolean([man(a),man(b)],md.OpType.Intersect))
def cy(r,y0,y1,x,z,n=96):
 T=trimesh.transformations.rotation_matrix(np.pi/2,[1,0,0]);T[:3,3]=[x,(y0+y1)/2,z];return trimesh.creation.cylinder(r,y1-y0,sections=n,transform=T)
def box(lo,hi):return trimesh.creation.box(np.array(hi)-lo,transform=trimesh.transformations.translation_matrix((np.array(lo)+hi)/2))
d=np.load(H4/'skin/evidence/curved-cover-closed-blank.npz');v=d['outer_vertices'];f=d['outer_faces'];n=len(v);bb=v.copy();bb[:,1]=-40;counts={};direct={}
for tri in f:
 for a,b in zip(tri,np.roll(tri,-1)):
  k=tuple(sorted((int(a),int(b))));counts[k]=counts.get(k,0)+1;direct[k]=(int(a),int(b))
side=[]
for k,c in counts.items():
 if c==1:
  a,b=direct[k];side.extend([[a,b+n,b],[a,a+n,b+n]])
outer=trimesh.Trimesh(np.vstack([v,bb]),np.vstack([f,f[:,::-1]+n,side]),process=True)
if outer.volume<0:outer.invert()
cover=trimesh.load_mesh(H4/'skin/output/SKIN_H4_curved_cover_closed_blank.stl');duct=trimesh.load_mesh(H4/'skin/output/SKIN_H4_short_curved_sound_duct_construction.stl');adds=[cover,duct];cuts=[]
for m in olddef['mounts']:
 x,z=m['x'],m['z'];contact=m['cover_contact_plane_Y'];adds.append(inter(cy(2.4,contact,55,x,z),outer));cuts.extend([cy(2.65,-40,contact,x,z),cy(1.2,-40,60,x,z),cy(2.,m['outer_screw_flat_seat_Y'],60,x,z)])
for x,z in newdef['grille_hole_centers_XZ']:cuts.append(cy(1.2,10.8,55,x,z,48))
for m in olddef['vents']:cuts.append(box([m['x']-m['width']/2,-20,m['z']-m['height']/2],[m['x']+m['width']/2,60,m['z']+m['height']/2]))
cuts.extend([trimesh.load_mesh(R.parent/'support/output/S4_05_hidden_upper_fork.stl'),trimesh.load_mesh(R/'output/H5_removable_curved_bezel.stl')]);cover=diff(union(adds),cuts);cover.export(path,file_type='stl_ascii');q=trimesh.load_mesh(path,process=True);cc=q.split(only_watertight=False);print('COVER',q.is_volume,len(cc),q.volume,[(len(c.faces),float(c.volume),c.is_volume)for c in sorted(cc,key=lambda c:abs(c.volume),reverse=True)[:4]],flush=True)
good=[c for c in cc if c.is_volume and c.volume>1];bad=[c for c in cc if c not in good];assert len(good)==1 and all(abs(c.volume)<.1 for c in bad),'Cover not a usable single connected part'
for i,c in enumerate(bad):c.export(hist/f'clean_rebuild_residue_{i}.stl')
good[0].export(path,file_type='stl_ascii');q=trimesh.load_mesh(path,process=True);assert q.is_volume and len(q.split(only_watertight=False))==1
rep=dict(olddef);rep.update({'status':'H5_REAL_81_HOLE_CURVED_COVER_REPATTERNED_NOT_ACOUSTIC_RELEASE','grille_hole_centers_XZ':newdef['grille_hole_centers_XZ'],'grille_hole_count':81,'grille_net_area_mm2':newdef['projected_polygon_area_mm2'],'grille_hole_diameter':2.4,'grille_pitch':3.2,'grille_rotation_deg':newdef['rotation_deg'],'minimum_nominal_web_mm':.8,'previous_109_area_mm2':probe['total_polygon_projected_area_mm2']/81*109,'projected_area_reduction_fraction':1-81/109,'cover_current_file':str(path.relative_to(R)),'cover_sha256':hashlib.sha256(path.read_bytes()).hexdigest(),'cover_volume_mm3':float(q.volume),'cover_closed_components':1,'removed_nonphysical_export_residues':[{'signed_volume_mm3':float(c.volume),'faces':len(c.faces),'watertight':bool(c.is_watertight),'bounds':c.bounds.tolist()}for c in bad],'exact_5mm_ray_review':'speaker-grille-source-occlusion-new.json','limits':['81-hole grille deliberately reduces nominal projected area by25.69%; equal loudness/acoustics not claimed.','Whale tail, ribbons and original character exterior unchanged; near-field +Y area rays clear through5mm on sampled apertures.','Toolpath/tolerance/skin-thickness/manufacturing still require review.']});(R/'evidence/finished-cover-parts-report.json').write_text(json.dumps(rep,indent=2));print('COVER_READY',rep['cover_sha256'],flush=True)
