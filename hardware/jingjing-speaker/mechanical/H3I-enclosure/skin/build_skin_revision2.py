"""I2: retain I1 evidence; remove verified hidden layers, open USB path, relieve near hair."""
from pathlib import Path
ROOT=Path(__file__).resolve().parent
code=(ROOT/'build_skin_assembly.py').read_text(encoding='utf-8')
code=code.replace("OUT=ROOT/'output';PRE=ROOT/'preview';EVI=ROOT/'evidence'","OUT=ROOT/'output-I2';PRE=ROOT/'preview-I2';EVI=ROOT/'evidence-I2'")
code=code.replace("'H3I_I1_skin_assembly_preview.blend'","'H3I_I2_integrated_candidate.blend'")
code=code.replace("(.025,.055,.15)","(.012,.025,.075)")
insert='''
def boxplanes(x0,x1,y0,y1,z0,z1):
 return [(Vector((x0/1000,0,0)),Vector((-1,0,0))),(Vector((x1/1000,0,0)),Vector((1,0,0))),(Vector((0,y0/1000,0)),Vector((0,-1,0))),(Vector((0,y1/1000,0)),Vector((0,1,0))),(Vector((0,0,z0/1000)),Vector((0,0,-1))),(Vector((0,0,z1/1000)),Vector((0,0,1)))]
raw_npz=np.load(ROOT/'input/R3e_actual_meshes.npz');raw_md=json.loads((ROOT/'input/R3e_actual_meshes.json').read_text());raw_sk=next(r for r in raw_md['meshes'] if r['source']=='Spring_59_skirt')
vis_tri=raw_npz[raw_sk['key']+'_vertices'][raw_npz[raw_sk['key']+'_faces']]*scale
vis_xz=vis_tri[:,:,[0,2]];vis_u=vis_xz[:,1]-vis_xz[:,0];vis_w=vis_xz[:,2]-vis_xz[:,0];vis_det=vis_u[:,0]*vis_w[:,1]-vis_u[:,1]*vis_w[:,0];vis_ok=np.abs(vis_det)>1e-9;vis_den=np.where(vis_ok,vis_det,1)
def is_hidden(f):
 p=f.calc_center_median()*1000;q=np.array([p.x,p.z])-vis_xz[:,0];b=(q[:,0]*vis_w[:,1]-q[:,1]*vis_w[:,0])/vis_den;c=(vis_u[:,0]*q[:,1]-vis_u[:,1]*q[:,0])/vis_den;ok=vis_ok&(b>=-1e-8)&(c>=-1e-8)&(b+c<=1+1e-8)
 if not ok.any():return False
 ys=vis_tri[:,0,1]+b*(vis_tri[:,1,1]-vis_tri[:,0,1])+c*(vis_tri[:,2,1]-vis_tri[:,0,1]);yy=ys[ok]
 return float(yy.min())+.8<p.y<float(yy.max())-.8
usb_channel=boxplanes(8.5,26.5,20,30,45,90)
main_clearance=boxplanes(-32.8,32.8,-15.3,40.3,88.1,90.3)
mute_clearance=boxplanes(-29.8,-21.2,8.7,13.3,80.1,88.7)
relief_records=[]
def smoothstep(a,b,x):
 t=max(0.,min(1.,(x-a)/(b-a)));return t*t*(3-2*t)
'''
code=code.replace('def cut_inside(bm,planes):',insert+'\ndef cut_inside(bm,planes,hidden_only=False):')
code=code.replace("n=len(doomed)\n+", "n=len(doomed)\n+") if False else code
needle=' n=len(doomed)\n if doomed:'
assert needle in code
code=code.replace(needle," if hidden_only:doomed=[f for f in doomed if is_hidden(f)]\n n=len(doomed)\n if doomed:")
needle=" core_removed=cut_inside(bm,core) if name=='Body' else 0"
assert needle in code
code=code.replace(needle,needle+"\n hidden_removed=0;usb_removed=0\n if name=='Spring_59_skirt':\n  hidden_removed=cut_inside(bm,main_clearance,True)+cut_inside(bm,mute_clearance,True)\n  usb_removed=cut_inside(bm,usb_channel)\n if name=='Body':usb_removed=cut_inside(bm,usb_channel)")
needle=" o['rear_window_cut']='Actual mesh faces removed in bounded rear service volume; UV interpolated by bmesh'"
assert needle in code
relief='''
 moved=0;max_shift=0
 if 'hair' in name.lower() or name=='Spring_60_whale_tail':
  for vert in o.data.vertices:
   x,y,z=vert.co*1000;delta=0
   if 'hair' in name.lower() and 44<y<54:
    mask=(1-smoothstep(26,30,abs(x)))*smoothstep(130,136,z)*(1-smoothstep(182,188,z));delta=5*(1-smoothstep(44,54,y))*mask
   if name=='Spring_60_whale_tail' and 44<y<52:
    mask=smoothstep(8,13,x)*(1-smoothstep(27,32,x))*smoothstep(108,112,z)*(1-smoothstep(119,124,z));delta=3*(1-smoothstep(44,52,y))*mask
   if delta>1e-5:vert.co.y+=delta/1000;moved+=1;max_shift=max(max_shift,delta)
 if moved:relief_records.append({'source':name,'vertices_moved':moved,'maximum_rear_shift_mm':max_shift,'scope':'Only local near-vent rear decoration, no head/face or body proportion changes'})
'''
code=code.replace(needle,relief+needle)
code=code.replace("'hidden_core_removed_split_faces':core_removed}","'hidden_core_removed_split_faces':core_removed,'guarded_hidden_skirt_removed_split_faces':hidden_removed,'USB_channel_removed_split_faces':usb_removed}")
needle='def import_binary_stl(path):'
adaptercut='''
# The closed adapter receives a true Boolean USB plug channel, not a hidden overlap.
vv=[(x/1000,y/1000,z/1000) for z in [45,90] for y in [20,30] for x in [8.5,26.5]]
ff=[(0,2,3,1),(4,5,7,6),(0,1,5,4),(2,6,7,3),(0,4,6,2),(1,3,7,5)]
cm=bpy.data.meshes.new('USB_channel_cutter');cm.from_pydata(vv,[],ff);cm.update();co=bpy.data.objects.new('TEMP_USB_CHANNEL_CUTTER',cm);s.collection.objects.link(co)
bpy.context.view_layer.objects.active=adapter;adapter.select_set(True);mod=adapter.modifiers.new('Real_USB_access_channel','BOOLEAN');mod.operation='DIFFERENCE';mod.solver='EXACT';mod.object=co;bpy.ops.object.modifier_apply(modifier=mod.name);bpy.data.objects.remove(co,do_unlink=True)
adapter['USB_channel']='Actual boolean18x10mm x[8.5,26.5],Y[20,30],Z[45,90]; connector plug envelope provisional'
'''
code=code.replace(needle,adaptercut+'\n'+needle)
needle="(EVI/'skin-integration-preview.json').write_text"
extra="""for row in holehits+venthits:
 row['nearest_surface_gap_from_Y44_mm']=min(h['nearest_Y_mm']-44 for h in row['hits'])
 row['interpretation']='near-contact risk' if row['nearest_surface_gap_from_Y44_mm']<2 else ('close optical interception' if row['nearest_surface_gap_from_Y44_mm']<5 else 'distant line-of-sight interception, not sealed blockage')
report['revision']='I2_SKIN_WITH_FROZEN62_PART_CAD';report['CAD_report_sha256']=hashlib.sha256((CAD/'cad-report.json').read_bytes()).hexdigest();report['local_rear_decor_relief']=relief_records;report['USB_channel_mm']={'X':[8.5,26.5],'Y':[20,30],'Z':[45,90],'qualification':'Real source-skin cut and adapter Boolean; plug outer envelope not frozen, insertion force and cable bend untested'}
report['hidden_layer_guard']='Only skirt fragments whose center is more than0.8mm inside both extreme original Y surface crossings were removed from main/mute clearance boxes. This is a local hidden-layer screen, not a complete solid-wall proof.'
report['grille_near_contact_under2mm_count']=sum(r['nearest_surface_gap_from_Y44_mm']<2 for r in holehits);report['vent_near_contact_under2mm_count']=sum(r['nearest_surface_gap_from_Y44_mm']<2 for r in venthits)
"""
code=code.replace(needle,extra+needle)
exec(compile(code,str(ROOT/'build_skin_assembly.py'),'exec'))
