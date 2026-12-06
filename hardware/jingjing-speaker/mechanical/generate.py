"""Generate H0 editable CAD and mesh views. No GUI. All dimensions provisional.

Run with the project CAD venv. External model code is never executed.
"""
from pathlib import Path
import json, math
import cadquery as cq
import numpy as np
import trimesh
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from mpl_toolkits.mplot3d.art3d import Poly3DCollection
from PIL import Image, ImageDraw, ImageFont

HERE = Path(__file__).resolve().parent
P = json.loads((HERE / 'parameters.json').read_text(encoding='utf-8'))
OUT = HERE / 'output'
OUT.mkdir(exist_ok=True)
PARTS = []
COL = {'blue': '#2456a6', 'lightblue': '#438ed0', 'white': '#f3eee7', 'skin': '#f4ceb3', 'black': '#17233b', 'green': '#25816b', 'amber': '#ed9f32', 'pink': '#db8d94', 'grey': '#8b96a4'}

def box(size, centre):
    return cq.Workplane('XY').box(*size).val().translate(centre)

def ellipsoid(centre, radii):
    x,y,z = centre; a,b,c = radii
    return cq.Workplane('XY').sphere(1).val().transformGeometry(cq.Matrix([[a,0,0,x],[0,b,0,y],[0,0,c,z],[0,0,0,1]]))

def cylinder_y(radius, length, x, y, z):
    return cq.Solid.makeCylinder(radius, length, cq.Vector(x,y,z), cq.Vector(0,1,0))

def union(shapes):
    result = shapes[0]
    for s in shapes[1:]: result = result.fuse(s)
    return result.clean()

def add(name, shape, colour, category='structural', explode=(0,0,0), note=''):
    if shape.Volume() < 0.001: raise ValueError(f'Empty part {name}')
    PARTS.append({'name':name, 'shape':shape, 'colour':COL.get(colour,colour), 'category':category, 'explode':explode, 'note':note})

def skirt(w1,d1,w2,d2,z1,z2):
    def rounded_wire(w,d,z):
        wire=cq.Workplane('XY').rect(w,d).val()
        return wire.fillet2D(12,wire.Vertices()).translate((0,0,z))
    return cq.Solid.makeLoft([rounded_wire(w1,d1,z1),rounded_wire(w2,d2,z2)])

def make_parts():
    e=P['envelope']; t=e['shell_wall']; z0=e['skirt_z_min']; z1=e['skirt_z_max']
    outer=skirt(e['skirt_bottom_width'],e['skirt_bottom_depth'],e['skirt_top_width'],e['skirt_top_depth'],z0,z1)
    inner=skirt(e['skirt_bottom_width']-2*t,e['skirt_bottom_depth']-2*t,e['skirt_top_width']-2*t,e['skirt_top_depth']-2*t,z0+t,z1-t)
    # Rounded skirt and shoulder lofts avoid fragile ellipsoid seam booleans.
    shoulder_outer=skirt(85,68,80,60,104.8,130)
    shoulder_inner=skirt(80.2,63.2,75.2,55.2,102,127.6)
    shell=outer.fuse(shoulder_outer).cut(inner.fuse(shoulder_inner))
    shell=shell.cut(cq.Solid.makeCylinder(14,50,cq.Vector(0,0,110)))
    # Circular aperture connects directly to the separate sealed inner chamber.
    aperture=cylinder_y(P['speaker']['cutout_diameter']/2,80,0,-70,61)
    shell=shell.cut(aperture)
    for x,y,z in P['audio_pcb']['microphone_centres_world']:
        shell=shell.cut(cylinder_y(P['audio_pcb']['sound_port_diameter']/2,35,x,-50,z))
    # Electronics-only vents. These do not perforate the independent chamber.
    for x in [-23,-15,-7,7,15,23]:
        shell=shell.cut(box((3,35,12),(x,36,95)))
    shell=shell.cut(box(P['usb_c']['opening_xyz'],P['usb_c']['opening_centre']))
    front=shell.intersect(box((400,200,400),(0,-100,170)))
    rear=shell.intersect(box((400,200,400),(0,100,170)))
    # Split-shell bosses: recessed front pilot and rear clearance.
    for x,z in P['body_split']['screw_xz']:
        fb=cylinder_y(4,8,x,-8,z).cut(cylinder_y(1.2,9,x,-8.5,z))
        rb=cylinder_y(4,8,x,0,z).cut(cylinder_y(1.6,60,x,0,z))
        front=front.fuse(fb)
        rear=rear.fuse(rb).cut(cylinder_y(1.6,70,x,0,z))
    # Rear-wall PCB supports join the rear shell; board is removed through rear split.
    origin=P['main_pcb']['local_origin_world']
    for u,v in P['main_pcb']['mount_holes_uv']:
        x=origin[0]+u; z=origin[2]+v
        post=cylinder_y(3.6,17,x,28.6,z).cut(cylinder_y(1.05,18,x,28,z))
        post=post.intersect(outer)
        rear=rear.fuse(post)
    fb=front.BoundingBox(); rb=rear.BoundingBox()
    assert front.Volume()>10000 and fb.xlen>115 and fb.zlen>110, 'Front shell regressed: valid BRep is not sufficient'
    assert rear.Volume()>10000 and rb.xlen>115 and rb.zlen>110, 'Rear shell regressed: valid BRep is not sufficient'
    add('01_skirt_front',front.clean(),'blue',explode=(0,-35,0),note='Front structural half, speaker aperture and two provisional mic ports; audio bracket detailing pending')
    add('02_skirt_rear_service_shell',rear.clean(),'blue',explode=(0,65,0),note='Rear half removes for full board and acoustic insert access')
    # Integrated feet give the character a desk contact, no separate speaker pedestal.
    for x in [-22,22]:
        foot=ellipsoid((x,-16,9),(19,27,9)).fuse(box((24,23,10),(x,-8,15)))
        add('03_foot_'+('left' if x<0 else 'right'),foot,'black',explode=(0,0,-15))
    # Apron surface is derived from the same skirt outer surface, not a flat sticker.
    apron=outer.cut(skirt(118,93,83,66,15,105)).intersect(box((64,35,65),(0,-41,64)))
    apron=apron.cut(aperture)
    add('04_apron',apron.translate((0,-.8,0)),'white',explode=(0,-45,0),note='Character apron trim offset 0.8 mm from body, separate from sound grille')
    chamber=P['acoustic_chamber']; centre=chamber['centre']
    chamber_outer=box(chamber['outer_xyz'],centre)
    chamber_inner=box(chamber['inner_xyz'],centre)
    chamber_solid=chamber_outer.cut(chamber_inner)
    # Neck between body front and chamber seals the speaker back-wave path.
    throat=cylinder_y(23.5,16,0,-40,61).cut(cylinder_y(20.5,17,0,-40.5,61))
    chamber_solid=chamber_solid.fuse(throat).cut(cylinder_y(20.5,30,0,-49,61))
    feed=cylinder_y(1.5,12,0,10,27)
    chamber_solid=chamber_solid.cut(feed)
    add('05_sealed_speaker_rear_chamber',chamber_solid,'grey',explode=(0,-65,-5),note='Separate 0.169344 L gross rectangular inner cavity; cable hole MUST be sealed')
    # Speaker front cover with physically modelled perforations.
    grille=cylinder_y(24.5,2.2,0,-43,61)
    holes=[]
    for x in range(-15,16,5):
        for dz in range(-15,16,5):
            if x*x+dz*dz<19*19: holes.append(cylinder_y(1.7,4,x,-44,61+dz))
    grille=grille.cut(cq.Compound.makeCompound(holes))
    add('06_perforated_apron_grille',grille,'white',explode=(0,-85,0),note='Removable concept grille; driver mounting pattern not yet frozen')
    driver=cylinder_y(20,18,0,-40,61)
    add('REF_speaker_40mm_envelope',driver,'black','reference',explode=(0,-55,0),note='REFERENCE ONLY, not a production speaker CAD model')
    # Main board envelope and real hole coordinates shared with electrical team.
    o=P['main_pcb']['local_origin_world']; w=P['main_pcb']['width']; h=P['main_pcb']['height']; bt=P['main_pcb']['thickness']
    pcb=box((w,bt,h),(o[0]+w/2,o[1]+bt/2,o[2]+h/2))
    for u,v in P['main_pcb']['mount_holes_uv']: pcb=pcb.cut(cylinder_y(1.35,4,o[0]+u,o[1]-1,o[2]+v))
    add('REF_main_pcb_65x55',pcb,'green','reference',explode=(0,35,0),note='Envelope and mounting holes only; not PCB copper/layout')
    audio=P['audio_pcb']; ao=audio['local_origin_world']
    board=box((60,1.6,25),(0,ao[1]+.8,112.5))
    for u,v in audio['mount_holes_uv']: board=board.cut(cylinder_y(1.35,4,ao[0]+u,ao[1]-1,ao[2]+v))
    add('REF_dual_mic_audio_pcb',board,'green','reference',explode=(0,-30,20),note='Audio board envelope; holes and mic spacing provisional')
    for i,(x,y,z) in enumerate(audio['microphone_centres_world']):
        add(f'REF_mic_{i+1}',box((4,2,3),(x,y-1,z)),'black','reference',explode=(0,-30,20))
    # Antenna exclusion volume is an optional review overlay, not a physical part.
    ant=P['main_pcb']['antenna_clearance_world']; amin=np.array(ant['min']); amax=np.array(ant['max'])
    add('REF_antenna_exclusion_volume',box(tuple(amax-amin),tuple((amin+amax)/2)),'amber','keepout',note='Provisional RF exclusion volume; review as overlay')
    add('REF_usb_c_connector',box((10,13,5),(0,39,32)),'grey','reference',note='Panel connector envelope only, part and retention not selected')
    # Light Q-head shell, independently split for access; simple neck collar.
    hd=P['head']; hs=ellipsoid(hd['centre'],hd['radii']).cut(ellipsoid(hd['centre'],[r-hd['wall'] for r in hd['radii']]))
    neck_hole=cq.Solid.makeCylinder(14.5,40,cq.Vector(0,0,110))
    # Split first: this avoids a B-spline seam ambiguity in OCC cylinder/ellipsoid booleans.
    add('07_head_face_shell',hs.intersect(box((300,200,300),(0,-100,170))).cut(neck_hole),'skin',explode=(0,-30,65),note='Unapproved simplified Q head, not detailed DeepSeek sculpture')
    add('08_head_hair_shell',hs.intersect(box((300,200,300),(0,100,170))).cut(neck_hole),'blue',explode=(0,35,65))
    collar=cq.Solid.makeCylinder(16,25,cq.Vector(0,0,118)).cut(cq.Solid.makeCylinder(13,26,cq.Vector(0,0,117.5)))
    add('09_neck_collar',collar,'white',explode=(0,0,32),note='Routing passage; retention screw/clip detailing pending')
    # CAD-native bangs, hair tips, ears and face. They are clearly an initial volume study.
    for i,(x,z,rx,rz) in enumerate([(-38,193,12,19),(-20,204,15,13),(0,205,16,12),(25,201,16,15)]):
        add(f'10_bang_{i}',ellipsoid((x,-31,z),(rx,15,rz)),'blue','decorative',explode=(0,-30,65))
    for side in [-1,1]:
        add(f'11_sleeve_{side}',ellipsoid((side*46,-3,106),(12,14,22)),'blue','decorative',explode=(side*20,0,8))
        add(f'11_hand_{side}',ellipsoid((side*49,-6,85),(8,10,9)),'skin','decorative',explode=(side*20,0,8))
        for i,(x,y,z) in enumerate([(48,3,153),(47,13,135),(40,21,123)]):
            add(f'11_hair_tip_{side}_{i}',ellipsoid((side*x,y,z),(11,17,20)),'blue','decorative',explode=(side*15,30,45))
        ear=cq.Workplane('XZ').polyline([(side*48,177),(side*75,166),(side*53,159)]).close().extrude(6).val().translate((0,3,0))
        add(f'12_whale_ear_fin_{side}',ear,'blue','decorative',explode=(side*20,0,65))
        add(f'13_eye_{side}',ellipsoid((side*17,-42,175),(10,3.8,12)),'white','decorative',explode=(0,-30,65))
        add(f'14_iris_{side}',ellipsoid((side*17,-45,175),(5.8,1.5,8.5)),'lightblue','decorative',explode=(0,-30,65))
        add(f'15_eye_highlight_{side}',ellipsoid((side*15.3,-46.3,179),(2,0.8,2.7)),'white','decorative',explode=(0,-30,65))
        add(f'16_cheek_{side}',ellipsoid((side*29,-38.2,161),(6,1.5,2.2)),'pink','decorative',explode=(0,-30,65))
    add('17_mouth',ellipsoid((0,-44.2,158),(3,1.3,.9)),'black','decorative',explode=(0,-30,65))
    # Crown ruffle and central curl establish the maid silhouette without fragile strands.
    for i,x in enumerate(range(-32,33,8)):
        z=214-abs(x)*.15
        add(f'18_headband_ruffle_{i}',ellipsoid((x,-9,z),(6,7,6)),'white','decorative',explode=(0,0,75))
    add('19_top_curl',ellipsoid((0,3,217),(3,7,3)),'blue','decorative',explode=(0,0,75))
    tail_nodes=[((0,37,45),(8,12,9)),((0,50,47),(8,13,10)),((0,62,56),(8,12,12)),((0,71,68),(8,10,13)),((0,74,80),(8,9,10))]
    tail=union([ellipsoid(c,r) for c,r in tail_nodes]+[ellipsoid((-15,74,87),(22,9,9)),ellipsoid((15,74,87),(22,9,9))])
    add('20_whale_tail',tail,'blue','decorative',explode=(0,65,0),note='Rear removable tail; attachment detail pending, must not block service removal')

def tessellate(shape):
    vertices,faces=shape.tessellate(.7,.25)
    return np.array([[v.x,v.y,v.z] for v in vertices]),np.array(faces)

def rgba(c,alpha=255):
    return [int(c[i:i+2],16) for i in (1,3,5)]+[alpha]

def export_all():
    assembly=cq.Assembly(name='Jingjing_H0_PRELIMINARY_UNPRINTED')
    mesh_scene=trimesh.Scene(); exploded_scene=trimesh.Scene(); report=[]
    meshes=[]
    for part in PARTS:
        name=part['name']; shape=part['shape']; category=part['category']
        valid=shape.isValid(); vertices,faces=tessellate(shape)
        mesh=trimesh.Trimesh(vertices=vertices,faces=faces,process=False)
        mesh.visual.face_colors=rgba(part['colour'],75 if category=='keepout' else 255)
        meshes.append((part,mesh))
        if category!='keepout':
            assembly.add(shape,name=name,color=cq.Color(part['colour']))
            glb_mesh=mesh.copy(); glb_mesh.apply_scale(.001)
            mesh_scene.add_geometry(glb_mesh,node_name=name,geom_name=name)
            ex=mesh.copy(); ex.apply_translation(part['explode']); ex.apply_scale(.001); exploded_scene.add_geometry(ex,node_name=name,geom_name=name)
        cq.exporters.export(shape,str(OUT/(name+'.step')))
        cq.exporters.export(shape,str(OUT/(name+'.stl')),tolerance=.3,angularTolerance=.2)
        bb=shape.BoundingBox()
        report.append({'name':name,'category':category,'valid_brep':valid,'solid_count':len(shape.Solids()),'volume_mm3':round(shape.Volume(),3),'bbox_min':[bb.xmin,bb.ymin,bb.zmin],'bbox_max':[bb.xmax,bb.ymax,bb.zmax],'note':part['note']})
    assembly.save(str(OUT/'jingjing_H0_assembly.step'))
    mesh_scene.export(str(OUT/'jingjing_H0_assembly.glb'))
    exploded_scene.export(str(OUT/'jingjing_H0_exploded.glb'))
    (OUT/'geometry_report.json').write_text(json.dumps({'status':P['status'],'parts':report,'gross_cavity_litre':P['acoustic_chamber']['nominal_rectangular_inner_volume_litre'],'all_breps_valid':all(r['valid_brep'] for r in report),'physical_tests':'NOT_RUN','source':'generate.py + parameters.json'},ensure_ascii=False,indent=2),encoding='utf-8')
    render_views(meshes)
    print(json.dumps({'parts':len(report),'all_breps_valid':all(r['valid_brep'] for r in report),'output':str(OUT)},ensure_ascii=False))

def draw(ax, meshes, elev, azim, exploded=False, section=False, internal=False):
    for part,mesh in meshes:
        if part['category']=='keepout': continue
        if internal and part['category'] not in ['reference'] and part['name'] not in ['05_sealed_speaker_rear_chamber','01_skirt_front','02_skirt_rear_service_shell']: continue
        v=mesh.vertices.copy()
        if exploded: v+=np.array(part['explode'])
        f=mesh.faces
        if section:
            # Explicit triangle clipping at X=0, retaining X>=0; cut outlines are in STEP section as well.
            clipped=[]
            for tri in v[f]:
                poly=[]
                for j,a in enumerate(tri):
                    b=tri[(j+1)%3]; ina=a[0]>=0; inb=b[0]>=0
                    if ina: poly.append(a)
                    if ina!=inb: poly.append(a+(b-a)*(-a[0]/(b[0]-a[0])))
                if len(poly)>=3: clipped.append(np.array(poly))
            verts=clipped
        else: verts=v[f]
        alpha=.18 if internal and part['category']!='reference' and part['name']!='05_sealed_speaker_rear_chamber' else 1
        pc=Poly3DCollection(verts,facecolors=part['colour'],linewidths=0,alpha=alpha,shade=True,lightsource=matplotlib.colors.LightSource(azdeg=230,altdeg=50))
        ax.add_collection3d(pc)
    ax.view_init(elev=elev,azim=azim); ax.set_proj_type('ortho')
    if exploded:
        ax.set_xlim(-95,95); ax.set_ylim(-135,145); ax.set_zlim(-15,310); ax.set_box_aspect((190,280,325))
    else:
        ax.set_xlim(-85,85); ax.set_ylim(-65,100); ax.set_zlim(0,225); ax.set_box_aspect((170,165,225))
    ax.set_axis_off()

def render_views(meshes):
    def render(label,elev,azim,exploded=False,section=False,internal=False,w=900,h=1050):
        el=math.radians(elev); az=math.radians(azim)
        look=np.array([math.cos(el)*math.cos(az),math.cos(el)*math.sin(az),math.sin(el)])
        right=np.array([-math.sin(az),math.cos(az),0.0]); up=np.cross(look,right)
        matrix=np.array([right,up,look]); triangles=[]; colors=[]
        for part,mesh in meshes:
            if part['category']=='keepout': continue
            if internal and part['category']!='reference' and part['name']!='05_sealed_speaker_rear_chamber': continue
            v=mesh.vertices.copy()
            if exploded: v+=np.array(part['explode'])
            for tri in v[mesh.faces]:
                if section:
                    poly=[]
                    for j,a in enumerate(tri):
                        b=tri[(j+1)%3]; ina=a[0]>=0; inb=b[0]>=0
                        if ina: poly.append(a)
                        if ina!=inb: poly.append(a+(b-a)*(-a[0]/(b[0]-a[0])))
                    if len(poly)<3: continue
                    tris=[np.array([poly[0],poly[i],poly[i+1]]) for i in range(1,len(poly)-1)]
                else: tris=[tri]
                for tr in tris:
                    triangles.append(tr@matrix.T); colors.append(np.array(rgba(part['colour'])[:3],float))
        t=np.array(triangles); mins=t[:,:,:2].min(axis=(0,1)); maxs=t[:,:,:2].max(axis=(0,1))
        scale=min((w-130)/(maxs[0]-mins[0]),(h-165)/(maxs[1]-mins[1])); centre=(mins+maxs)/2
        t[:,:,0]=(t[:,:,0]-centre[0])*scale+w/2; t[:,:,1]=h/2+20-(t[:,:,1]-centre[1])*scale
        pixels=np.empty((h,w,3),dtype=np.uint8); pixels[:]=[242,244,248]; depth=np.full((h,w),-np.inf)
        for tr,col in zip(t,colors):
            a,b,c=tr; xmin=max(0,int(math.floor(min(tr[:,0])))); xmax=min(w-1,int(math.ceil(max(tr[:,0])))); ymin=max(0,int(math.floor(min(tr[:,1])))); ymax=min(h-1,int(math.ceil(max(tr[:,1]))))
            den=(b[1]-c[1])*(a[0]-c[0])+(c[0]-b[0])*(a[1]-c[1])
            if abs(den)<1e-9 or xmin>xmax or ymin>ymax: continue
            yy,xx=np.mgrid[ymin:ymax+1,xmin:xmax+1]
            wa=((b[1]-c[1])*(xx-c[0])+(c[0]-b[0])*(yy-c[1]))/den
            wb=((c[1]-a[1])*(xx-c[0])+(a[0]-c[0])*(yy-c[1]))/den; wc=1-wa-wb
            z=wa*a[2]+wb*b[2]+wc*c[2]; mask=(wa>=-1e-6)&(wb>=-1e-6)&(wc>=-1e-6)&(z>depth[ymin:ymax+1,xmin:xmax+1])
            # Per-face illumination from the exact tessellation, with a neutral fill.
            world_normal=np.cross((b-a)/np.array([scale,-scale,1]),(c-a)/np.array([scale,-scale,1])); norm=np.linalg.norm(world_normal)
            light=.75+.25*abs(np.dot(world_normal/max(norm,1e-9),np.array([-.3,.5,.812])))
            patch=pixels[ymin:ymax+1,xmin:xmax+1]; patch[mask]=np.clip(col*light,0,255).astype(np.uint8); depth[ymin:ymax+1,xmin:xmax+1][mask]=z[mask]
        im=Image.fromarray(pixels); dr=ImageDraw.Draw(im)
        fontpath='C:/Windows/Fonts/arial.ttf'; title=ImageFont.truetype(fontpath,25); small=ImageFont.truetype(fontpath,16)
        dr.text((28,20),'JINGJING H0 | '+label,fill='#182b46',font=title)
        dr.text((28,h-55),'PRELIMINARY / UNPRINTED | Editable CAD volume study',fill='#26334a',font=small)
        dr.text((28,h-31),'Reference boards and driver are envelope placeholders',fill='#596a80',font=small)
        return im
    canvas=Image.new('RGB',(1600,1800),(242,244,248))
    for i,(label,el,az) in enumerate([('FRONT (-Y)',0,-90),('RIGHT (+X)',0,0),('REAR (+Y)',0,90),('TOP (+Z)',90,-90)]):
        canvas.paste(render(label,el,az,w=800,h=900),((i%2)*800,(i//2)*900))
    canvas.save(OUT/'H0_four_views.png')
    for name,ex,sec,inter,el,az in [('perspective',False,False,False,12,-65),('exploded',True,False,False,13,-60),('section_X0',False,True,False,8,168),('internal_layout',False,False,True,12,55)]:
        render(name.replace('_',' ').upper(),el,az,ex,sec,inter).save(OUT/('H0_'+name+'.png'))
    clipped=[]; clipping_box=box((200,400,400),(100,0,150))
    for p in PARTS:
        if p['category']=='keepout' or p['shape'].BoundingBox().xmax<0: continue
        cut=p['shape'].intersect(clipping_box)
        if cut.Volume()>.001: clipped.append(cut)
    cq.exporters.export(cq.Compound.makeCompound(clipped),str(OUT/'jingjing_H0_section_X0.step'))
    # Fresh names for the reviewed revision avoid confusing earlier failed preview caches.
    import shutil
    for name in ['perspective','four_views','section_X0','exploded','internal_layout']:
        shutil.copy2(OUT/('H0_'+name+'.png'),OUT/('H0R1_'+name+'.png'))

if __name__=='__main__':
    make_parts()
    export_all()
