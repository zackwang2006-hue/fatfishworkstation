"""Readonly physical-cover ray screen; independent full assembly audit is separate."""
from geometry_core import *
import sys
defs=json.loads((H/'evidence/finished-cover-parts-report.json').read_text())
holes=defs['grille_hole_centers_XZ'];samples=[];labels=[]
for i,(x,z)in enumerate(holes):
 for r in [0,.4,.8,1.1]:
  for a in ([0]if r==0 else np.arange(12)*2*np.pi/12):samples.append([x+r*np.cos(a),10.8,z+r*np.sin(a)]);labels.append({'type':'speaker','index':i})
for i,v in enumerate(defs['vents']):
 for x in np.linspace(v['x']-v['width']/2+.1,v['x']+v['width']/2-.1,9):
  for z in np.linspace(v['z']-v['height']/2+.1,v['z']+v['height']/2-.1,5):samples.append([x,-20,z]);labels.append({'type':'vent','index':i})
samples=np.array(samples);directions=np.tile([0,1,0],(len(samples),1));rows=[]
blank=np.load(R.parents[1]/'H4-slim/skin/evidence/curved-cover-closed-blank.npz');outer=trimesh.Trimesh(blank['outer_vertices'],blank['outer_faces'],process=False)
loc,ri,ti=outer.ray.intersects_location(samples,directions,multiple_hits=True);outer_y=np.full(len(samples),np.nan)
for point,ray in zip(loc,ri):outer_y[ray]=point[1]
target='H6_curved_cover_restored_airways.stl'if'--restored'in sys.argv else'H6_curved_cover_actual_fastener_clearance.stl'
for p in [H/'output/H5_curved_perforated_cover_with_duct.stl',O/target]:
 m=trimesh.load_mesh(p);loc,ri,ti=m.ray.intersects_location(samples,directions,multiple_hits=True);hits={}
 for point,ray,face in zip(loc,ri,ti):
  if point[1]>=60:continue
  label=labels[ray];key=(label['type'],label['index']);hits.setdefault(key,[]).append({'sample':int(ray),'point_mm':point.tolist(),'distance_mm':float(point[1]-samples[ray,1]),'distance_from_original_outer_face_mm':float(point[1]-outer_y[ray]),'face':int(face)})
 rows.append({'path':str(p),'sha256':sha(p),'hits':[{'type':k[0],'opening':k[1],'records':v}for k,v in hits.items()],'speaker_openings_with_hits':len([k for k in hits if k[0]=='speaker']),'vent_openings_with_hits':len([k for k in hits if k[0]=='vent'])});print(p.name,rows[-1]['speaker_openings_with_hits'],rows[-1]['vent_openings_with_hits'],flush=True)
dest='cover-air-opening-restored-author-screen.json'if'--restored'in sys.argv else'cover-air-opening-author-screen.json'
(E/dest).write_text(json.dumps({'status':'READONLY_SAMPLED_PHYSICAL_OPENING_SCREEN','speaker_samples_per_hole':37,'speaker_start_Y':10.8,'far_limit_Y':60,'vent_grid_per_slot':[9,5],'samples':samples.tolist(),'labels':labels,'rows':rows,'limits':'Sampled rays are not a certified full aperture area or acoustic/thermal qualification. The full actual assembly must also be checked.'},indent=2))
