from geometry_core import *
B=R.parent;F=R/'construction/lower-rear-service-panel';F.mkdir(exist_ok=True)
def solid(m):
 q=mf.Manifold(mf.Mesh64(np.asarray(m.vertices,np.float64),np.asarray(m.faces,np.uint64)));assert q.status()==mf.Error.NoError;return q
def mesh(q):
 a=q.to_mesh64();return trimesh.Trimesh(a.vert_properties[:,:3],a.tri_verts,process=False)
def groups(m):return sorted([m.submesh([ids],append=True,repair=False)for ids in trimesh.graph.connected_components(m.face_adjacency,nodes=np.arange(len(m.faces)),engine='scipy')],key=lambda a:abs(a.volume),reverse=True)
rawp=F/'fixed_skirt_before_part_cleanup.stl';raw=trimesh.load_mesh(rawp);ps=groups(raw);assert ps[0].is_volume;trims=[]
for i,a in enumerate(ps[1:],1):
 assert abs(a.volume)<3 and min(a.extents)<.7,(i,a.volume,a.extents)
 p=F/f'fixed_skirt_seam_trim_{i:03d}.stl';p.write_text(trimesh.exchange.stl.export_stl_ascii(a));trims.append({'path':str(p.relative_to(R)),'sha256':sha(p),'volume_mm3':float(a.volume),'bounds_mm':a.bounds.tolist(),'disposition':'Sub0.7mm seam-edge return/finish candidate; explicitly archived, not a separate loose print component.'})
npzp=B/'joints/construction/bezel-service/actual_bezel_plusY50_negative.npz';d=np.load(npzp);negative=mf.Manifold(mf.Mesh64(d['vert_properties'],d['tri_verts'],merge_from_vert=d['merge_from_vert'],merge_to_vert=d['merge_to_vert']));assert negative.status()==mf.Error.NoError
q=solid(ps[0]);before=q.volume();q=q-negative
p=O/'H6_skirt_lower_panel_service.stl';p.write_text(trimesh.exchange.stl.export_stl_ascii(mesh(q)));rd=trimesh.load_mesh(p);rs=groups(rd);res=[]
for i,a in enumerate(rs[1:],1):
 rp=F/f'bezel_difference_residue_{i:03d}.stl';rp.write_text(trimesh.exchange.stl.export_stl_ascii(a));res.append({'path':str(rp.relative_to(R)),'sha256':sha(rp),'volume_mm3':float(a.volume),'faces':len(a.faces),'closed':bool(a.is_volume)})
assert rs[0].is_volume and all(abs(a.volume)<.01 and max(a.extents)<.8 for a in rs[1:]),'Only explicitly recorded sub0.8mm machining edges may be finished; never discard a substantial part'
p.write_text(trimesh.exchange.stl.export_stl_ascii(rs[0]));rd=trimesh.load_mesh(p);assert rd.is_volume and len(groups(rd))==1
coverp=O/'H6_curved_cover_lower_panel_service.stl';cm=trimesh.load_mesh(coverp);assert cm.is_volume and len(groups(cm))==1
sk=solid(rd);co=solid(cm);stand_neg=solid(trimesh.load_mesh(B/'joints/construction/skirt-stand-service/actual_fork_rearward_60mm_negative.stl'))
oldcoverp=B/'joints/output/H6_curved_cover_thermal_side_relief.stl';oldco=solid(trimesh.load_mesh(oldcoverp));high=mf.Manifold.cube([300,300,300]).translate([-150,-150,90.5]);diff=((co-oldco)+(oldco-co))^high
recs=[]
for lid,path,m in [('skirt',p,rd),('rear_cover',coverp,cm)]:recs.append({'logical_id':lid,'path':str(path.relative_to(R)),'sha256':sha(path),'volume_mm3':float(m.volume),'center_mass_mm':m.center_mass.tolist(),'closed':True,'connected_components':1,'bounds_mm':m.bounds.tolist()})
report={'status':'PAIRED_REAR_SERVICE_PARTS_AUTHOR_CANDIDATE_REQUIRES_INDEPENDENT_STATIC_AND_MOTION_REVIEW','parts':recs,'sources':[{'path':str(x),'sha256':sha(x)}for x in[rawp,npzp,oldcoverp]],'fixed_seam_edge_finishing_trims':trims,'bezel_cut_numerical_residues':res,'bezel_continuous_passage_removed_mm3':float(before-q.volume()),'fixed_skirt_vs_actual_stand_plusY60_clearance_negative_mm3':float((sk^stand_neg).volume()),'fixed_skirt_vs_actual_bezel_plusY50_clearance_negative_mm3':float((sk^negative).volume()),'paired_static_overlap_mm3':float((sk^co).volume()),'cover_above_Z90p5_symmetric_difference_mm3':float(diff.volume()),'closure':'Original lower rear skirt becomes a continuation of the removable curved cover with0.30mm seam to the fixed skirt; two real hidden ribs join the extension. The369mm3 isolated center return remains in the transferred physical panel.','service_order':'Remove cover4 screws → cover+Y50 while fork/bezel remain → bezel+Y50 → upper fork4M3 release → wholeS6 assembly+Y180. Actual independent sweep still required.','limits':['Thin seam-edge finishing includes explicitly archived sub0.7mm return fragments, not a claim every art point is preserved.','Rib strength, molding/printing shrinkage, support cleanup and thermal/acoustic performance remain unqualified.']};(E/'lower-service-pair-author-review.json').write_text(json.dumps(report,indent=2));print(json.dumps(report,indent=2),flush=True)
