"""S2 real CAD volume/centroid model; no CAD mutation, no UI.

Retains the declared character intervals from analyze_stability.py.
Density +/-20% is deliberately a sensitivity scenario, not a material tolerance.
All analysis heights are above ground; input CAD positions are world coordinates.
"""
import json, math, hashlib
from pathlib import Path
import numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from analyze_stability import ROOT, BUDGET, G, study, hull, save, digest

SOURCE=ROOT/'design/support-cad-report.json'
DENSITY_CASES=[('nominal',{'polymer':0,'steel':0,'aluminium':0,'rubber':0}),('mixed',{'polymer':.2,'steel':.05,'aluminium':.05,'rubber':.2}),('all20',{'polymer':.2,'steel':.2,'aluminium':.2,'rubber':.2})]
MATERIAL={
 'polymer_shell':'polymer', 'polymer_cover':'polymer',
 'polymer_cable_guide':'polymer','steel_plate':'steel',
 'steel_spine':'steel','steel_levelling_reference':'steel','steel_nut_reference':'steel','nut_reference':'steel','aluminium_reference':'aluminium','rubber_pad':'rubber',
}

def contact_polygon(centers,radius):
    if radius==0:return hull(centers)
    a=np.arange(64)*2*np.pi/64
    return hull(np.concatenate([c+radius*np.column_stack([np.cos(a),np.sin(a)]) for c in centers]))

def cad_budget(data,variations):
    groups=[]
    for material in ['polymer','steel','aluminium','rubber']:
        variation=variations[material]
        parts=[p for p in data['parts'] if MATERIAL[p['kind']]==material]
        mass=sum(p['mass_g_estimate'] for p in parts)
        xyz=sum(p['mass_g_estimate']*np.array(p['centroid_mm']) for p in parts)/mass
        xyz[2]-=data['ground_z_mm']
        groups.append({'id':'S2_'+material,'category':'cad_stand',
          'mass_g':[mass*(1-variation),mass*(1+variation)],
          'com_mm':[[float(v),float(v)] for v in xyz],
          'basis':'Same material-group density multiplier; rigid CAD volumes/centroids fixed; '+str(variation*100)+' percent sensitivity, not manufacturing tolerance',
          'part_names':[p['name'] for p in parts]})
    return BUDGET+groups

def run():
    source_bytes=SOURCE.read_bytes()
    source_sha=hashlib.sha256(source_bytes).hexdigest()
    data=json.loads(source_bytes)
    centers=np.array(data['footpad_centres_mm'],float)
    force_height=int(200-data['ground_z_mm'])
    head_height=int(250-data['ground_z_mm'])
    heights=sorted(set([20,100,150,200,force_height,250,head_height]))
    assert all(p['kind'] in MATERIAL for p in data['parts'])
    mass=sum(p['volume_mm3']/1000*p['density_g_cm3'] for p in data['parts'])
    com=sum(p['mass_g_estimate']*np.array(p['centroid_mm']) for p in data['parts'])/mass
    assert abs(mass-data['assembly_mass_estimate_g'])<1e-8
    assert np.max(np.abs(com-np.array(data['assembly_com_mm'])))<1e-8
    rows=[];three=[]
    for label,variations in DENSITY_CASES:
      budget=cad_budget(data,variations)
      for radius in [0,4,5]:
        poly=contact_polygon(centers,radius)
        s=study(poly,budget,-data['ground_z_mm'],heights,force_height)
        s.update(density_case=label,density_group_fractional_variation=variations,effective_contact_radius_mm=radius,
          support_hull_xy_mm=poly.tolist(),mass_budget=budget,
          ground_world_z_mm=data['ground_z_mm'],force_world_z_mm=200,force_height_above_ground_mm=force_height,
          goal_evaluation_scope='Tipping calculation only under declared mass/contact/rigid-connection assumptions; sliding, joints, strength and real assembly are not passed',
          case_label='S2 actual CAD mass model: '+label)
        s['minimum_mu_for_1N_level']=1/(s['mass_g_range'][0]/1000*G)
        s['required_mu_for_10deg']=math.tan(math.radians(10))
        s['sliding_force_at_lowest_mass_N']={str(mu):mu*s['mass_g_range'][0]/1000*G for mu in [.1,.2,.3,.5,.8]}
        rows.append(s)
      for missing in range(4):
       for radius in [0,4]:
        active=np.delete(centers,missing,axis=0)
        poly=contact_polygon(active,radius)
        s=study(poly,budget,-data['ground_z_mm'],heights,force_height)
        s.update(density_case=label,density_group_fractional_variation=variations,missing_pad_index=missing,
          missing_pad_center_xy_mm=centers[missing].tolist(),active_pad_centers_xy_mm=active.tolist(),
          effective_contact_radius_mm=radius,support_hull_xy_mm=poly.tolist(),
          warning='Three loaded pads at unchanged attitude; rock/recontact equilibrium is not solved')
        three.append(s)
    # A meaningful analytic check of the implemented moment/angle equations.
    check=study([[-10,-20],[10,-20],[10,20],[-10,20]],
      [{'id':'analytic_fixture','mass_g':[1000,1000],'com_mm':[[0,0],[0,0],[100,100]]}],
      force_heights=heights,target_force_height=force_height)
    assert abs(check['minimum_signed_margin_mm']-10)<1e-10
    assert abs(check['critical_tilt_min_deg']-math.degrees(math.atan(.1)))<1e-10
    assert abs(check['worst_horizontal_force_N_by_height_mm'][str(force_height)]-G*10/force_height)<1e-10
    assert digest(SOURCE)==source_sha,'CAD source changed during calculation; rerun when stable'
    snapshots=ROOT/'input-snapshots';snapshots.mkdir(exist_ok=True)
    snapshot=snapshots/(source_sha+'.json')
    if not snapshot.exists():snapshot.write_bytes(source_bytes)
    report={
      'revision':'S2','primary_evaluation_contact_radius_mm':0,'force_world_z_mm':200,'force_height_above_ground_mm':force_height,'head_world_z_mm':250,'head_force_height_above_ground_mm':head_height,
      'status':'STATIC_RIGID_MODEL_ONLY_NOT_ASSEMBLY_OR_STABILITY_APPROVAL',
      'source_cad_report':str(SOURCE),'source_cad_report_sha256':source_sha,'source_snapshot':str(snapshot),
      'analysis_script_sha256':digest(Path(__file__)),
      'core_analysis_script_sha256':digest(ROOT/'analyze_stability.py'),
      'ground_world_z_mm':data['ground_z_mm'],'stand_part_count':len(data['parts']),'stand_mass_g_nominal':mass,'stand_com_world_mm':com.tolist(),
      'character_budget_total_g':[193,468],'character_budget_status':'Unbuilt independent mass/centroid intervals, not actual mass or validated bound',
      'density_grouping':'Polymer shell/cover/guide share multiplier; steel plate/spine/levelling studs/captive nuts share multiplier; aluminium and rubber each independent. +/-20% explores mass sensitivity; real materials and dimensions not selected/toleranced.',
      'pad_centers_xy_mm':centers.tolist(),'physical_pad_radius_mm':5,
      'footprint_cases':rows,'three_pad_sensitivity':three,
      'analytic_fixture_check':{'passed':True,'mass_g':1000,'half_width_mm':10,'half_depth_mm':20,'com_height_mm':100,'expected_margin_mm':10,'expected_tilt_deg':math.degrees(math.atan(.1)),'force_height_mm':force_height,'expected_force_N':G*10/force_height},
      'missing_or_unverified':['Character-to-spine internal rigid interface is not designed','Attachment screws/cable tie/adhesive missing from CAD mass; levelling studs/nuts are included','Character shelling and measured mass/COM unknown','Four loaded coplanar pads and friction not demonstrated','One missing pad changes support to near-COM diagonal: see three-pad results','No dynamic/impact/cord-yank, pad compliance, strength or joint validation','The actual speaker remains inside character body; stand is mechanical support only'],
      'goals':f'10 degree incline and 1N horizontal at worldZ200, i.e.{force_height}mm above ground, are independent engineering targets, not a combined test or external standard. Evaluate primary goal using R0 center polygon; R4/R5 are sensitivity only',
    }
    save('cad-stand-stability.json',report)
    fig,axs=plt.subplots(1,2,figsize=(12,5),layout='constrained')
    colors={'nominal':'tab:blue','mixed':'tab:green','all20':'tab:orange'}
    for label,variations in DENSITY_CASES:
      rs=[r for r in rows if r['density_case']==label]
      axs[1].plot([r['effective_contact_radius_mm'] for r in rs],
        [r['worst_horizontal_force_N_by_height_mm'][str(force_height)] for r in rs],marker='o',color=colors[label],
        label={'nominal':'Nominal CAD density','mixed':'Metal +/-5%, polymer/rubber +/-20%','all20':'All groups +/-20%'}[label])
    axs[1].axhline(1,color='red',ls='--',label='1N independent goal')
    axs[1].set(xlabel='Effective loaded pad radius / mm',ylabel=f'Worst-budget tipping force at {force_height}mm / N',title='S2 CAD + character mass intervals')
    axs[1].legend(fontsize=8);axs[1].grid()
    four=next(r for r in rows if r['density_case']=='all20' and r['effective_contact_radius_mm']==0)
    poly=np.array(four['support_hull_xy_mm']);axs[0].fill(*poly.T,alpha=.13,label='Four pad centers (R0 primary)')
    one=next(r for r in three if r['density_case']=='all20' and r['missing_pad_index']==2 and r['effective_contact_radius_mm']==0)
    tri=np.array(one['support_hull_xy_mm']);axs[0].plot(*np.vstack([tri,tri[0]]).T,color='purple',label='One rear pad unloaded')
    for c in centers:axs[0].add_patch(plt.Circle(c,5,fill=False,color='black'))
    box=np.array(four['com_axis_bounds_mm']);axs[0].add_patch(plt.Rectangle((box[0,0],box[1,0]),box[0,1]-box[0,0],box[1,1]-box[1,0],color='red',alpha=.3,label='COM box (not simultaneous)'))
    axs[0].scatter(*four['nominal']['com_mm'][:2],color='red',marker='x',label='Midpoint character + nominal CAD')
    axs[0].axis('equal');axs[0].grid();axs[0].legend(fontsize=8)
    axs[0].set(xlabel='X / mm',ylabel='Y rearward / mm',title='Real pad geometry; load/contact still untested')
    fig.savefig(ROOT/'cad-stand-overview.png',dpi=180);plt.close(fig)
    for r in rows:print('CAD',r['density_case'],'R',r['effective_contact_radius_mm'],'mass',r['mass_g_range'],'margin',r['minimum_signed_margin_mm'],'tilt',r['critical_tilt_min_deg'],'F'+str(force_height),r['worst_horizontal_force_N_by_height_mm'][str(force_height)],'mu',r['minimum_mu_for_1N_level'])
    for r in three:print('CAD3',r['density_case'],r['missing_pad_center_xy_mm'],'R',r['effective_contact_radius_mm'],'margin',r['minimum_signed_margin_mm'],'nominalmargin',r['nominal']['minimum_signed_margin_mm'],'F'+str(force_height),r['worst_horizontal_force_N_by_height_mm'][str(force_height)])

if __name__=='__main__':run()
