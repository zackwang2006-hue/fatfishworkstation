"""Editable support concept. No UI, no fabrication/strength approval."""
from pathlib import Path
import cadquery as cq, json, hashlib
ROOT=Path(__file__).resolve().parent; OUT=ROOT/'output'; OUT.mkdir(exist_ok=True)
P=json.loads((ROOT/'parameters.json').read_text(encoding='utf-8'))
parts=[]
def box(x,y,z,c): return cq.Workplane('XY').box(x,y,z).translate(c).val()
def rr(w,d,h,z,cy,r):
    return cq.Workplane('XY').box(w,d,h).edges('|Z').fillet(r).translate((0,cy,z+h/2)).val()
def cyl(x,y,z,r,h):return cq.Workplane('XY',origin=(x,y,z)).circle(r).extrude(h).val()
def yhole(x,y,z,r,length):return cq.Workplane(cq.Plane(origin=(x,y,z),xDir=(1,0,0),normal=(0,1,0))).circle(r).extrude(length).val()
def add(name,shape,kind,rho,color,note):
    shape=shape.clean(); assert shape.isValid() and len(shape.Solids())==1,name
    v=shape.Volume();c=shape.Center();bb=shape.BoundingBox()
    path=OUT/(name+'.step');cq.exporters.export(shape,str(path));cq.exporters.export(shape,str(OUT/(name+'.stl')),tolerance=.08,angularTolerance=.1)
    reread=cq.importers.importStep(str(path)).val();assert reread.isValid() and len(reread.Solids())==1
    assert abs(reread.Volume()-v)<max(.001,v*1e-7)
    parts.append({'name':name,'shape':shape,'kind':kind,'density_g_cm3':rho,'volume_mm3':v,'mass_g_estimate':v*rho/1000,'centroid_mm':[c.x,c.y,c.z],'bounds_mm':[[bb.xmin,bb.ymin,bb.zmin],[bb.xmax,bb.ymax,bb.zmax]],'color':color,'note':note})
    return shape

b=P['base']; pads=P['pads']['centers_xy'];rho=P['densities_assumed_g_cm3']
cover_fix=[(-58,10),(58,10),(0,-43),(0,63)]
upper=rr(b['width'],b['depth'],8,-8,b['center_y'],b['corner_radius'])
upper=upper.cut(rr(b['width']-10,b['depth']-10,6,-8,b['center_y'],8))
for x,y in pads:
    upper=upper.fuse(cyl(x,y,-8,4.5,6))
    pocket=cq.Workplane('XY',origin=(x,y,-8.1)).polygon(6,5.7/(3**.5/2)).extrude(4.1).val()
    upper=upper.cut(pocket).cut(cyl(x,y,-8.2,1.7,6.7))
for x,y in cover_fix:
    upper=upper.fuse(cyl(x,y,-8,3.4,6)).cut(cyl(x,y,-8.1,1.05,6.5))
# The rear foot block clamps onto the steel ballast through an opening.
upper=upper.cut(box(22,34,10,(0,29,-3)))
add('01_base_upper_shell',upper,'polymer_shell',rho['polymer'],[.07,.20,.42],'Four captive-nut pockets for levelling feet plus four separate M2.5 bottom-cover pilot posts; cover retention does not depend on levelling preload. Actual fasteners and tolerances need DFM.')
cover=rr(b['width'],b['depth'],2,-10,b['center_y'],b['corner_radius'])
for x,y in pads:cover=cover.cut(cyl(x,y,-10.1,1.8,3))
for x,y in cover_fix:cover=cover.cut(cyl(x,y,-10.1,1.4,3))
for x in [-48,48]:
    for y in [-25,45]:cover=cover.fuse(box(8,8,.8,(x,y,-7.6)))
# Four local low clearances for the foot-clamp screw heads, not hidden interference.
root_holes=[(-5,20),(5,20),(-5,32),(5,32)]
for x,y in root_holes:cover=cover.cut(cyl(x,y,-10.1,3.2,3.1))
add('02_base_bottom_cover',cover,'polymer_cover',rho['polymer'],[.08,.14,.24],'Four ballast ledges and four separate M2.5 retention holes; screw heads must remain above ground and actual thread strength is unverified.')
q=P['ballast']; ballast=rr(q['width'],q['depth'],q['thickness'],q['bottom_z'],q['center_y'],4)
for x,y in root_holes:ballast=ballast.cut(cyl(x,y,-8,1.7,5))
add('03_steel_ballast_plate',ballast,'steel_plate',q['density_g_cm3'],[.55,.58,.62],'Approx229g steel plate. Four M3 clearance holes; nominal304 property assumption only.')
# Machined angle block: vertical strap is separately removable, not a fictitious bent print.
angle=box(20,30,4,(0,29,-2)).fuse(box(20,4,26,(0,40,9)))
for x,y in root_holes:angle=angle.cut(cyl(x,y,-5,1.25,6))
for z in [7,18]:angle=angle.cut(yhole(0,37,z,1.25,7))
add('04_rear_angle_mount',angle,'aluminium_reference',rho['aluminium'],[.40,.44,.50],'M3 pilot/tap concept: two spine fasteners and four ballast fasteners. Threads and torque unmodelled.')
s=P['spine']; spine=box(s['width'],s['thickness'],s['top_z']-s['bottom_z'],(0,s['front_y']+s['thickness']/2,(s['top_z']+s['bottom_z'])/2))
for z in [7,18,*s['character_mount_z']]:spine=spine.cut(yhole(0,41,z,1.7,6))
add('05_rear_steel_spine',spine,'steel_spine',s['density_g_cm3'],[.07,.14,.25],'16x3mm rear spine; two upper M3 positions are proposed internal-frame interfaces, not skin attachments.')
for i,(x,y) in enumerate(pads,1):
    add(f'06_foot_pad_{i}',cyl(x,y,-13,5,2),'rubber_pad',rho['rubber'],[.12,.13,.14],'Nominal ground contact after levelling. Material/friction/compression and four-pad loading must be tested.')
    level=cyl(x,y,-11,4,1).fuse(cyl(x,y,-10,1.5,8))
    add(f'08_levelling_stud_{i}',level,'steel_levelling_reference',7.9,[.55,.58,.62],'M3 stud reference, thread represented by cylinder; nominal +/-0.5mm adjustment. Actual SKU not frozen.')
    nut=cq.Workplane('XY',origin=(x,y,-6.5)).polygon(6,5.5/(3**.5/2)).extrude(2.4).val().cut(cyl(x,y,-6.6,1.6,2.6))
    add(f'09_captive_nut_{i}',nut,'steel_nut_reference',7.9,[.55,.58,.62],'Nominal M3 nut reference; actual standard/SKU, thread and tolerances require verification.')
# A small low cable tie bridge keeps the USB cable force close to the base.
bridge=box(14,5,5,(23,52,2.5)).cut(box(8,7,2.4,(23,52,2.4)))
add('07_low_cable_tie_bridge',bridge,'polymer_cable_guide',rho['polymer'],[.07,.20,.42],'Cable tie loop concept. Mechanical attachment to top shell and tie SKU remain to be detailed.')
assembly=cq.Assembly(name='S2_detachable_rear_support_CONCEPT')
for p in parts:assembly.add(p['shape'],name=p['name'],color=cq.Color(*p['color']))
assembly.save(str(OUT/'S2_support_assembly.step'))
mass=sum(x['mass_g_estimate'] for x in parts); com=[sum(x['mass_g_estimate']*x['centroid_mm'][i] for x in parts)/mass for i in range(3)]
overlaps=[]
for i,a in enumerate(parts):
    for b in parts[i+1:]:
        common=a['shape'].intersect(b['shape']);v=common.Volume()
        if v>.001:overlaps.append({'a':a['name'],'b':b['name'],'volume_mm3':v})
report={'status':'VALID_CAD_CONCEPT_NOT_ASSEMBLY_OR_MANUFACTURING_APPROVAL','source_parameters_sha256':hashlib.sha256((ROOT/'parameters.json').read_bytes()).hexdigest(),'parts':[{k:v for k,v in p.items() if k!='shape'} for p in parts],'assembly_mass_estimate_g':mass,'assembly_com_mm':com,'ground_z_mm':P['base']['ground_z'],'footpad_centres_mm':pads,'independent_step_reread':True,'rigid_overlap_pairs':overlaps,'missing_mass_items':['Attachment screws, cable tie, adhesive and future character internal attachment not included'],'limits':P['limits']}
(ROOT/'support-cad-report.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
print(json.dumps({'parts':len(parts),'mass_estimate_g':mass,'com_mm':com,'overlaps':overlaps},ensure_ascii=False))
