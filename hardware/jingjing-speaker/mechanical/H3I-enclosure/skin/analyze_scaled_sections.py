"""Actual triangle-plane sections; exterior necessary-space data, never cavity approval."""
from pathlib import Path
import numpy as np,trimesh,json,hashlib
import matplotlib;matplotlib.use('Agg')
import matplotlib.pyplot as plt
ROOT=Path(__file__).resolve().parent
data=np.load(ROOT/'input/R3e_actual_meshes.npz');meta=json.loads((ROOT/'input/R3e_actual_meshes.json').read_text());meshes={r['source']:trimesh.Trimesh(data[r['key']+'_vertices'],data[r['key']+'_faces'],process=False) for r in meta['meshes']}
def section(name,z,scale):return trimesh.intersections.mesh_plane(meshes[name],[0,0,1],[0,0,z/scale])*scale
def crossings(seg,x):
 if len(seg)==0:return []
 a=seg[:,0,:2];b=seg[:,1,:2];dx=b[:,0]-a[:,0];good=np.abs(dx)>1e-9;t=(x-a[:,0])/np.where(good,dx,1);good&=(t>=-1e-8)&(t<=1+1e-8);ys=np.sort((a[:,1]+t*(b[:,1]-a[:,1]))[good]);out=[]
 for y in ys:
  if not out or abs(y-out[-1])>.02:out.append(float(y))
 return [round(y,3) for y in out]
records=[]
for scale in [1.,1.12,1.16,1.20]:
 rows=[]
 for z in range(90,161,10):
  fields={}
  for name in ['Spring_59_skirt','Body']:
   seg=section(name,z,scale);pts=seg[:,:,:2].reshape(-1,2)
   fields[name]={'xy_bounds_mm':[np.round(pts.min(0),3).tolist(),np.round(pts.max(0),3).tolist()] if len(pts) else None,'section_span_mm':np.round(np.ptp(pts,axis=0),3).tolist() if len(pts) else None,'Y_crossings_by_X_mm':{str(x):crossings(seg,x) for x in [-25,-20,-10,0,10,20,25]}}
  rows.append({'world_Z_mm':z,'source_Z_mm':round(z/scale,3),'surfaces':fields})
 records.append({'uniform_scale':scale,'overall_height_mm':249.962*scale,'skirt_Z_range_mm':[57*scale,137*scale],'sections':rows})
# Rear occluders are distinct named author meshes; show real crossings at centerline.
occlusion=[]
scale=1.16
for z in [100,110,120,130,140,150]:
 for x in [-20,0,20]:
  hits=[]
  for name,mesh in meshes.items():
   ys=crossings(section(name,z,scale),x)
   if ys:hits.append({'mesh':name,'Y_min':min(ys),'Y_max':max(ys),'count':len(ys)})
  occlusion.append({'scale':scale,'X_mm':x,'Z_mm':z,'surfaces':sorted(hits,key=lambda h:h['Y_max'],reverse=True)})
report={'status':'MEASURED_EXTERIOR_SURFACES_NOT_VALIDATED_INTERNAL_SPACE','source_npz_sha256':hashlib.sha256((ROOT/'input/R3e_actual_meshes.npz').read_bytes()).hexdigest(),'method':'Actual triangle intersections with world horizontal plane. At selected X, interpolate all segment crossings; do not substitute bounding box or convex hull for cavity.','limitations':['Body contains arms and internal source skin; skirt contains apron/ruffles and overlaps.','Multiple or missing crossings do not define a watertight shell or usable inside.','All scale candidates are uniform XYZ around world origin; no face/head/UV or body proportion change.','Wall thickness, fastening, speaker back volume, harness, thermal and assembly margins still need CAD.'],'variants':records,'rear_occluder_samples_at_scale1_16':occlusion}
(ROOT/'evidence/scaled-sections.json').write_text(json.dumps(report,indent=2),encoding='utf-8')
fig,ax=plt.subplots(2,3,figsize=(12,8))
for a,z in zip(ax.flat,[90,100,110,120,140,160]):
 for name,color in [('Spring_59_skirt','#285cba'),('Body','#c56a41')]:
  seg=section(name,z,1.16)
  for line in seg:a.plot(line[:,0],line[:,1],color=color,lw=.55)
 a.axvline(0,color='#aaa',lw=.4);a.axhline(0,color='#aaa',lw=.4);a.set_title(f'Uniform1.16, world Z={z} mm');a.set_aspect('equal');a.set_xlim(-60,60);a.set_ylim(-45,55);a.grid(alpha=.15)
fig.suptitle('Actual skirt(blue) / body(orange) sections: exterior surfaces, NOT cavity approval');fig.tight_layout();fig.savefig(ROOT/'preview/scale1_16_actual_sections.png',dpi=160)
print('SCALE | Z | skirt width/depth | X0 Y crossings | X20 Y crossings')
for r in records:
 if r['uniform_scale']==1:continue
 for row in r['sections']:
  sk=row['surfaces']['Spring_59_skirt'];print(r['uniform_scale'],row['world_Z_mm'],sk['section_span_mm'],sk['Y_crossings_by_X_mm']['0'],sk['Y_crossings_by_X_mm']['20'])
