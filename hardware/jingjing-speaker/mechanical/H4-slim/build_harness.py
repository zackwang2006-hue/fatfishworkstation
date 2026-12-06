"""Exact-width FFC folding candidate and transformed microphone islands (mm)."""
from pathlib import Path
import cadquery as cq,numpy as np,json,math,hashlib
R=Path(__file__).resolve().parent;O=R/'harness';O.mkdir(exist_ok=True)
E=json.loads((R.parents[1]/'requirements/h1c-mechanical-interface.json').read_text(encoding='utf-8-sig'));parts=[]
def box(a,b,c,p):return cq.Workplane('XY').box(a,b,c).translate(tuple(p)).val()
def zc(x,y,a,b,r):return cq.Workplane('XY',origin=(x,y,a)).circle(r).extrude(b-a).val()
def rigid(s,T):
 T=np.array(T);assert np.max(np.abs(T[:3,:3].T@T[:3,:3]-np.eye(3)))<1e-8 and np.linalg.det(T[:3,:3])>.999999
 return s.moved(cq.Plane(origin=tuple(T[:3,3]),xDir=tuple(T[:3,0]),normal=tuple(T[:3,2])).location)
def add(n,s,kind,role='physical',color=(.12,.15,.2),note=''):
 s=s.clean();assert s.isValid() and len(s.Solids())==1,(n,len(s.Solids()))
 cq.exporters.export(s,str(O/(n+'.step')));cq.exporters.export(s,str(O/(n+'.stl')),tolerance=.025,angularTolerance=.08)
 b=s.BoundingBox();c=s.Center();parts.append(dict(name=n,kind=kind,role=role,volume_mm3=s.Volume(),com_mm=[c.x,c.y,c.z],bounds_mm=[[b.xmin,b.ymin,b.zmin],[b.xmax,b.ymax,b.zmax]],color=color,note=note))
 return s

# Connector-entry planes from actual placed body edges, inserted3.5mm assumption.
# Cable in theYZ plane, no twist; two exposed end contacts are opposite faces.
z0,z1=86.1,105.6;A=18.878-3.5;B=12.478-3.5;L=50.;th=.33;W=10.55;r=5+th/2
vertical=z1-z0-2*r;C=(L-(math.pi*r+vertical)+A+B)/2
p=[(A,z0),(C,z0)];ns=[(0,1),(0,1)]
for t in np.linspace(-math.pi/2,0,49)[1:]:p.append((C+r*math.cos(t),z0+r+r*math.sin(t)));ns.append((-math.cos(t),-math.sin(t)))
p.append((C+r,z1-r));ns.append((-1,0))
for t in np.linspace(0,math.pi/2,49)[1:]:p.append((C+r*math.cos(t),z1-r+r*math.sin(t)));ns.append((-math.cos(t),-math.sin(t)))
p.append((B,z1));ns.append((0,-1));p=np.array(p);ns=np.array(ns)
poly=np.vstack([p+ns*th/2,(p-ns*th/2)[::-1]])
pl=cq.Plane(origin=(-W/2,0,0),xDir=(0,1,0),normal=(1,0,0))
ffc=cq.Workplane(pl).polyline(poly.tolist()).close().extrude(W).val()
add('H4_FFC_20way_50mm_fold_envelope',ffc,'FFC','allocated_harness_envelope',(.82,.63,.22),'Custom candidate,10.50+/-0.05 wide,0.30+/-0.03 end thickness. Entire route uses max thickness conservatively. Opposite-face end contacts;3.5mm insertion depth and5mm inside static radius are engineering assumptions pending connector/cable confirmation.')
route=dict(length_centreline_analytic_mm=L,polyline_length_mm=float(np.linalg.norm(np.diff(p,axis=0),axis=1).sum()),max_width_mm=W,max_thickness_mm=th,inside_bend_radius_mm=5,straight_end_lengths_mm=[C-A,C-B],reinforcement_max_mm=8.5,centres_yz_mm=p.tolist(),insertion_depth_assumption_mm=3.5,connector_mouths_yz_mm=[[18.878,z0],[12.478,z1]],contact_orientation='opposite end surfaces when flattened; no twist;1-to1 continuity requires cable verification')

mic=json.loads((R/'skin/evidence/microphone-front-pair-interface.json').read_text())
for pos in mic['placements']:
 name='MicLeft' if pos['side']=='left' else 'MicRight';T=np.array(pos['board_local_to_world']);b=E['boards'][name]
 assert np.max(np.abs(T-np.array(b['world_from_board'])))<1e-8, 'Native mechanical interface and source mic pose disagree'
 def tx(s):return rigid(s,T)
 add('PCB_'+name,tx(box(10,12,1,(5,6,-.5))),'FR4',color=(.025,.22,.12),note='Native10x12x1 board; no scaling. Rigid transform from actual source surface screen.')
 for c in b['components']:
  x0,y0,x1,y1=c['body_xy_mm'];a,z=c['allocated_body_z_mm']
  add('ENV_'+name+'_'+c['ref'],tx(box(x1-x0,y1-y0,z-a,((x0+x1)/2,(y0+y1)/2,(a+z)/2))),'component_proxy','allocated_component_envelope',note=c['code']+' individual native envelope')
 # Removable lower rail and fixed U-shaped edge pocket leave0.3mm peripheral gap.
 tray=box(13.6,15,1.1,(5,6,-3.75))
 for x in [-1.05,11.05]:tray=tray.fuse(box(1.5,15,4.6,(x,6,-.9)))
 tray=tray.fuse(box(13.6,1.2,4.6,(5,12.9,-.9)))
 for x in [.5,9.5]:tray=tray.fuse(box(1,2,1,(x,11.5,.8)))
 # Lower endstop stays below the plug; corner lips do not cross its6.4mm width.
 tray=tray.fuse(box(13.6,1.2,3.2,(5,-.9,-1.6)))
 for x in [.3,9.7]:tray=tray.fuse(box(1.4,1.6,1,(x,.8,.8)))
 add('H4_'+name+'_edge_clip_candidate',tx(tray),'polymer',note='Back supports clear B capacitor by0.25mm. Lower endstop and four corner lips positively retain PCB while leavingSH plug corridor. Elastic insertion/material strain and attachment to finished skin remain pending; do not treat as a qualified snap fit.')
 # Flexible, directly aligned top-port boot; includes a rectangular seal seat
 # over the entire microphone top, not a bore that misses the offset MEMS port.
 endw=1.1+pos['straight_duct_length_mm']
 boot=zc(5,8.375,1.25,endw,2.5).cut(zc(5,8.375,1.2,endw+.1,1.5))
 boot=boot.fuse(box(3.6,4.5,.4,(5,9,1.45))).cut(zc(5,8.375,1.2,1.75,.7))
 add('H4_'+name+'_sealed_port_boot',tx(boot),'silicone',color=(.12,.12,.14),note=f'{endw-1.25:.3f}mm direct duct to max1.1+0.15 soldered sensor allocation,ID3mm;0.4mm seal seat with1.4mm offset port. Compression, port frequency response and exact mounting not tested.')

# MatchedSH plugs, in their actual rotated board frames; full mated envelope
# intentionally includes its own native header and is checked against everything else.
for m in E['connector_extras']['MIC_SH']['mated_instances']:
 x0,y0,z0,x1,y1,z1=m['mated_body_local_bbox_mm'];s=box(x1-x0,y1-y0,z1-z0,((x0+x1)/2,(y0+y1)/2,(z0+z1)/2))
 if m['board']=='AudioFrontEnd':s=s.translate((-16,-12,104.5))
 else:
  pos=next(p for p in mic['placements'] if ('MicLeft' if p['side']=='left' else 'MicRight')==m['board'])
  s=rigid(s,pos['board_local_to_world'])
 add('MATED_'+m['board']+'_'+m['ref'],s,'connector_mate_proxy','allocated_mate_envelope',(.75,.73,.63),'SHR-04V-S engineering envelope including native header; manufacturer reference dimensions plus allocation, not a tolerance guarantee. Wire bends and5mm release space pending.')

# All intersections use the actual generated body/part solids. InsertedFFC is
# allowed to meet its own connector proxy; no other hit is silently excluded.
import itertools
base=[]
for report,folder in [('internals-report.json','internals'),('support/cad-report.json','support/output')]:
 for x in json.loads((R/report).read_text())['parts']:base.append((x['name'],x['bounds_mm'],R/folder/(x['name']+'.step')))
hits=[];own=[]
def allowed(a,b):
 return (a.startswith('H4_FFC') and b in ['ENV_MainPower_J2','ENV_AudioFrontEnd_J101']) or (a.startswith('MATED_') and b=='ENV_'+a[6:]) or (b.startswith('MATED_') and a=='ENV_'+b[6:])
for a in parts:
 sa=cq.importers.importStep(str(O/(a['name']+'.step'))).val();ba=np.array(a['bounds_mm'])
 for n,bounds,path in base:
  bb=np.array(bounds)
  if np.any(np.minimum(ba[1],bb[1])-np.maximum(ba[0],bb[0])<1e-6):continue
  v=sa.intersect(cq.importers.importStep(str(path)).val()).Volume()
  if v>.01:
   hit=dict(a=a['name'],b=n,volume_mm3=v)
   (own if allowed(a['name'],n) else hits).append(hit)
for a,b in itertools.combinations(parts,2):
 ba=np.array(a['bounds_mm']);bb=np.array(b['bounds_mm'])
 if np.any(np.minimum(ba[1],bb[1])-np.maximum(ba[0],bb[0])<1e-6):continue
 v=cq.importers.importStep(str(O/(a['name']+'.step'))).val().intersect(cq.importers.importStep(str(O/(b['name']+'.step'))).val()).Volume()
 if v>.01:(own if allowed(a['name'],b['name']) else hits).append(dict(a=a['name'],b=b['name'],volume_mm3=v))
rep=dict(status='GEOMETRY_CANDIDATE_NO_BUILD_RELEASE',parts=parts,ffc_route=route,intersections=hits,intentional_connector_insertion_proxy_overlaps=own,microphone_surface_source_sha256=hashlib.sha256((R/'skin/evidence/microphone-front-pair-interface.json').read_bytes()).hexdigest(),native_interface_sha256=hashlib.sha256((R.parents[1]/'requirements/h1c-mechanical-interface.json').read_bytes()).hexdigest(),limits=['Mic clip-to-body attachment and elastic insertion unresolved; not a finished load-bearing assembly.','Analog mic wire bundles and speaker leads not yet fully swept.','Source skin wall thickness, actual speaker terminals, full cable tolerance and RF testing remain pending.'])
(R/'harness-report.json').write_text(json.dumps(rep,indent=2),encoding='utf-8');print(json.dumps({'parts':len(parts),'intersections':hits,'own_connector_overlaps':own,'route':{k:v for k,v in route.items() if k!='centres_yz_mm'}}))
