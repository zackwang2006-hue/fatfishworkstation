from geometry_core import *
from triangle_prism_trial import tr
source=H/'output/H5_skirt_shell_clearance.stl';q=mm(trimesh.load_mesh(source));cuts=[];rows=[]
for side in ['Left','Right']:
 p=R/'output/parts'/f'H6_{side}_leg_shoe_double_socket.stl';leg=mm(trimesh.load_mesh(p));leg=leg^mf.Manifold.cube((200,200,20)).translate((-100,-100,70))
 # Upper-leg installation envelope, 0.2 XY and 0.2 axial allowance. The
 # source is translated in0.25mm steps; independent actual-service sweep
 # remains required, rather than claiming analytical continuous clearance.
 e=mf.Manifold.batch_boolean([leg.translate((dx,dy,dz))for dx in [-.2,.2]for dy in [-.2,.2]for dz in np.arange(-8,.201,.25)],mf.OpType.Add)
 cuts.append(e);rows.append({'side':side,'input':str(p.relative_to(R)),'sha256':sha(p),'motion_Z_mm':[-8,0],'sample_step_mm':.25,'radial_axis_aligned_clearance_mm':.2,'nominal_cut_volume_inside_skirt_mm3':float((q^e).volume())});tr(e).export(R/'construction'/f'{side}_leg_installation_envelope.stl')
qnew=q-mf.Manifold.batch_boolean(cuts,mf.OpType.Add);m=tr(qnew);p=R/'output/parts/H6_skirt_leg_installation_clearance.stl';m.export(p);read=trimesh.load_mesh(p);report={'status':'H6_SKIRT_HIDDEN_LEG_OPENINGS_CANDIDATE','source_sha256':sha(source),'part':{'name':p.stem,'path':str(p.relative_to(R)),'sha256':sha(p),'volume_mm3':float(read.volume),'is_volume':bool(read.is_volume),'components':len(read.split(only_watertight=False))},'operations':rows,'removed_volume_mm3':float(q.volume()-qnew.volume()),'limits':['Independent actual leg sweep required.','Only hidden lower internal skirt/leg junction modified; source visible art mesh itself is not yet thickened or merged.']};(E/'skirt-leg-installation-clearance.json').write_text(json.dumps(report,indent=2));print(json.dumps(report,indent=2),flush=True)
