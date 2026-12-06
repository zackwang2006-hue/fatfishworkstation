"""Independent geometric review of root-authored two-vent underside relief."""
from geometry_core import *
from triangle_prism_trial import tr
B=R.parent;path=B/'joints/output/H6_curved_cover_thermal_side_relief.stl';oldp=O/'H6_curved_cover_restored_airways.stl';cutp=B/'joints/construction/cover-thermal-side-relief/two_vent_underside_negative.stl'
m=trimesh.load_mesh(path);old=trimesh.load_mesh(oldp);cut=trimesh.load_mesh(cutp);assert m.is_volume
def solid(a):return mf.Manifold(mf.Mesh64(np.asarray(a.vertices,np.float64),np.asarray(a.faces,np.uint64)))
q=solid(m);defs=json.loads((H/'evidence/finished-cover-parts-report.json').read_text());d=np.load(R.parents[1]/'H4-slim/skin/evidence/curved-cover-closed-blank.npz');surface=trimesh.Trimesh(d['outer_vertices'],d['outer_faces'],process=False)
F=R/'construction/thermal-side-channel-review';F.mkdir(parents=True,exist_ok=True)
def ysurface(xs,z):
 pts=np.array([[x,-20,z]for x in xs]);loc,ri,ti=surface.ray.intersects_location(pts,np.tile([0,1,0],(len(xs),1)),multiple_hits=True);ys=np.full(len(xs),np.nan)
 for p,i in zip(loc,ri):ys[i]=p[1]
 assert np.isfinite(ys).all();return ys
def capsule(a,b,r):
 dv=np.array(b)-a;length=np.linalg.norm(dv);mat=trimesh.geometry.align_vectors([0,0,1],dv/length)
 return mf.Manifold.cylinder(length,r,r,32).transform(mat[:3,:]).translate(a)+mf.Manifold.sphere(r,20).translate(a)+mf.Manifold.sphere(r,20).translate(b)
rows=[]
for idx in [12,15]:
 a=defs['vents'][idx];xs=np.linspace(9.15,4.85,44);ys=ysurface(xs,a['z']);track=np.column_stack([xs,ys+.45,np.full(len(xs),a['z'])]);track=np.vstack([[xs[0],ys[0]-3,a['z']],track,[xs[-1],ys[-1]+8,a['z']]])
 proofs=[]
 for radius in [.20,.25,.30]:
  air=mf.Manifold.batch_boolean([capsule(u,v,radius)for u,v in zip(track[:-1],track[1:])],mf.OpType.Add);vol=float((air^q).volume());proofs.append({'radius_mm':radius,'continuous_air_tube_area_mm2':float(np.pi*radius**2),'solid_intersection_mm3':vol})
  if radius==.25:tr(air).export(F/f'vent{idx}_continuous_0p5mm_air_tube.stl')
 # Positive-axis physical roof chord at a dense equal-area grid, excluding remote tails.
 xx=np.linspace(4.55,9.45,36);zz=np.linspace(a['z']-.70,a['z']+.70,13);pts=np.array([[x,-20,z]for z in zz for x in xx]);loc,ri,ti=surface.ray.intersects_location(pts,np.tile([0,1,0],(len(pts),1)),multiple_hits=True);surf=np.full(len(pts),np.nan)
 for p,i in zip(loc,ri):surf[i]=p[1]
 loc,ri,ti=m.ray.intersects_location(pts,np.tile([0,1,0],(len(pts),1)),multiple_hits=True);hits={}
 for p,i in zip(loc,ri):
  if p[1]>surf[i]+.05:hits.setdefault(int(i),[]).append(p[1])
 roof=[]
 for i,hh in hits.items():
  hh=sorted(set(round(x,7)for x in hh))
  if len(hh)>=2 and hh[0]-surf[i]<2:roof.append({'start_mm':[float(pts[i,0]),hh[0],float(pts[i,2])],'axial_material_chord_mm':hh[1]-hh[0]})
 rows.append({'vent_index':idx,'nominal_rectangle':a,'path_mm':track.tolist(),'path_description':'Inside vent → +Y to curved outer+0.45mm → −X along the actual curved underside → +Y8mm through the free left end.','continuous_tube_checks':proofs,'near_roof_chord_samples':len(roof),'roof_axial_chord_min_mm':min(x['axial_material_chord_mm']for x in roof)if roof else None,'roof_smallest_samples':sorted(roof,key=lambda x:x['axial_material_chord_mm'])[:12]})
# Inspect removed old surfaces by normal; this is a finite sampling screen, not visibility proof.
centers=old.triangles_center;bb=cut.bounds;ids=np.flatnonzero(np.all(centers>=bb[0],axis=1)&np.all(centers<=bb[1],axis=1));inside=cut.contains(centers[ids]-old.face_normals[ids]*.001);ids=ids[inside];surfrec={'sampled_old_surface_faces_in_cut':len(ids),'rear_facing_removed_area_mm2':float(old.area_faces[ids[old.face_normals[ids,1]>.15]].sum()),'front_facing_removed_area_mm2':float(old.area_faces[ids[old.face_normals[ids,1]<-.15]].sum()),'removed_face_centers_bounds_mm':[centers[ids].min(0).tolist(),centers[ids].max(0).tolist()]if len(ids)else None}
report={'status':'INDEPENDENT_GEOMETRIC_CHANNEL_SUBSET_REVIEW','sources':[{'path':str(p),'sha256':sha(p)}for p in[path,oldp,cutp]],'closed':bool(m.is_volume),'bounds_unchanged':bool(np.array_equal(m.bounds,old.bounds)),'parts':rows,'surface_removal_screen':surfrec,'limitations':['Continuous tube free volume only proves a nonzero geometric air route; it does not determine pressure drop, natural convection or thermal rating.','Axial chord is not normal wall thickness; angled/terminal thin edges and printing supports remain subject to actual manufacturing screen.','Local face-center normal test is not a complete visual occlusion test; final real render remains required.']};(E/'thermal-side-channel-independent-review.json').write_text(json.dumps(report,indent=2));print(json.dumps({**report,'parts':[{k:v for k,v in r.items()if k not in['path_mm','roof_smallest_samples']}for r in rows]},indent=2))
