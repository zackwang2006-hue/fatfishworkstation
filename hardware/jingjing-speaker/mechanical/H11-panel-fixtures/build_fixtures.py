"""H11 room-temperature fixture candidates. No edits to frozen CAM/native inputs.
Run from any cwd using the project's existing CAD Python. All lengths are mm.
"""
import sys
sys.dont_write_bytecode = True
from pathlib import Path
import hashlib, json, re, math, argparse
import cadquery as cq
import numpy as np
import trimesh
from shapely.geometry import Polygon, box as box2, Point, LineString
from shapely.ops import unary_union
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.patches import Polygon as PlotPoly, Rectangle

ROOT=Path(__file__).resolve().parent
PROJ=ROOT.parent.parent
VERIFY=PROJ/'verification/h11/manufacturing'
sha=lambda p:hashlib.sha256(Path(p).read_bytes()).hexdigest()
def record(p):
 p=Path(p);return {'path':p.relative_to(PROJ).as_posix(),'sha256':sha(p),'bytes':p.stat().st_size}
def write(p,data):
 p.parent.mkdir(parents=True,exist_ok=True);p.write_text(json.dumps(data,indent=2,ensure_ascii=False),encoding='utf-8')
def box3(b):
 x0,y0,z0,x1,y1,z1=b
 return cq.Workplane('XY').box(x1-x0,y1-y0,z1-z0).translate(((x0+x1)/2,(y0+y1)/2,(z0+z1)/2)).val()
def prism(poly,z0,z1):
 s=cq.Workplane('XY').polyline(list(poly.exterior.coords)[:-1]).close().extrude(z1-z0).translate((0,0,z0)).val()
 for h in poly.interiors:
  s=s.cut(cq.Workplane('XY').polyline(list(h.coords)[:-1]).close().extrude(z1-z0+2).translate((0,0,z0-1)).val())
 return s
def cyl(x,y,r,z0,z1):return cq.Workplane('XY').center(x,y).circle(r).extrude(z1-z0).translate((0,0,z0)).val()
def shape_bbox(s):
 b=s.BoundingBox();return [b.xmin,b.ymin,b.zmin,b.xmax,b.ymax,b.zmax]
def outline_from_gko(path):
 rings=[];cur=[]
 for line in path.read_text().splitlines():
  m=re.fullmatch(r'G01X(-?\d+)Y(-?\d+)D0([12])\*',line)
  if not m:continue
  x,y=int(m[1])/1e5,int(m[2])/1e5
  if m[3]=='2':
   if cur:rings.append(cur)
   cur=[(x,y)]
  else:cur.append((x,y))
 if cur:rings.append(cur)
 p=Polygon(rings[0])
 for ring in rings[1:]:p=p.difference(Polygon(ring))
 assert p.is_valid and p.geom_type=='Polygon'
 return p
def box_overlap(a,b):
 return max(0,min(a[3],b[3])-max(a[0],b[0]))*max(0,min(a[4],b[4])-max(a[1],b[1]))*max(0,min(a[5],b[5])-max(a[2],b[2]))
def flip_box(b,W,t):return [W-b[3],b[1],-t-b[5],W-b[0],b[4],-t-b[2]]
def solid_record(s,path):
 cq.exporters.export(s,str(path));cq.exporters.export(s,str(path.with_suffix('.stl')),tolerance=.02,angularTolerance=.1)
 back=cq.importers.importStep(str(path)).val()
 mesh=trimesh.load_mesh(path.with_suffix('.stl'),process=True)
 return {'step':record(path),'stl':record(path.with_suffix('.stl')),'valid_STEP':back.isValid(),'solid_count':len(back.Solids()),'volume_mm3':back.Volume(),'bounds_mm':shape_bbox(back),'STL_is_volume':bool(mesh.is_volume)}

def build(panel,orientation,out):
 src=PROJ/f'verification/h10/manufacturing/panels/{panel}'
 reportpath=src/'review/panel-validation.json';data=json.loads(reportpath.read_text())
 interfacepath=PROJ/'requirements/h1g-mechanical-interface.json';interface=json.loads(interfacepath.read_text())
 p=data['plan'];W,H=p['size'];t=p['thickness'];flipped=orientation=='B-up'
 gko=src/'fabrication/Gerber_BoardOutlineLayer.GKO';material=outline_from_gko(gko)
 if flipped:
  from shapely.affinity import scale
  material=scale(material,xfact=-1,yfact=1,origin=(W/2,0))
 parts=[];contacts=[];component_boxes=[];virtual_keepouts=[];holes=[]
 def add(name,s,role='fixture',note=''):
  parts.append({'name':name,'shape':s,'role':role,'note':note})
 def addbox(name,b,role='fixture',note=''):add(name,box3(b),role,note)
 # A common low base leaves all bottom components and the RF envelope above it.
 base=box3([-12,-12,-22,W+12,H+12,-18])
 for x,y in [(-6,-6),(W+6,-6),(-6,H+6),(W+6,H+6)]:
  base=base.cut(cyl(x,y,2.75,-23,-17))
 # Two real clearance bores for removable top-comb M3 fasteners, outside PCB.
 for x in [W*.2,W*.8]:base=base.cut(cyl(x,-5,1.7,-23,-17))
 add('baseplate',base,note='Room-temperature machined stock; ESD-safe grade and stiffness unqualified. Not a reflow pallet.')
 # Support only outer rail; corners/fiducials remain visible.
 for i,b in enumerate([[1,8,-18,4,H-8,-t],[W-4,8,-18,W-1,H-8,-t],[10,1,-18,W-10,5.5,-t]]):addbox(f'rail_support_{i}',b)
 toolholes=data['tooling_NPTH_xy_mm'];toolholes=[(W-x if flipped else x,y) for x,y in toolholes]
 for i,(x,y) in enumerate(toolholes):
  if i>1:continue
  add(f'locating_post_{i}',cyl(x,y,2.5,-18,-t).cut(cyl(x,y,.95,-t-3,-t+.1)))
  pin=cyl(x,y,.925,-t-.5,.4)
  if i==1:pin=pin.intersect(box3([x-.7,y-1,-t-1,x+.7,y+1,1]))
  add(f'locating_pin_{i}',pin,'locator','Nominal 1.85 mm round / 1.4 x 1.85 relieved pin in H10 2 mm tooling hole. Actual fits require metrology.')
 for x in [W*.2,W*.8]:
  post=box3([x-3,-8,-18,x+3,-2,2.5]).cut(cyl(x,-5,1.25,-19,4))
  add('comb_post_'+str(x),post)
  shim=box3([x-3,-8,2.5,x+3,-2,3]).cut(cyl(x,-5,1.7,2,4))
  add('measured_thickness_shim_'+str(x),shim,'setup_shim','Nominal0.5mm. Select 0.5+(actual PCB thickness-nominal thickness), plus measured contact-height correction. Force/warpage must not be corrected by extra torque.')
  bolt=cyl(x,-5,1.5,-21,5).fuse(cyl(x,-5,3,5,7))
  add('comb_M3_reference_'+str(x),bolt,'hardware','Non-threaded allocated fastener; actual thread, washer, preload and torque pending.')
 comb=box3([W*.2-3,-8,3,W*.8+3,-2,5])
 for x in [W*.2,W*.8]:comb=comb.cut(cyl(x,-5,1.7,2,6))
 for x in [W*.2,W*.8]:
  comb=comb.fuse(box3([x-2,-3,3,x+2,5,5])).fuse(box3([x-2,1.5,0,x+2,5,3]))
  contacts.append({'board':'panel_frame','patch_panel_xy_mm':[x-2,1.5,x+2,5], 'upper_plane_z_mm':0,'lower_plane_z_mm':-t,'area_mm2':14,'paired_support':True})
 # Preserve mounted-device occupied XY, not just nominal package bodies.
 population={'registered':0,'dnp':[],'copper_only':[],'physical':0}
 rf=None
 for board,(ox,oy) in p['instances']:
  b=interface['boards'][board];population['registered']+=len(b['components'])
  for c in b['components']:
   if c.get('dnp'):population['dnp'].append(board+':'+c['ref']);continue
   if c.get('non_procured_copper_terminal') or c['ref'].startswith('TP'):
    population['copper_only'].append(board+':'+c['ref']);continue
   xy=c['occupied_xy_mm'];zz=c['allocated_body_z_mm']
   bb=[ox+xy[0],oy+xy[1],zz[0],ox+xy[2],oy+xy[3],zz[1]]
   if flipped:bb=flip_box(bb,W,t)
   component_boxes.append({'ref':board+':'+c['ref'],'bbox_mm':bb,'side_native':c['side'],'height_type':'allocated envelope; unknown manufacturer tolerances remain explicit in H1G'})
   population['physical']+=1
  # Pads are not bodies. Their occupied bounds are nevertheless excluded from contact.
  if board=='MainPower':
   specs=[(1.35,8.5,2.35,11.5),(1.35,14.5,2.35,17.5),(47.65,8.5,48.65,11.5),(47.65,14.5,48.65,17.5)]
   fingerxs=[1.85,48.15];fingerwidth=1.;fingerend=17.5;barz=3
   rf=[ox+1,oy+19,-15,ox+49,oy+55,15]
   if flipped:rf=flip_box(rf,W,t)
   virtual_keepouts.append({'name':'antenna_no_added_fixture','bbox_mm':rf})
  elif board=='AudioFrontEnd':
   specs=[(1.4,4.8,2.6,7.8),(1.4,16.3,2.6,19.3),(29.4,4.8,30.6,7.8),(29.4,16.3,30.6,19.3)]
   fingerxs=[2.,30.];fingerwidth=1.2;fingerend=19.3;barz=3.6
  else:
   specs=[(1.3,2.2,4.7,3.7)];fingerxs=[3];fingerwidth=2.;fingerend=3.7;barz=3
  for j,(x0,y0,x1,y1) in enumerate(specs):
   patch=[ox+x0,oy+y0,ox+x1,oy+y1]
   if flipped:patch=[W-patch[2],patch[1],W-patch[0],patch[3]]
   px0,py0,px1,py1=patch
   addbox(f'{board}_lower_contact_{j}',[px0,py0,-18,px1,py1,-t],note='Replaceable insulating top surface, matched to upper foot; shim-adjust actual thickness, do not force warped board flat.')
   addbox(f'{board}_support_root_{j}',[px0-1,py0-.5,-18,px1+1,py1+.5,-6],note='Stiffening root below component zone; no proof of fixture deflection/preload.')
   comb=comb.fuse(box3([px0,py0,0,px1,py1,barz+2]))
   contacts.append({'board':board,'patch_panel_xy_mm':patch,'upper_plane_z_mm':0,'lower_plane_z_mm':-t,'area_mm2':(px1-px0)*(py1-py0),'paired_support':True})
  for fx in fingerxs:
   x=ox+fx
   if flipped:x=W-x
   # The narrow fingers join the front crossbar via a broad root below the board edge.
   comb=comb.fuse(box3([x-fingerwidth/2,-4,barz,x+fingerwidth/2,oy+fingerend,barz+2]))
   comb=comb.fuse(box3([min(x,W*.2),-4,3,max(x,W*.8),-2,barz+2]))
  if board.startswith('Mic'):
   # No-contact gross-chip hood: a 0.15 mm labyrinth gap remains, so this is NOT a sealed acoustic-port plug.
   hood=box3([ox+1.5,oy+3.7,1.65,ox+4.5,oy+7.7,2.25])
   for rect in [(1.5,3.7,1.75,7.7),(4.25,3.7,4.5,7.7),(1.5,7.45,4.5,7.7)]:
    x0,y0,x1,y1=rect;hood=hood.fuse(box3([ox+x0,oy+y0,.15,ox+x1,oy+y1,1.65]))
   hood=hood.fuse(box3([ox+1.5,oy+3.5,1.65,ox+4.5,oy+3.9,3.5]))
   if flipped:
    hood=hood.rotate((W/2,0,-t/2),(W/2,1,-t/2),180)
    # Attached to lower contact support, never the microphone body.
    add(f'{board}_port_chip_hood',hood,note='No-contact nonsealed shield only; particle/flow/adhesive compatibility with ZTS6216 unknown.')
   else:comb=comb.fuse(hood)
  # H10 port/connector external mates are deliberately disconnected in the fixture.
  if board.startswith('Mic'):
   for c in b['components']:
    if c.get('non_procured_copper_terminal'):
     xy=c['occupied_xy_mm'];k=[ox+xy[0],oy+xy[1],-3.5,ox+xy[2],oy+xy[3],2]
     if flipped:k=flip_box(k,W,t)
     virtual_keepouts.append({'name':board+':unsoldered_wire_pad_no_contact','bbox_mm':k})
  # Two orthogonal bare-edge registration stops. 0.05 mm nominal lateral gap;
  # the top/bottom matched clamps, not the tabs, retain each released board.
  bw=b['size'][0] if isinstance(b['size'],list) else None
  front=[ox+bw/2-1,oy-.5,-18,ox+bw/2+1,oy-.05,0]
  side_y=(4.8,6.5) if board=='MainPower' else ((10,12) if board=='AudioFrontEnd' else (.1,1.2))
  side=[ox-.5,oy+side_y[0],-18,ox-.05,oy+side_y[1],0]
  if flipped:
   # XY mirror only: support stays below the current orientation's board.
   front=[W-front[3],front[1],front[2],W-front[0],front[4],front[5]]
   side=[W-side[3],side[1],side[2],W-side[0],side[4],side[5]]
  addbox(board+'_front_edge_stop',front)
  addbox(board+'_side_edge_stop',side)
 add('removable_upper_comb',comb.clean(),note='Explicit allocated comb; stiffness/preload is not qualified. Lift fully before loading/flipping.')
 # Export a real monolithic lower nest instead of disconnected blocks merely
 # touching the base. Locator pins and the removable comb remain separate parts.
 lower=[q for q in parts if q['role']=='fixture' and q['name']!='removable_upper_comb']
 nest=lower[0]['shape']
 for q in lower[1:]:nest=nest.fuse(q['shape'])
 nest=nest.clean();assert nest.isValid() and len(nest.Solids())==1
 parts=[q for q in parts if q not in lower]
 add('monolithic_lower_nest',nest,note='All support roots, edge stops, frame rails and comb mounts are connected to the base; machining/material/ESD grade pending.')
 panelshape=prism(material,-t,0)
 for x,y in toolholes:panelshape=panelshape.cut(cyl(x,y,1,-t-1,1))
 add('H10_panel_reference',panelshape,'reference','Exact H10 GKO and three tooling holes; component PTH/NPTH holes omitted from laminate solid except tooling. Not new fabrication CAM.')
 add('assembled_component_clearance_envelopes',cq.Compound.makeCompound([box3(c['bbox_mm']) for c in component_boxes]),'reference','Conservative occupied XY with allocated Z; not vendor component STEP.')
 # Exact continuous sweep of straight paths, with shaft/extraction/collet volumes.
 tool_sweeps=[]
 for i,tab in enumerate(data['tabs']):
  pts=tab['nominal_cut_centerline_panel_mm']
  if flipped:pts=[[W-x,y] for x,y in pts]
  shaft_z=-t-.6+4.5
  partspec=[('cutting_bit',.5,-t-.6,shaft_z),('shaft',1.5875,shaft_z,25),('extraction_allocation',4,8,18),('collet_allocation',6,25,45)]
  for label,r,z0,z1 in partspec:
   poly=LineString(pts).buffer(r,quad_segs=24)
   s=prism(poly,z0,z1)
   tool_sweeps.append({'name':f'tab{i}_{label}','shape':s,'poly':poly,'z0':z0,'z1':z1,'kind':label,'tab_index':i,'points':pts,'radius':r})
 # Record volume collisions. Fast bounding boxes never stand in for final OCC common-volume tests.
 checks=[];fail=[]
 fixtureparts=[q for q in parts if q['role'] not in ('reference','hardware')]
 for q in fixtureparts:
  bb=shape_bbox(q['shape'])
  for c in component_boxes:
   if box_overlap(bb,c['bbox_mm'])<=1e-8:continue
   vol=q['shape'].intersect(box3(c['bbox_mm'])).Volume()
   row={'kind':'fixture_component','fixture':q['name'],'component':c['ref'],'overlap_mm3':vol,'pass':vol<1e-7};checks.append(row)
   if not row['pass']:fail.append(row)
  for k in virtual_keepouts:
   if box_overlap(bb,k['bbox_mm'])<=1e-8:continue
   vol=q['shape'].intersect(box3(k['bbox_mm'])).Volume()
   row={'kind':'fixture_keepout','fixture':q['name'],'keepout':k['name'],'overlap_mm3':vol,'pass':vol<1e-7};checks.append(row)
   if not row['pass']:fail.append(row)
 for tool in tool_sweeps:
  for c in component_boxes:
   b=c['bbox_mm'];zz=max(0,min(tool['z1'],b[5])-max(tool['z0'],b[2]))
   vol=tool['poly'].intersection(box2(b[0],b[1],b[3],b[4])).area*zz
   if vol>1e-9:
    row={'kind':'tool_component','tool':tool['name'],'component':c['ref'],'overlap_mm3':vol,'pass':False};checks.append(row);fail.append(row)
  for q in parts:
   if q['role']=='reference':continue
   if box_overlap(shape_bbox(tool['shape']),shape_bbox(q['shape']))<=1e-8:continue
   vol=tool['shape'].intersect(q['shape']).Volume()
   row={'kind':'tool_fixture','tool':tool['name'],'fixture':q['name'],'overlap_mm3':vol,'pass':vol<1e-7};checks.append(row)
   if not row['pass']:fail.append(row)
 # Actual patch exclusion against BOTH side occupied XY, including non-populated wire pads / DNP lands.
 contactchecks=[]
 for cp in contacts:
  board=cp['board']
  patch=box2(*cp['patch_panel_xy_mm'])
  if board=='panel_frame':
   outside=patch.difference(material).area
   contactchecks.append({'board':board,'patch':cp['patch_panel_xy_mm'],'outside_laminate_mm2':outside,'pass':outside<1e-8});continue
  ox,oy=next(off for n,off in p['instances'] if n==board)
  for c in interface['boards'][board]['components']:
   xy=c['occupied_xy_mm'];r=[ox+xy[0],oy+xy[1],ox+xy[2],oy+xy[3]]
   if flipped:r=[W-r[2],r[1],W-r[0],r[3]]
   ar=patch.intersection(box2(*r)).area
   if ar>1e-9:contactchecks.append({'board':board,'component':c['ref'],'overlap_mm2':ar,'pass':False})
  outside=patch.difference(material).area
  contactchecks.append({'board':board,'patch':cp['patch_panel_xy_mm'],'outside_laminate_mm2':outside,'pass':outside<1e-8})
 fail.extend(c for c in contactchecks if not c['pass'])
 out.mkdir(parents=True,exist_ok=True)
 exports=[]
 for q in parts:
  path=out/(q['name']+'.step');r=solid_record(q['shape'],path);r.update({k:q[k] for k in ('name','role','note')});exports.append(r)
 sweepshape=cq.Compound.makeCompound([q['shape'] for q in tool_sweeps]);exports.append(dict(name='continuous_tool_sweeps',role='check_only',**solid_record(sweepshape,out/'continuous_tool_sweeps.step')))
 assembly=cq.Assembly()
 for q in parts:
  color=(.25,.55,.7,.6) if q['role']=='reference' else (.55,.57,.61,1)
  assembly.add(q['shape'],name=q['name'],color=cq.Color(*color))
 assembly.save(str(out/'fixture-assembly.step'))
 # Review drawings: XY plus exact component/fixture XZ sections at every cut midpoint.
 fig,ax=plt.subplots(figsize=(11,9))
 ax.add_patch(PlotPoly(np.asarray(material.exterior.coords),fc='#dedccf',ec='black'))
 for h in material.interiors:ax.add_patch(PlotPoly(np.asarray(h.coords),fc='white',ec='black'))
 for c in component_boxes:
  b=c['bbox_mm'];ax.add_patch(Rectangle((b[0],b[1]),b[3]-b[0],b[4]-b[1],fc='#4084b580' if b[2]>=0 else '#e89a4c80',ec='none'))
 for c in contacts:
  x0,y0,x1,y1=c['patch_panel_xy_mm'];ax.add_patch(Rectangle((x0,y0),x1-x0,y1-y0,fc='#00ad60'))
 for tool in tool_sweeps:
  if tool['kind']=='cutting_bit':ax.plot(*np.asarray(tool['points']).T,c='red',lw=2)
 for x,y in toolholes:ax.add_patch(plt.Circle((x,y),1,fc='white',ec='purple'))
 if rf:ax.add_patch(Rectangle((rf[0],rf[1]),rf[3]-rf[0],rf[4]-rf[1],fill=False,ec='magenta',ls='--'))
 ax.set(xlim=(-8,W+8),ylim=(-12,max(H+8,rf[4]+2 if rf else 0)),aspect='equal',xlabel='Panel fixture X mm',ylabel='Y mm',title=f'{panel} {orientation}: occupied XY, paired contact (green), cutter (red)\nENGINEERING ALLOCATION / NOT MACHINE PROGRAM OR STRESS APPROVAL')
 fig.savefig(out/'plan.png',dpi=160);fig.savefig(out/'plan.svg');plt.close(fig)
 ys=sorted(set(round(sum(pt[1] for pt in z['nominal_cut_centerline_panel_mm'])/2,3) for z in data['tabs']))
 if panel.startswith('Mic'):ys=sorted(set(ys+[round((c['patch_panel_xy_mm'][1]+c['patch_panel_xy_mm'][3])/2,3) for c in contacts if c['board']!='panel_frame']))
 fig,axes=plt.subplots(len(ys),1,figsize=(12,4*len(ys)),squeeze=False)
 for ax,y in zip(axes[:,0],ys):
  for q in parts:
   if q['name']=='assembled_component_clearance_envelopes':continue
   # CAD section projected from shape intersection with a 0.01 mm slab, not enclosing bbox.
   cross=q['shape'].intersect(box3([-10,y-.005,-24,W+10,y+.005,46]))
   for solid in cross.Solids():
    bb=shape_bbox(solid);ax.add_patch(Rectangle((bb[0],bb[2]),bb[3]-bb[0],bb[5]-bb[2],fc='#bbbbbb',ec='#555',alpha=.7))
  for c in component_boxes:
   b=c['bbox_mm']
   if b[1]<=y<=b[4]:ax.add_patch(Rectangle((b[0],b[2]),b[3]-b[0],b[5]-b[2],fc='#4781b2',alpha=.8))
  for tool in tool_sweeps:
   if min(z[1] for z in tool['points'])<=y<=max(z[1] for z in tool['points']):
    x=tool['points'][0][0];ax.add_patch(Rectangle((x-tool['radius'],tool['z0']),2*tool['radius'],tool['z1']-tool['z0'],fc='red',alpha=.16))
  ax.set(xlim=(-8,W+8),ylim=(-24,46),aspect='equal',xlabel='X mm',ylabel='Z mm',title=f'CAD slab section Y={y} mm; tool includes allocated shaft/extractor/collet')
 fig.tight_layout();fig.savefig(out/'sections.png',dpi=160);plt.close(fig)
 result={'status':'GEOMETRY_CANDIDATE_NOT_PROCESS_QUALIFIED','panel':panel,'orientation':orientation,'source_bindings':[record(reportpath),record(gko),record(interfacepath)],'panel_size_mm':[W,H,t],'population':population,'component_envelopes':component_boxes,'contacts':contacts,'keepouts':virtual_keepouts,'checks':checks,'contact_checks':contactchecks,'failures':fail,'geometry_checks_pass':not fail,'exports':exports,'tool_allocation':{'cutter_diameter_mm':1,'cutter_z_mm':[-t-.6,-t-.6+4.5],'flute_length_mm':4.5,'shaft_diameter_mm':3.175,'shaft_z_mm':[-t-.6+4.5,25],'coaxial_extractor_outer_diameter_mm':8,'extractor_z_mm':[8,18],'collet_diameter_mm':12,'collet_z_mm':[25,45],'dimensional_reference':'UNION TOOL RCM FT 1.0 X 4.5, product code 1555100, total length38.1mm, shank3.175; official shop snapshot shows stock x, not procurement availability. Cutter tolerance/transition/chucking/extractor unapproved.','selected_tool_purchase':None,'spindle_feed_runout_vacuum':None,'continuous_sweep':True,'nominal_cut_paths':[{'tab':q['tab_index'],'points_mm':q['points']} for q in tool_sweeps if q['kind']=='cutting_bit']},'flip_contract':{'operation':'Physical 180 degree rotation about Y through (W/2,0,-t/2), after unclamping and removing tooling pins. Do not flip the clamped fixture.','point_map':['W-x','y','-t-z'],'CPL_rewrite':False,'A_up':'depanel candidate','B_up':'clamped visual/second-side geometry review only; not approved reflow/printing carrier'},'limitations':['Contact force, flatness, dynamic deflection and MLCC strain untested.','Nonsealed no-contact microphone shield is not validated against fine particles.','Thread/spring/shim details, machining tolerance and actual router assembly not selected.','Panel frame contact supports are not proof of stencil/reflow/placement carrier qualification.','All external USB/FFC/PH/SH mates and microphone wires absent while depaneling.','DNP lands and copper test points remain excluded from contact despite zero body height.','No machine coordinates, pick-up center, zero angle or clamp preload approved.']}
 write(out/'fixture-report.json',result)
 return {'panel':panel,'orientation':orientation,'path':record(out/'fixture-report.json'),'failures':fail,'geometry_checks_pass':not fail}

if __name__=='__main__':
 ap=argparse.ArgumentParser();ap.add_argument('--run',default='trial01');ap.add_argument('--panel',action='append');ap.add_argument('--orientation',action='append');a=ap.parse_args()
 panels=a.panel or ['Main-90x85','Audio-75x75','MicPair-90x75'];orientations=a.orientation or ['A-up','B-up']
 output=ROOT/'runs'/a.run;assert not output.exists(),'Never overwrite a run; choose a new --run.'
 results=[]
 for p in panels:
  for o in orientations:
   print('BUILD',p,o,flush=True);r=build(p,o,output/p/o);results.append(r);print('RESULT',p,o,'failures',len(r['failures']),flush=True)
 write(output/'summary.json',{'results':results,'all_geometry_pass':all(x['geometry_checks_pass'] for x in results),'not_process_approval':True})
 print(json.dumps(results,ensure_ascii=False),flush=True)
