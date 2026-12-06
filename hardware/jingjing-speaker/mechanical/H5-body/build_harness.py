"""H5 true-size FFC, compact microphones, and complete routed bundle allocations.
No supplier-specific bend, acoustic or manufacturing approval is implied.
"""
from pathlib import Path
import cadquery as cq,numpy as np,json,math,hashlib,itertools,sys
from wire_geometry import rounded_wire
from mic_wire_local import mic_tails
BASE=Path(__file__).resolve().parent;H=BASE.parents[1];R=Path(sys.argv[2]).resolve() if len(sys.argv)>2 else BASE;R.mkdir(exist_ok=True,parents=True);O=R/'harness';O.mkdir(exist_ok=True)
I=Path(sys.argv[1]).resolve() if len(sys.argv)>1 else H/'requirements/h1d-mechanical-interface.json'
assert I.exists(),'Need native H1D mechanical interface, do not silently substitute H1C'
E=json.loads(I.read_text(encoding='utf-8-sig'));parts=[];shapes={};routes=[]
main_dz=E['boards']['MainPower']['world_from_board'][2][3]-85;audio_dz=E['boards']['AudioFrontEnd']['world_from_board'][2][3]-104.5
# Fail on changed connector frames rather than silently retaining an old cable route.
for board,ref,xy,angle,frame in [
 ('MainPower','J2',[25,11],0,[[-1,0,0,25],[0,-1,0,25],[0,0,1,85],[0,0,0,1]]),
 ('AudioFrontEnd','J101',[16,19.6],180,[[1,0,0,-16],[0,1,0,-12],[0,0,1,104.5],[0,0,0,1]])]:
 b=E['boards'][board];c=next(c for c in b['components'] if c['ref']==ref)
 frame[2][3]=b['world_from_board'][2][3]
 assert np.max(np.abs(np.array(b['world_from_board'])-frame))<1e-6
 if board=='MainPower':
  assert abs(c['origin_mm'][0]-25)<1e-4 and any(abs(c['origin_mm'][1]-v)<1e-4 for v in [10.5,11]),'Unreviewed Main FFC relocation'
 else:assert np.max(np.abs(np.array(c['origin_mm'])-xy))<1e-4
 assert c['rotation_deg']==angle and c['side']=='A'
def box(a,b,c,p):return cq.Workplane('XY').box(a,b,c).translate(tuple(p)).val()
def zc(x,y,a,b,r):return cq.Workplane('XY',origin=(x,y,a)).circle(r).extrude(b-a).val()
def rigid(s,T):
 T=np.array(T);assert np.max(np.abs(T[:3,:3].T@T[:3,:3]-np.eye(3)))<1e-8 and np.linalg.det(T[:3,:3])>.999999
 return s.moved(cq.Plane(origin=tuple(T[:3,3]),xDir=tuple(T[:3,0]),normal=tuple(T[:3,2])).location)
def add(n,s,kind='polymer',role='physical',color=(.12,.15,.2),note=''):
 s=s.clean();assert s.isValid() and len(s.Solids())==1,(n,len(s.Solids()))
 cq.exporters.export(s,str(O/(n+'.step')));cq.exporters.export(s,str(O/(n+'.stl')),tolerance=.025,angularTolerance=.08)
 b=s.BoundingBox();c=s.Center();parts.append(dict(name=n,kind=kind,role=role,volume_mm3=s.Volume(),com_mm=[c.x,c.y,c.z],bounds_mm=[[b.xmin,b.ymin,b.zmin],[b.xmax,b.ymax,b.zmax]],color=color,note=note));shapes[n]=s
 return s
def wire(n,p,r,d,note):
 s,rep=rounded_wire(p,r,d);add(n,s,'wire_bundle','allocated_harness_envelope',(.20,.24,.28),note);rep['name']=n;routes.append(rep);return s

# Native-interface length, opposite-face custom FFC; mouths checked below.
def mouth_y(board,ref):
 b=E['boards'][board];c=next(c for c in b['components'] if c['ref']==ref);x0,y0,x1,y1=c['body_xy_mm'];T=np.array(b['world_from_board'])
 return max((T@np.array([x,y,0,1]))[1] for x in [x0,x1] for y in [y0,y1])
z0,z1=86.1+main_dz,105.6+audio_dz;A=mouth_y('MainPower','J2')-3.5;B=mouth_y('AudioFrontEnd','J101')-3.5;L=float(E['connector_extras']['FFC']['length_mm']);th=.33;W=10.55;r=5+th/2
vertical=z1-z0-2*r;C=(L-(math.pi*r+vertical)+A+B)/2
p=[(A,z0),(C,z0)];ns=[(0,1),(0,1)]
for t in np.linspace(-math.pi/2,0,49)[1:]:p.append((C+r*math.cos(t),z0+r+r*math.sin(t)));ns.append((-math.cos(t),-math.sin(t)))
p.append((C+r,z1-r));ns.append((-1,0))
for t in np.linspace(0,math.pi/2,49)[1:]:p.append((C+r*math.cos(t),z1-r+r*math.sin(t)));ns.append((-math.cos(t),-math.sin(t)))
p.append((B,z1));ns.append((0,-1));p=np.array(p);ns=np.array(ns)
pl=cq.Plane(origin=(-W/2,0,0),xDir=(0,1,0),normal=(1,0,0))
length_tol=float(E['connector_extras']['FFC']['length_tolerance_mm']);swept=None
for delta in [-length_tol/2,0,length_tol/2]:
 pp=p.copy();pp[1:-1,0]+=delta
 poly=np.vstack([pp+ns*th/2,(pp-ns*th/2)[::-1]])
 ss=cq.Workplane(pl).polyline(poly.tolist()).close().extrude(W).val()
 swept=ss if swept is None else swept.fuse(ss)
add('H5_FFC_20way_fold_envelope',swept,'FFC','allocated_harness_envelope',(.82,.63,.22),f'Custom10.50+/-0.05mm width,0.30+/-0.03 thickness;{L}+/-{length_tol}mm length,opposite end contactfaces. Allocation is union of length extrema and nominal fold, not physical extra thickness.3.5mm insertion/5mm staticbend radius still engineering assumptions,no catalogcable claimed.')
ffc=dict(length_centreline_analytic_mm=L,length_tolerance_mm=length_tol,allocation='Union of minimum, nominal and maximum length at fixed inserted endpoints; adjacent fold bodies overlap for full continuous length interval.',polyline_length_mm=float(np.linalg.norm(np.diff(p,axis=0),axis=1).sum()),max_width_mm=W,max_thickness_mm=th,inside_bend_radius_mm=5,straight_end_lengths_mm=[C-A,C-B],minimum_straight_end_lengths_mm=[C-A-length_tol/2,C-B-length_tol/2],centres_yz_mm=p.tolist(),insertion_depth_assumption_mm=3.5)

P=BASE/'skin/evidence/H5-microphone-interface-tight.json';mic=json.loads(P.read_text());local=json.loads((BASE/'mic-local-report.json').read_text())
for pos in mic['placements']:
 name='MicLeft' if pos['side']=='left' else 'MicRight';sg=-1 if pos['side']=='left' else 1;T=np.array(pos['board_local_to_world']);b=E['boards'][name]
 if b.get('world_from_board') is not None:assert np.max(np.abs(T-np.array(b['world_from_board'])))<1e-8,'NativeH1D mechanical pose mismatch'
 assert b['size']==[6,8] and b['thickness']==1
 def tx(s):return rigid(s,T)
 def pt(v):return (T@np.r_[v,1])[:3]
 pcb=box(6,8,1,(3,4,-.5))
 for x in [1.095,2.365,3.635,4.905]:pcb=pcb.cut(zc(x,1.25,-1.1,.1,.25))
 add('PCB_'+name,tx(pcb),'FR4',color=(.025,.22,.12),note='Actual6x8x1 native board with four0.50mm PTH. Worst outline/thickness in separate local fit audit.')
 for c in b['components']:
  if c.get('dnp') or c.get('non_procured_copper_terminal'):continue
  x0,y0,x1,y1=c['body_xy_mm'];a,z=c['allocated_body_z_mm']
  if z<=a:continue
  add('ENV_'+name+'_'+c['ref'],tx(box(x1-x0,y1-y0,z-a,((x0+x1)/2,(y0+y1)/2,(a+z)/2))),'component_proxy','allocated_component_envelope',note=c['code']+' native envelope')
 for q in local['parts']:
  if q['name'].startswith('CHECK_') and 'solder' not in q['name']:continue
  s=cq.importers.importStep(str(BASE/'mic-local'/(q['name']+'.step'))).val()
  integrated=q['name']=='MIC_front_cradle'
  add('H5_'+name+'_'+q['name'],tx(s),q['kind'],'integrated_shell_construction_feature' if integrated else q['role'],note=q['note']+(' Integrated into H5_torso_front_integrated_clearance; retained as construction/check geometry only, not a separate physical part or extra mass.' if integrated else ''))
 # Conical transition seals only the actual MEMS top, then ID4 tube ends at inner skin seat.
 outer=box(1.95,2.85,.4,(3,5.75,1.45))
 endw=2.9
 outer=outer.fuse(zc(3,5.125,1.55,endw,2))
 inner=zc(3,5.125,1.2,1.65,.7).fuse(zc(3,5.125,1.65,endw+.1,1.6))
 add('H5_'+name+'_sealed_port_boot',tx(outer.cut(inner)),'silicone',color=(.12,.12,.14),note='Analytic stepped siliconeboot:actual1.95x2.85 MEMS topseal;offset1.4mm inlet for.4mm then3.2mm bore/4mmOD,ends atw2.9 true curved-skin seat. Skin carries2mm bore with3.6mm nominal axial throat;total variable airpath5.25mm,not a uniform-tube L/D approval. Silicone compression/acoustics untested.')
 # Four individually swept solder-tail wires; maxOD.7, alternating GND/power andGND/signal pairs.
 target_u=5 if sg<0 else 1
 for k,(s,rr) in enumerate(mic_tails(target_u)):
  nn=f'H5_{name}_solder_tail_{k+1}';add(nn,tx(s),'wire','allocated_harness_envelope',(.25,.25,.28),'B-face AWG30 stranded target,OD.65±.05;PTH solder end deliberately intersects its own solder work envelope.1.2mm centreline hand-formed tail bend allocated, manufacturer limit not confirmed. Routes to either side of lowerM2 rather than crossing its shank.')
  rr['name']=nn;rr['frame']='board_local';rr['world_from_local']=T.tolist();routes.append(rr)
 before=cq.importers.importStep(str(BASE/'mic-local/REF_pre_groove_front_cradle.step')).val()
 relief=None
 for outer,_ in mic_tails(target_u,.9):relief=outer if relief is None else relief.fuse(outer)
 for inner,_ in mic_tails(target_u,.7):relief=relief.cut(inner)
 relief=relief.intersect(before)
 for j,ss in enumerate(relief.Solids(),1):add(f'H5_{name}_bonded_wire_relief_{j}',tx(ss),'silicone',color=(.15,.17,.19),note='Neutral-cure silicone fills0.1mm radial groove gap outsidePCB, bonds insulated B-face wires to cradle crossbar. Exact adhesion/cure/strength and pull test unqualified;formed adhesive,not a separately printed0.1mm part. Overlapping adhesive channels are one physicalsolid,all actual wire bores subtracted.')
 # SH four-way fan transitions from four1mm-spaced contacts to compact circular bundle.
 xp=sg*16.62;normal=(sg,0,0)
 fan=cq.Workplane(cq.Plane(origin=(xp,0,106.2+audio_dz),xDir=(0,1,0),normal=normal)).rect(3.8,.7).workplane(offset=4).circle(.95).loft(combine=True).val()
 add('H5_'+name+'_SH_wire_fan',fan,'wire_bundle','allocated_harness_envelope',note='4mm fanout allocation:four0.7mm wires on1mm centres to1.9mm bundle. Actual twist/crimp and cable bend not qualified.')
 path=[(sg*20.62,0,106.2+audio_dz),(sg*24,0,106.2+audio_dz),(sg*24,-1.5,114),(sg*24,-1.5,133),(sg*21,-1.5,142),(sg*17,-1.5,149),(sg*10,5,168),(sg*10,5,178),pt((target_u,-18,-3)),pt((target_u,-12,-3))]
 wire('H5_'+name+'_four_wire_bundle',path,3,1.9,'Two twisted pairs:pin1GND+2VDD andpin3GND+4MIC_OUT,AWG30 ODmax.7. Entire1.9mm bundle and bends modelled. Clamp/strain relief and full shell service require final checks.')

for m in E['connector_extras']['MIC_SH']['mated_instances']:
 if m['board']!='AudioFrontEnd':continue
 x0,y0,z0,x1,y1,z1=m['mated_body_local_bbox_mm'];s=rigid(box(x1-x0,y1-y0,z1-z0,((x0+x1)/2,(y0+y1)/2,(z0+z1)/2)),E['boards']['AudioFrontEnd']['world_from_board'])
 add('MATED_'+m['board']+'_'+m['ref'],s,'connector_mate_proxy','allocated_mate_envelope',(.75,.73,.63),'SHR-04V-S +SSH-003T-P0.2-H;includes nativeheader.4waymate reference envelope, not vendor tolerance guarantee.')
# PHR2 full mate and speakerBTL pair to real acoustic-cup front feedthrough.
q=E['connector_extras']['MainPower:J3']['mated_allocated_local_bbox_mm'];s=box(q[3]-q[0],q[4]-q[1],q[5]-q[2],((q[0]+q[3])/2,(q[1]+q[4])/2,(q[2]+q[5])/2))
add('MATED_MainPower_J3',rigid(s,E['boards']['MainPower']['world_from_board']),'connector_mate_proxy','allocated_mate_envelope',(.75,.73,.63),'PHR2 mate maxallocated6.4x5.1x8.5;SPH-002T-P0.5S targetAWG28,OD.9±.1 fits official0.8..1.5mm range.')
j3=next(c for c in E['boards']['MainPower']['components'] if c['ref']=='J3');jp=(np.array(E['boards']['MainPower']['world_from_board'])@np.r_[j3['origin_mm'],8.65,1])[:3];jx,jy,jz=jp
fan=cq.Workplane('XY',origin=tuple(jp)).rect(3.2,1.).workplane(offset=4).circle(1.25).loft(combine=True).val()
add('H5_speaker_PH_wire_fan',fan,'wire_bundle','allocated_harness_envelope',note='Two maxOD1.0 wires on2mm PHpitch need3.0mm+ width at exit;3.2x1.0→2.5diam fan allocated over4mm,not falsely squeezed directly into narrowcircle.')
wire('H5_speaker_BTL_pair_to_gland',[(jx,jy,jz+4),(jx,jy,112.5),(jx,12.5,112.5),(24,12.5,112.5),(24,2,116),(26,2,120),(26,2,125),(22.5,2,125)],3.0,2.5,'AWG28 twin maxOD1.0,2.5mm bundle;BTLoutputs neitherground. NewrearPHmate andinitialwire remain behindRF reserve;wire passes overS4fork before turningtowards cupside. Driverterminal onward geometry unknown.')
for i,z in enumerate([124.3,125.7],1):
 wire('H5_speaker_gland_lead_'+str(i),[(22.5,2,z),(18.3,2,z)],1.5,1.0,'Individual maxOD1.0 lead through matching sidegland bore. Seal compression/airtightness and actual driverterminal continuation require prototype.')

base=[];base_inputs=[]
for rp,folder in [('internals-report.json','internals'),('support/cad-report.json','support/output')]:
 source_root=BASE if rp.startswith('support') else R
 base_inputs.append(dict(report=rp,sha256=hashlib.sha256((source_root/rp).read_bytes()).hexdigest()))
 for q in json.loads((source_root/rp).read_text())['parts']:
  ss=cq.importers.importStep(str(source_root/folder/(q['name']+'.step'))).val();base.append((q['name'],np.array(q['bounds_mm']),ss))
hits=[];own=[]
def intended(a,b):
 if a.startswith('MATED_') and b=='ENV_'+a[6:]:return 'mate includes ownheader envelope'
 if b.startswith('MATED_') and a=='ENV_'+b[6:]:return 'mate includes ownheader envelope'
 if a.startswith('H5_FFC') and b in ['ENV_MainPower_J2','ENV_AudioFrontEnd_J101']:return 'insertedFFC inside ownconnector proxy'
 if 'solder_tail_' in a and 'CHECK_solder_B_' in b and a.split('_solder_tail_')[0]==b.split('_CHECK_solder_B_')[0] and a[-1]==b[-1]:return 'wire in its own solder end allocation'
 if 'solder_tail_' in b and 'CHECK_solder_B_' in a:return intended(b,a)
 if ('speaker_BTL_pair' in a and 'speaker_gland_lead_' in b) or ('speaker_BTL_pair' in b and 'speaker_gland_lead_' in a):return 'bundle-to-separated-leads transition'
 return None
for a in parts:
 for n,bb,ss in base:
  ba=np.array(a['bounds_mm'])
  if np.any(np.minimum(ba[1],bb[1])-np.maximum(ba[0],bb[0])<1e-6):continue
  v=shapes[a['name']].intersect(ss).Volume()
  if v>.01:
   why=intended(a['name'],n);(own if why else hits).append(dict(a=a['name'],b=n,volume_mm3=v,reason=why))
for a,b in itertools.combinations(parts,2):
 ba=np.array(a['bounds_mm']);bb=np.array(b['bounds_mm'])
 if np.any(np.minimum(ba[1],bb[1])-np.maximum(ba[0],bb[0])<1e-6):continue
 v=shapes[a['name']].intersect(shapes[b['name']]).Volume()
 if v>.01:
  why=intended(a['name'],b['name']);(own if why else hits).append(dict(a=a['name'],b=b['name'],volume_mm3=v,reason=why))
rep=dict(status='H5_HARNESS_CANDIDATE_NO_BUILD_RELEASE',parts=parts,ffc_route=ffc,wire_routes=routes,intersections=hits,intentional_contacts=own,base_report_inputs=base_inputs,native_interface_sha256=hashlib.sha256(I.read_bytes()).hexdigest(),mic_interface_sha256=hashlib.sha256(P.read_bytes()).hexdigest(),limits=['Actual source closed shells and strain relief checked separately.','Wire insulation/cable/minbend/manufacturingSKU and FFCinsertion are allocated, not purchased/qualified.','Driver terminal onward route missing because terminal geometry is unavailable.','Mic seal compression/pad preload and full physical noise response unqualified.'])
(R/'harness-report.json').write_text(json.dumps(rep,indent=2),encoding='utf8');print(json.dumps({'parts':len(parts),'hits':hits,'intentional':own}))

