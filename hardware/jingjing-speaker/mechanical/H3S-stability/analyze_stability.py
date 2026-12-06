"""Read-only geometric contact + interval-budget static stability study.
No native CAD edits, no GUI. Run with project .venv Python. All masses are
engineering hypotheses, not masses integrated from the open character mesh.
"""
from pathlib import Path
import hashlib, itertools, json, math
import numpy as np
from scipy.spatial import ConvexHull
import trimesh
from shapely.geometry import Polygon
from shapely.ops import unary_union
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt

ROOT=Path(__file__).resolve().parent
PROJECT=ROOT.parents[1]
SOURCE=PROJECT/'mechanical/H1R2/evidence/A_iteration1_meshes.npz'
G=9.80665
GROUND_WORLD_Z=-12.0
FORCE_HEIGHTS=[20,100,150,200,212,250,262]
TARGET_FORCE_HEIGHT=212
BASE_SIZES=[(120,100),(130,110),(140,110),(130,120)]
BALLASTS=[0,80,130,180,220,250]

def save(name,obj):
    (ROOT/name).write_text(json.dumps(obj,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
def digest(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def hull(points):
    p=np.unique(np.round(np.asarray(points),9),axis=0)
    return p[ConvexHull(p).vertices] if len(p)>=3 else p
def hull_data(points):
    p=hull(points)
    if len(p)<3:return {'vertices_xy_mm':p.tolist(),'area_mm2':0,'bounds_mm':None}
    h=ConvexHull(p)
    return {'vertices_xy_mm':p.tolist(),'area_mm2':float(h.volume),'bounds_mm':[p.min(0).tolist(),p.max(0).tolist()]}
def clip_z(triangle,zmax):
    out=[]
    for a,b in zip(triangle,np.roll(triangle,-1,axis=0)):
        ia=a[2]<=zmax;ib=b[2]<=zmax
        if ia:out.append(a)
        if ia!=ib:out.append(a+(b-a)*((zmax-a[2])/(b[2]-a[2])))
    return np.array(out)

def contact_analysis(v,f):
    triangles=v[f];z0=float(v[:,2].min());results=[]
    for threshold in [.05,.2,.5]:
        feet={};all_points=[]
        for label,sign in [('left_x_negative',-1),('right_x_positive',1)]:
            # No shoe bbox: clip real Body triangles against near-ground plane.
            chosen=triangles[(triangles[:,:,2].min(1)<=z0+threshold)&(triangles[:,:,0].mean(1)*sign>0)]
            polygons=[];points=[]
            for triangle in chosen:
                q=clip_z(triangle,z0+threshold)
                if len(q)>=3:
                    poly=Polygon(q[:,:2])
                    if poly.is_valid and poly.area>1e-12:polygons.append(poly)
                    points.extend(q[:,:2])
            body_side=v[(v[:,0]*sign>0)&(v[:,2]<15)]
            item=hull_data(points) if points else {'vertices_xy_mm':[],'area_mm2':0,'bounds_mm':None}
            item.update(side_lowest_z_mm=float(body_side[:,2].min()),projected_clipped_triangle_union_area_mm2=float(unary_union(polygons).area) if polygons else 0,clipped_triangles=len(chosen))
            feet[label]=item;all_points.extend(points)
        results.append({'threshold_above_global_min_mm':threshold,'global_min_z_mm':z0,'feet':feet,'support_hull':hull_data(all_points),'actual_contact_verified':False})
    return results

# Component allocation, deliberately not claimed to bound unknown final hardware.
# [mass min,max] grams; each centroid axis[min,max] millimetres, model coordinates.
BUDGET=[
 {'id':'body_skirt_legs_shell','category':'structure','mass_g':[45,100],'com_mm':[[-3,3],[-5,8],[75,125]],'basis':'Unbuilt hollow body/skirt/legs shell allocation; wall/infill/hidden mesh removal unresolved'},
 {'id':'head_shell','category':'structure','mass_g':[25,60],'com_mm':[[-2,2],[-3,8],[205,224]],'basis':'Unbuilt hollow head plus face supports; no open-mesh volume used'},
 {'id':'hair','category':'structure','mass_g':[45,120],'com_mm':[[-5,5],[8,32],[170,210]],'basis':'Large rearward hair geometry; solid-vs-hollow/infill unknown; intentionally broad scenario'},
 {'id':'tail_bows_trim','category':'structure','mass_g':[5,18],'com_mm':[[-8,12],[8,28],[115,165]],'basis':'Decorative appendage allowance, asymmetric tail permitted'},
 {'id':'internal_frame_chamber','category':'structure','mass_g':[20,60],'com_mm':[[-3,3],[-5,8],[80,135]],'basis':'Future load-bearing frame, speaker clamp and acoustic chamber, not oldH2A volume'},
 {'id':'assembled_pcbs','category':'installed_hardware','mass_g':[30,60],'com_mm':[[-8,8],[-8,10],[85,150]],'basis':'Combined loaded PCBs/connectors allowance; new outline and measured BOM mass pending'},
 {'id':'speaker','category':'installed_hardware','mass_g':[15,30],'com_mm':[[-1,1],[-14,3],[85,105]],'basis':'40mm driver + terminals allowance; actual unit mass unavailable, to weigh'},
 {'id':'wires_fasteners','category':'installed_hardware','mass_g':[8,20],'com_mm':[[-8,8],[-5,15],[55,135]],'basis':'Internal harness, seals, screws; future construction pending'},
]

def masses_and_bounds(budget,raise_character=0):
    masses=np.array(list(itertools.product(*[b['mass_g'] for b in budget])),float)
    xyz=np.array([b['com_mm'] for b in budget],float)
    if raise_character:xyz[:8,2,:]+=raise_character
    return masses,xyz

def study(polygon,budget,raise_character=0,force_heights=None,target_force_height=TARGET_FORCE_HEIGHT):
    heights=FORCE_HEIGHTS if force_heights is None else force_heights
    p=hull(polygon);hh=ConvexHull(p);n=hh.equations[:,:2];b=-hh.equations[:,2]
    M,xyz=masses_and_bounds(budget,raise_character);total=M.sum(1)
    com_min=(M@xyz[:,:,0])/total[:,None];com_max=(M@xyz[:,:,1])/total[:,None]
    cm=(np.mean(np.array([z['mass_g'] for z in budget]),axis=1)@xyz.mean(2))/np.mean(total)
    # For each edge, select each component's most outward centroid endpoint.
    xy_out=np.where(n[:,None,:]>=0,xyz[None,:,:2,1],xyz[None,:,:2,0])
    lever=b[:,None]-np.sum(n[:,None,:]*xy_out,axis=2)
    moment_g_mm=M@lever.T
    margins=moment_g_mm/total[:,None]
    iz,ie=np.unravel_index(np.argmin(margins),margins.shape)
    zsum=M@xyz[:,2,1]
    # Positive moment: highest COM gives smallest stable angle. Negative
    # moment: lowest COM gives most negative diagnostic angle. Both clamp to
    # zero physical critical tilt once already outside the support polygon.
    zsum_min=M@xyz[:,2,0]
    tilt_denominator=np.where(moment_g_mm>=0,zsum[:,None],zsum_min[:,None])
    tilt=np.degrees(np.arctan2(moment_g_mm,tilt_denominator))
    it,et=np.unravel_index(np.argmin(tilt),tilt.shape)
    im,em=np.unravel_index(np.argmin(moment_g_mm),moment_g_mm.shape)
    nominal_margin=b-n@cm[:2];en=int(np.argmin(nominal_margin));nominal_mass=float(np.mean(total))
    worst_moment=float(moment_g_mm[im,em]);nominal_d=float(nominal_margin[en])
    return {
      'mass_g_range':[float(total.min()),float(total.max())],
      'com_axis_bounds_mm':[[float(com_min[:,i].min()),float(com_max[:,i].max())] for i in range(3)],
      'mass_corner_cases':len(M),'centroid_extrema_method':'Per support edge choose outward centroid box corner, then enumerate all component mass endpoints. Fractional extrema occur at mass-box vertices. Coordinate axis bounds not necessarily simultaneous.',
      'minimum_signed_margin_mm':float(margins[iz,ie]),'weakest_margin_outward_unit_xy':n[ie].tolist(),
      'weakest_margin_edge_vertices_xy_mm':p[hh.simplices[ie]].tolist(),
      'critical_tilt_min_deg':max(0,float(tilt[it,et])),'signed_tilt_diagnostic_deg':float(tilt[it,et]),
      'outside_support_in_some_budget_case':bool(np.any(margins<=0)),
      'worst_restoring_moment_g_mm':worst_moment,
      'worst_moment_outward_unit_xy':n[em].tolist(),
      'worst_moment_mass_case_g':M[im].tolist(),
      'worst_force_com_xy_mm':(M[im]@xy_out[em]/total[im]).tolist(),
      'worst_tilt_com_mm':[*(M[it]@xy_out[et]/total[it]).tolist(),float(tilt_denominator[it,et]/total[it])],
      'worst_tilt_outward_unit_xy':n[et].tolist(),
      'worst_horizontal_force_N_by_height_mm':{str(h):max(0,G/1000*worst_moment/h) for h in heights},
      'nominal':{'mass_g':nominal_mass,'com_mm':cm.tolist(),'minimum_signed_margin_mm':nominal_d,'outward_unit_xy':n[en].tolist(),'critical_tilt_deg':max(0,math.degrees(math.atan2(nominal_d,cm[2]))),'force_N_by_height_mm':{str(h):max(0,nominal_mass/1000*G*nominal_d/h) for h in heights}},
      f'passes_independent_self_set_10deg_and_1N_at{target_force_height}mm_under_budget':bool(tilt.min()>=10 and G/1000*worst_moment/target_force_height>=1),
      'measured_or_certified':False,
    }

def stand_budget(ballast):
    return BUDGET+[
      {'id':'stand_polymer_base','category':'stand','mass_g':[45,85],'com_mm':[[-2,2],[8,12],[3,10]],'basis':'Provisional shell worldZ -10..0, pads set ground -12; height above ground; CAD mass must replace'},
      {'id':'stand_steel_spine','category':'stand','mass_g':[27,32],'com_mm':[[-2,2],[27,37],[55,80]],'basis':'16x2x120mm steel is30.336g at7.9g/cc before holes; centroid above ground; attachment unresolved'},
      {'id':'stand_pads_fasteners','category':'stand','mass_g':[8,15],'com_mm':[[-3,3],[5,15],[2,8]],'basis':'Four pads, screws and coupling allowance'},
      {'id':'optional_low_ballast','category':'ballast','mass_g':[ballast,ballast],'com_mm':[[-2,2],[8,12],[3,6]],'basis':'Designed retained ballast mass, not loose fill'},
    ]

def stand_contacts(width,depth,radius=4,missing=None):
    centers=np.array([[sx*(width/2-10),10+sy*(depth/2-10)] for sx in [-1,1] for sy in [-1,1]])
    if missing is not None:centers=np.delete(centers,missing,axis=0)
    a=np.linspace(0,2*np.pi,64,endpoint=False)
    points=np.concatenate([c+radius*np.column_stack([np.cos(a),np.sin(a)]) for c in centers]) if radius else centers
    return centers,hull(points)

def leg_sections(mesh):
    rows=[]
    for z in [2,5,8,10,15,20,25,30,40,50,60]:
      segments=trimesh.intersections.mesh_plane(mesh,[0,0,1],[0,0,z])
      row={'z_mm':z,'sides':{}}
      for label,sign in [('left',-1),('right',1)]:
        ss=segments[segments[:,:,0].mean(1)*sign>0]
        if not len(ss):continue
        p=ss[:,:,:2].reshape(-1,2);h=hull_data(p)
        endpoints=np.round(p,5);_,counts=np.unique(endpoints,axis=0,return_counts=True)
        h.update(xy_span_mm=(p.max(0)-p.min(0)).tolist(),segment_count=len(ss),endpoints_not_degree2=int(np.count_nonzero(counts!=2)),material_section_area_known=False)
        row['sides'][label]=h
      rows.append(row)
    return rows

def main():
    ROOT.mkdir(exist_ok=True);data=np.load(SOURCE);meta=json.loads(SOURCE.with_suffix('.json').read_text(encoding='utf-8'));rec=next(r for r in meta['meshes'] if r['source']=='Body');v=data[rec['key']+'_vertices'];f=data[rec['key']+'_faces'];mesh=trimesh.Trimesh(v,f,process=False)
    contacts=contact_analysis(v,f)
    source={'npz':str(SOURCE),'sha256':digest(SOURCE),'metadata_sha256':digest(SOURCE.with_suffix('.json')),'A2_applicability':'Body/Head/skirt equality separately recorded by models; shoe geometry is inBody. Mass positions remain assumptions, not derivedA2 masses.'}
    save('mass-budget.json',{'status':'UNBUILT_ENGINEERING_INTERVAL_ASSUMPTIONS_NOT_MEASURED_BOUNDS','components':BUDGET,'structure_mass_g_range':[sum(c['mass_g'][i] for c in BUDGET if c['category']=='structure') for i in [0,1]],'installed_hardware_mass_g_range':[sum(c['mass_g'][i] for c in BUDGET if c['category']=='installed_hardware') for i in [0,1]],'total_character_mass_g_range':[sum(c['mass_g'][i] for c in BUDGET) for i in [0,1]],'reference_density_g_cm3':{'Prusament_PETG_typical':1.27,'Core304_reference':7.9},'warning':'Do not integrate open/overlapping character meshes as solid volume. Budgets may change after walling/slicing, actual BOM weights and construction.'})
    for c in contacts:
      c['budget_stability']=study(c['support_hull']['vertices_xy_mm'],BUDGET,-c['global_min_z_mm'])
      c['budget_stability']['all_assumed_budget_cases_outside_rear_support_bound']=bool(c['budget_stability']['com_axis_bounds_mm'][1][0]>c['support_hull']['bounds_mm'][1][1])
      c['ground_world_z_mm']=c['global_min_z_mm']
    save('shoe-contact-analysis.json',{'source':source,'method':'Clip actualBody triangles to z<=globalMin+threshold; project clipped surface pieces toXY; actual polygonunion area and convex support hull retained. Notshoe bounding boxes. Thresholds are potential-contact sensitivity, not actual flattening/indentation proof. No rigid connection/flatness/material assumption is validated.','contacts':contacts,'shoe_height_mismatch_mm':contacts[0]['feet']['left_x_negative']['side_lowest_z_mm']-contacts[0]['feet']['right_x_positive']['side_lowest_z_mm'],'leg_sections':leg_sections(mesh),'load_path_warning':'Open decorativeBody has no defined printed material wall/ankle core or shoe-to-leg-to-torso connections. Hull section is external silhouette, not load-bearing area. Buckling/bending, anisotropy, screws/adhesive and fatigue not validated.'})
    stands=[]
    for W,D in BASE_SIZES:
      centers,poly=stand_contacts(W,D,4)
      for mass in BALLASTS:
        s=study(poly,stand_budget(mass),-GROUND_WORLD_Z);s.update(base_width_depth_mm=[W,D],base_corner_radius_mm=12,base_center_xy_mm=[0,10],pad_centers_xy_mm=centers.tolist(),physical_pad_radius_mm=5,model_effective_contact_radius_mm=4,contact_radius_status='Provisional1mm radial contact reserve, assumes four coplanar loaded pads; actual pad indentation/table test required',support_hull_xy_mm=poly.tolist(),ballast_g=mass,character_height_above_ground_offset_mm=-GROUND_WORLD_Z,ground_world_z_mm=GROUND_WORLD_Z,character_world_origin_z_mm=0,force_application_world_z_mm=200,force_application_height_mm=TARGET_FORCE_HEIGHT,goals='10deg incline and1N atworldZ200 (212mm above ground) are independent self-set static tests, NOTcombined, not any standard certification');stands.append(s)
    three_pads=[]
    for mass in [180,220]:
      for missing in range(4):
        centers,poly=stand_contacts(130,120,4,missing)
        result=study(poly,stand_budget(mass),-GROUND_WORLD_Z)
        result.update(ballast_g=mass,base_width_depth_mm=[130,120],missing_pad_index=missing,pad_index_order=['left_front','left_rear','right_front','right_rear'],pad_centers_xy_mm=centers.tolist(),support_hull_xy_mm=poly.tolist(),warning='Sensitivity to loss of one loaded pad at unchanged attitude; actual rocking/recontact pose not solved')
        three_pads.append(result)
    report={'source':source,'three_pad_sensitivity':three_pads,'assumptions':['Rigid assembly held together with continuous loadpath','Uniform gravity9.80665m/s2','Quasistatic loading; no impact/dynamic cord yank','Stand structurally coupled to character internalframe; a character merely set onbase does not inherit base supportpolygon','No actual measurements of mass/COM/flatness/friction/strength'], 'formulas':{'COM':'sum(mi*ri)/sum(mi)','signed_margin_to_edge':'d=b-n dotCOMxy, inward positive for unit outward n','critical_incline':'theta=atan(d/COMheight) ifd>0; otherwise unstable before tilt','horizontal_tipping_force':'F=mass_kg*g*d_mm/h_mm for fixed horizontal force normal to pivot edge','sliding':'Fslide=mu_s*mass_kg*g onlevel; thetaSlide=atan(mu_s) onincline. Actualmu unknown','combined_load_warning':'If tilt and force applied together restoring moment ismg*(d*cos(theta)-zCOM*sin(theta)); independent passes do not guarantee combined pass'},'stand_cases':stands,'sliding_sensitivity':{'mu_values_assumed':[.1,.2,.3,.5,.8],'incline_slide_angles_deg':[math.degrees(math.atan(m)) for m in [.1,.2,.3,.5,.8]],'required_mu_for10deg':math.tan(math.radians(10)),'minimum_mu_for1N_force_at_lowest_mass_for_each_case':[{'base':s['base_width_depth_mm'],'ballast_g':s['ballast_g'],'mu_min':1/(s['mass_g_range'][0]/1000*G)} for s in stands]},'finite_element_or_strength_release':False,'fabrication_or_stability_certification':False}
    save('stability-analysis.json',report)
    # Clear schematic plots of calculated data, not photorealistic fit claims.
    fig,axes=plt.subplots(1,2,figsize=(12,5),layout='constrained')
    for c in contacts:
      p=np.array(c['support_hull']['vertices_xy_mm']);axes[0].plot(*np.vstack([p,p[0]]).T,label=f"z <= min + {c['threshold_above_global_min_mm']}mm")
    no=contacts[-1]['budget_stability'];box=np.array(no['com_axis_bounds_mm'])
    axes[0].add_patch(plt.Rectangle((box[0,0],box[1,0]),box[0,1]-box[0,0],box[1,1]-box[1,0],color='red',alpha=.18,label='COM axis bounding box (hypothesis)'))
    axes[0].scatter(*no['nominal']['com_mm'][:2],color='red',marker='x',s=80,label='Budget midpoint COM')
    axes[0].set(title='Raw shoe potential support vs assumed COM',xlabel='X / mm',ylabel='Y rearward / mm');axes[0].axis('equal');axes[0].grid();axes[0].legend(fontsize=8)
    for W,D in BASE_SIZES:
      a=[s for s in stands if s['base_width_depth_mm']==[W,D]];axes[1].plot([s['ballast_g'] for s in a],[s['worst_horizontal_force_N_by_height_mm']['212'] for s in a],marker='o',label=f'{W}x{D}mm base')
    axes[1].axhline(1,color='red',ls='--',label='Self-set1N goal at212mm');axes[1].set(xlabel='Low ballast / g',ylabel='Min tipping force over assumed budget / N',title='Boundary cases; four pads; no sliding/strength guarantee');axes[1].grid();axes[1].legend(fontsize=8);fig.savefig(ROOT/'stability-overview.png',dpi=180);plt.close(fig)
    for c in contacts:
      s=c['budget_stability'];print('SHOE',c['threshold_above_global_min_mm'],c['support_hull']['bounds_mm'],c['support_hull']['area_mm2'],'COM',s['com_axis_bounds_mm'],'margin',s['minimum_signed_margin_mm'],'nominal',s['nominal'])
    for s in stands:print('STAND',s['base_width_depth_mm'],s['ballast_g'],'mass',s['mass_g_range'],'margin',round(s['minimum_signed_margin_mm'],2),'tilt',round(s['critical_tilt_min_deg'],2),'F212',round(s['worst_horizontal_force_N_by_height_mm']['212'],3),'pass',s['passes_independent_self_set_10deg_and_1N_at212mm_under_budget'])

if __name__=='__main__':main()
