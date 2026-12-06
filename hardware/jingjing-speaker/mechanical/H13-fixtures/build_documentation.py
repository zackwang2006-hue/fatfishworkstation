"""Dimension/assembly records for current H13 candidate; writes only H13 paths."""
import sys
sys.dont_write_bytecode=True
from pathlib import Path
import json,hashlib,math
import cadquery as cq
import numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.patches import Polygon as PlotPolygon,Rectangle,Circle
from shapely.geometry import Polygon
from shapely.ops import unary_union
from build_fixtures import P,ROOT,rec,read,write,box
V=P/'verification/h13/fixtures'
idx=read(ROOT/'runs/candidate01/build-index.json');oldreq=read(P/'requirements/h11-manufacturing-fixtures.json')
sourceidx=read(V/'sources/index.json')
sources={Path(x['path']).stem:x for x in sourceidx['sources']}
hardware=[
 dict(name='comb screw',mpn='SSCF-M3-30-A2',quantity_per_fixture=2,source=sources['Accu-SSCF-M3-30-A2'],thread='M3x0.5 RH, fully threaded, DIN912/ISO4762',length_nominal=30,length_incoming_acceptance_mm=[29.7,30.3],length_acceptance_is_engineering_allocation=True,head_diameter_max=5.5,head_height_max=3,drive_AF=2.5,drive_depth=1.3),
 dict(name='retainer screw',mpn='SSCF-M3-10-A2',quantity_per_fixture=4,source=sources['Accu-SSCF-M3-10-A2'],thread='M3x0.5 RH, fully threaded, DIN912/ISO4762',length_nominal=10,length_incoming_acceptance_mm=[9.8,10.2],length_acceptance_is_engineering_allocation=True,head_diameter_max=5.5,head_height_max=3,drive_AF=2.5,drive_depth=1.3),
 dict(name='hex nut',mpn='HPN-M3-A2',quantity_per_fixture=6,source=sources['Accu-HPN-M3-A2'],thread='M3x0.5 RH, DIN934',AF_mm=[5.32,5.5],height_mm=[2.15,2.4],locations='2 captive under long comb screws +4 external under retaining plate',effective_flank_engagement_mm=None),
 dict(name='flat washer',mpn='HPW-M3-A2',quantity_per_fixture=10,source=sources['Accu-HPW-M3-A2'],standard='DIN125',ID_mm=[3.2,3.38],OD_max_mm=7,thickness_mm=[.45,.55],CAD_nominal_thickness_mm=.5),
]
pin_drawing=dict(status='CUSTOM_MACHINED_DRAWING_CANDIDATE_NOT_CATALOG_PART',units='mm',datum='Fixture base bottom A=Z-22; panel axes per case report; ground feet Z-32',material_candidate='SUS304 machined and deburred; grade certificate, hardness/wear and ESD process qualification pending',tip_and_stem_diameter_mm={'nominal':1.85,'plus_minus':.01},guide_bore_mm={'nominal':1.90,'upper':.01,'lower':0},flange_diameter_mm={'nominal':4,'plus_minus':.02},flange_height_mm={'nominal':2,'plus_minus':.02},counterbore_diameter_mm={'nominal':4.2,'plus_minus':.02},counterbore_depth_from_A_mm={'nominal':2.1,'plus_minus':.02},assembled_axial_float_target_mm=[.06,.14],axial_float_requires_actual_measurement=True,nominal_float_mm=.1,flange_nominal_bottom_z=-21.95,flange_nominal_top_z=-19.95,tip_top_z=.4,tip_top_length_acceptance_plus_minus_mm=.02,diamond_tip_flat_width_mm={'nominal':1.4,'plus_minus':.02},diamond_flange_flat_width_mm={'nominal':3.4,'plus_minus':.02},diamond_pocket_flat_width_mm={'nominal':3.6,'plus_minus':.02},flat_direction='parallel panel Y; flats are X limits; must be keyed per orientation-specific case',guide_length_nominal_mm={'Main_Audio':18.3,'Mic':18.9},guide_diameter_clearance_range_mm=[.03,.06],flange_to_cover_stop='positive face, no adhesive/friction retention assumed',minimum_tip_projection_above_thick_panel_mm=.15,projection_bound_note='.4-.02-.07-.16=.15 for Main/Audio using measured axial float <=.14; excludes out-of-contract machining error',surface_roughness_and_tip_chamfer='Do not invent final Ra or edge-break before machining/process review; remove burrs without exceeding accepted diameter/length; datum/tip concentricity and fixture hole pitch must be measured',approved_for_manufacture=False)
write(ROOT/'custom-locator-drawing.json',pin_drawing)
write(ROOT/'hardware-bom.json',dict(purchase_candidates=hardware,availability='Official vendor dimension/SKU references only; live product pages contain contradictory stock templates. No current availability or supplier quote claimed. Equivalent substitution requires the same thread/size bounds, not merely M3 label.',new_custom_parts=['lower nest derived from H11','raised upper comb derived from H11','bottom retaining plate with four feet','2 shoulder locators per orientation'],machine_mount_fasteners=None,torque_or_preload_N=None))
cases=[]
for s in idx['cases']:
 rp=P/s['path'];d=read(rp);sv=rp.parent/'service/saved-service-report.json';key=d['panel']+'/'+d['orientation']
 cases.append(dict(case_id=key,report=rec(rp),service_report=rec(sv),assembly=d['assembly'],parts=d['exports'],service_tools=read(sv)['tool_exports'],references=d['references'],old_H11_report=d['source_bindings'][0],physical_piece_count=29,cut_sequence_tab_indices=[0,2,1,3],post_cut_piece_count=3 if d['panel'].startswith('Mic') else 2,contacts=d['contacts'],orientation_is_different_fixture_not_in_place_flip=True))
 # Actual saved STEP XZ section at long screw y=-5, including holes instead of bbox substitution.
 x=d['comb_fastener_xy_mm'][0][0]
 fig,ax=plt.subplots(figsize=(8,9));colors={'monolithic_lower_nest':'#a2b6c8','removable_upper_comb':'#65a5cc','bottom_retaining_plate_with_feet':'#758e91','comb_screw_0':'#e5aa4e','comb_washer_0':'#555555','captured_nut_0':'#bd7e42','measured_thickness_shim_'+str(x):'#8d697a'}
 for e in d['exports']:
  if e['name'] not in colors:continue
  shape=cq.importers.importStep(str(P/e['step']['path'])).val().intersect(box(x-5,-5.005,-33,x+5,-4.995,12))
  verts,tri=shape.tessellate(.01,.1);ar=np.array([[v.x,v.z] for v in verts]);polys=[]
  for t in tri:
   po=Polygon(ar[list(t)])
   if po.area>1e-12:polys.append(po)
  if not polys:continue
  geom=unary_union(polys)
  for po in ([geom] if geom.geom_type=='Polygon' else geom.geoms):
   ax.add_patch(PlotPolygon(np.array(po.exterior.coords),facecolor=colors[e['name']],edgecolor='#444',lw=.4,label=e['name']))
   for h in po.interiors:ax.add_patch(PlotPolygon(np.array(h.coords),facecolor='white',edgecolor='#444',lw=.4))
 ax.axhline(-32,c='red',ls='--');ax.text(x+5.3,-32,'Table plane -32')
 for z,txt in [(7,'Raised seat +7'),(-19.45,'Nut roof -19.45'),(-22,'Base datum A -22'),(-24,'Retainer -24')]:
  ax.axhline(z,c='#555',ls=':',lw=.6);ax.text(x+5.3,z,txt,va='center',fontsize=9)
 ax.set(xlim=(x-6,x+24),ylim=(-33,13),aspect='equal',xlabel='Fixture X mm',ylabel='Z mm',title=key+' saved STEP section Y=-5\nM3x0.5 thread envelopes intentionally overlap; not helical contact model')
 ax.text(x+6,12,'Upper/bottom clear Ø3.4\nRetainer end Ø3.6\nNut pocket AF5.7 / nut AF5.5 max\nLoad capacity remains unqualified',fontsize=8,va='top')
 fig.tight_layout();fig.savefig(rp.parent/'fastener-section.png',dpi=150);fig.savefig(rp.parent/'fastener-section.svg');plt.close(fig)
# Dimensioned custom locator view, actual lengths tied to saved geometry parameters.
fig,axes=plt.subplots(1,3,figsize=(14,8))
for ax,t,title in [(axes[0],1.6,'Main / Audio (t nominal 1.6)'),(axes[1],1.,'Mic (t nominal 1.0)')]:
 ax.add_patch(Rectangle((-.925,-19.95),1.85,19.95-t,fc='#aaa',ec='black'))
 ax.add_patch(Rectangle((-.925,-t),1.85,t+.4,fc='#888',ec='black'))
 ax.add_patch(Rectangle((-2,-21.95),4,2,fc='#777',ec='black'))
 for z,label in [(-22,'A=-22 / flange bottom=-21.95'),(-19.95,'-19.95 Flange top'),(-t,f'{-t:g} Tip shoulder'),(.4,'+0.4 Tip end')]:ax.axhline(z,ls=':',c='#777');ax.text(2.2,z,label,va='center',fontsize=8)
 ax.set(xlim=(-3,10),ylim=(-23,2),aspect='equal',title=title,xlabel='Local relative X mm',ylabel='Fixture Z mm')
axes[2].add_patch(Circle((0,0),2,fc='#777',ec='black'));axes[2].add_patch(Rectangle((-2.1,-2.1),.4,4.2,fc='white'));axes[2].add_patch(Rectangle((1.7,-2.1),.4,4.2,fc='white'));axes[2].plot([-1.7,-1.7],[-1.05,1.05],'k');axes[2].plot([1.7,1.7],[-1.05,1.05],'k')
axes[2].add_patch(Circle((0,0),.925,fc='#aaa',ec='black'));axes[2].set(xlim=(-3,4),ylim=(-7,3),aspect='equal',title='Diamond locator: keyed flange plan',xlabel='relative X mm',ylabel='relative Y mm')
axes[2].text(-2.8,-3,'Stem Ø1.85 ±.01 / bore1.90 +.01/0\nFlange Ø4 ±.02; height2 ±.02\nPocket Ø4.2 ±.02; depth2.1 ±.02\nDiamond tip flats1.4 ±.02\nFlange flats3.4 ±.02 / pocket3.6 ±.02\nAxial float measured .06..14\nAll tolerances engineering candidate\nCustom SUS304; no catalog SKU',fontsize=9,va='top')
fig.suptitle('H13 custom shoulder locators — review drawing, mm / nominal pose + machining acceptance\nNo approved fit, gauge, hardness or retention-force result; keys must follow each case coordinates')
fig.tight_layout();fig.savefig(ROOT/'custom-locator-drawing.png',dpi=160);fig.savefig(ROOT/'custom-locator-drawing.svg');plt.close(fig)
write(ROOT/'current-index.json',dict(status='SAVED_GEOMETRY_CANDIDATE_PENDING_INDEPENDENT_REVIEW_AND_PHYSICAL_PROCESS',current_run='candidate01',cases=cases,hardware_bom=rec(ROOT/'hardware-bom.json'),custom_locator_drawing=rec(ROOT/'custom-locator-drawing.json'),old_CAD_unchanged=True))
req=dict(status='GEOMETRY_REPAIR_CANDIDATE_WITH_OPEN_PROCESS_ISSUES',scope={'six_cases':len(cases),'old_interface_failures':36,'no_PCB_CAM_appearance_change':True},current_index=rec(ROOT/'current-index.json'),author_service_checks=rec(V/'saved-service-verification.json'),purchased_hardware=hardware,custom_locators=rec(ROOT/'custom-locator-drawing.json'),assembly_sequence=[
'Off machine and unpowered, inspect custom lower nest final throughbores, nut pockets, locator guide/keys and bottom retaining plate. Remove all chips; do not have PCB/microphones present.',
'Place lower nest upside down. Insert two keyed/round shoulder locators and two M3 captive nuts from the open bottom; seat their actual flanges/nut faces against the specified roof. Support manually until retainer is fitted.',
'Fit bottom plate from below. Install four M3x10 with top/bottom washers and external nuts. Use top AF2.5 key and underside5.5 nutdriver while OFF MACHINE; verify plate seating and measured pin axial float. Tools must be removed before machine mounting.',
'Mount complete fixture through the four retained Ø5.5 axes and integrated feet at Z-32. Machine screw length/pattern, table support, tool clearance and grounding remain machine-specific; do not invent selected bolts.',
'With comb removed, lower the correct orientation panel along -Z over the round/diamond tips onto original contact pads. External plugs, FFC cable and microphone wires absent. Select measured shim=.5+(actual panel thickness-nominal)+approved coplanarity correction; do not flatten warpage with torque.',
'Place upper comb, two washers and two M3x30. Thread by hand into captive nuts; confirm no end-stop and full nut engagement. Apply only a separately calibrated preload, presently unspecified. Clamp state is not proved by bolt seating.',
'Verify spindle/collet/extractor and four full tool paths against actual machine. Main conservative RF envelope is entered transiently by tool hardware only: USB disconnected and no powered RF function during process.',
'Route tab indices0,2,1,3; never snap by hand. All single boards and waste frame remain at their paired original upper/lower contacts until cutter and dust flow are safe. Mic Left/Right each retain5.1mm2 nominal pad contact, not an MLCC strain certificate.',
'Withdraw tool; remove two comb screws/washers, lift comb +Z25, lift released units and frame +Z25. Retaining plate and locator pins remain assembled. Do not flip a clamped fixture; use separate A-up/B-up nests.',
'For locator/nut service remove PCB and entire fixture from machine first; support captured parts, release four cover nuts/screws, and lower retaining plate. Captive nuts/pins can then be withdrawn downward. No machine underside access claimed.'
],interface_decisions={'IF01':'Raised bearing bosses then final Ø3.4 through cutting removes all root re-fill and gives genuine head/washer space.','IF02':'Final complete guide bores after all fuses, long positive-fit guide; no half-seat refilling.','IF03':'Flanges captured between lower pocket roof and removable bottom plate; keyed flange prevents diamond rotation; bounded axial float with measurement acceptance.'},unapproved_items=['Fixture material/ESD stock, contact surface, cutter transition/runout/feed, extraction and machine mounting authorization.','Supplier actual lot, thread gauges/class, chamfer-reduced usable flank engagement, anti-loosening and calibrated preload/torque.','Long and short bolt incoming length ranges are engineering acceptance envelopes, not vendor published tolerances.','Nutdriver socket depth/bolt protrusion and HexPlus tip detail, gloved hand reach and torque remain real-tool checks.','Flatness, stiffness, contact force, PCB/MLCC strain, retention force and dynamic vibration; no physical measurements.','Mic no-contact hood is nonsealed; dust/cleaning/ESD/noise qualification pending.','CPL pickup center/zero-angle, reflow/assembly-carrier and all factory production approvals remain pending.'],original_34_ids_unchanged=oldreq['original_34_ids_unchanged'],original_8_manual_ids_unchanged=oldreq['original_8_manual_ids_unchanged'],warnings_retained=oldreq['warnings_retained'],next_batch='Measure actual hardware and fixture first article against drawings; approve machine mounting and complete tool fit, then instrument preload/strain/dust and establish process limits. Do not substitute hand snapping or run powered Main during the temporary RF-space exception.')
write(P/'requirements/h13-fixtures.json',req)
text='''# H13 六套夹具接口修复候选

当前入口是 `mechanical/H13-fixtures/current-index.json`。六套均由 H11 current04 的真实保存 STEP 派生，保留原 PCB、装夹接触片、元件位置与全部刀具路径。H11/H12 的失败没有改写。本版修的是上梳孔被回填、定位座被回填及定位销无轴向保持这 36 个接口；几何通过不等于材料、预载或机台验收通过。

两根上梳紧固件改为 Accu SSCF-M3-30-A2 全牙 M3×30、M3×0.5 螺母 HPN-M3-A2 与 HPW-M3-A2 垫圈。上梳承压台到 Z7，最终并体后贯通 Ø3.4；底部六角口袋防转，保持板挡住螺母。保持板的四组 M3×10 为独立螺钉—螺母系统，先离机装配，再经原四个 Ø5.5 机台孔安装。脚底 Z−32 给盖下螺母和螺杆留空间；实际机台紧固件仍未选定。

圆销和削边销是自制加工图纸件，不能当现成 SKU。保留 Ø1.85 上端和削边1.4；长导向杆向下延伸到肩法兰。上下实体止挡限制轴向移动，削边销的双平面法兰防转。名义轴向游隙0.10，实际接收目标0.06–0.14 mm；必须测量。图纸见 `custom-locator-drawing.json/.svg`。加工公差是本项目候选要求，不是已经得到供应商批准。

标准件螺纹按官方规格配对及轴向覆盖计算。CAD 螺钉主径圆柱和螺母小径孔刻意保留互穿的螺纹区，**不以这些光滑包络证明牙型啮合或承载**。官方垫圈厚0.45–0.55、螺母高2.15–2.40；在板厚敏感性对应垫片0.34–0.66（Mic0.40–0.60）与明确的螺杆来料长度接受范围内，核对完整螺母轴向覆盖、头/垫圈及末端空间。倒角后的实际有效牙侧长度、等级、量规和预载仍待实物。

装配/卸件顺序详 JSON。保持板、销和螺母只在**离机、无 PCB**状态下维护。上梳可由上方拆，切后单板和余框先保持到刀具退出，再抬梳/提板；不手掰 Mic。Wera 2.5 L-key 与5.5 nutdriver 的完整外包络和 UNION TOOL 1×4.5 刃/3.175柄/夹头/吸尘分配都列入检查。实际套筒深度、手部和扭矩未测。Main 原临时 RF 空间例外仍存在，必须断电加工。

下一批先做来料/加工尺寸及机台适配首件，再建立预载—板应变、MLCC和声口粉尘的实测工艺限值。没有任何生产下单、联络、上电或实际切板动作；原34+8验收编号及3条SCH警告保留。
'''
(P/'requirements/h13-fixtures.md').write_text(text,encoding='utf-8')
print(json.dumps(dict(cases=len(cases),requirements=str(P/'requirements/h13-fixtures.json'))))
