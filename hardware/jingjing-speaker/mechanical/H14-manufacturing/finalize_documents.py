"""Freeze H14 only after peer review. No CAD generation or historical-file writes."""
from pathlib import Path
import json, hashlib, sys, math, xml.etree.ElementTree as ET
ROOT=Path(__file__).resolve().parents[2]
M=ROOT/'mechanical/H14-manufacturing'; V=ROOT/'verification/h14/manufacturing'
def read(p):return json.loads((ROOT/p).read_text(encoding='utf8'))
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def rec(p):
 p=ROOT/p
 return {'path':p.relative_to(ROOT).as_posix(),'sha256':sha(p),'bytes':p.stat().st_size}
def write(p,d):(ROOT/p).write_text(json.dumps(d,indent=2,ensure_ascii=False)+'\n',encoding='utf8')

def plot():
 import matplotlib
 matplotlib.use('Agg')
 import matplotlib.pyplot as plt
 import numpy as np
 d=read('verification/h14/manufacturing/tolerance-stack-results.json')
 fig,axs=plt.subplots(1,3,figsize=(15,4.8))
 ax=axs[0];ax.axvspan(.06,.14,color='#d7ecdf',label='measured selection target')
 ax.plot(d['axial_float']['without_keeper_deviation'],[1,1],lw=6,label='depth - flange')
 ax.plot(d['axial_float']['with_keeper_deviation'],[0,0],lw=6,color='#b64343',label='also keeper offset +/-0.02')
 ax.set_yticks([0,1],['closure budget','two dimensions']);ax.set_xlabel('axial float / mm');ax.set_title('Axial target not guaranteed');ax.set_xlim(.02,.18);ax.legend(loc='upper center',bbox_to_anchor=(.5,-.20),fontsize=8)
 ax=axs[1]; ang=np.linspace(0,2*math.pi,600);x=.925*np.cos(ang);y=.925*np.sin(ang)
 ax.plot(np.cos(ang),np.sin(ang),color='#666',label='nominal hole diameter2')
 xx=np.clip(x,-.7,.7);ax.fill(xx,y,color='#8db4cf',alpha=.5,label='actual relieved disk')
 shift=d['pair_fit']['nominal_centered_diamond_relief'];ax.plot(xx+shift,y,color='#bd4a43',label=f'X limit {shift:.6f}')
 ax.set_aspect('equal');ax.set_xlabel('X / mm');ax.set_title('Clipped circle, not a rectangle');ax.legend(loc='upper center',bbox_to_anchor=(.5,-.20),fontsize=8)
 ax=axs[2];names=['Main/Audio','Mic'];y=[1,0]
 for yi,old,new in zip(y,[[.34,.66],[.4,.6]],[[.3,.7],[.36,.64]]):
  ax.plot(old,[yi+.08]*2,lw=8,color='#75a78b');ax.plot(new,[yi-.08]*2,lw=3,color='#bd4a43')
 ax.set_yticks(y,names);ax.set_xlim(.25,.75);ax.set_xlabel('shim thickness / mm');ax.set_title('New range needs stack/tool review')
 ax.text(.27,-.37,'Green: H13 geometry scope\nRed: +/-0.02 contact sensitivity',fontsize=9)
 fig.suptitle('H14 review: calculations are not physical first-article approval',fontsize=14)
 fig.tight_layout();fig.subplots_adjust(bottom=.27,top=.86)
 fig.savefig(M/'tolerance-review.png',dpi=150);fig.savefig(M/'tolerance-review.svg');plt.close(fig)

def check():
 checks=[]
 def ck(n,b,**detail):checks.append({'id':n,'passed':bool(b),**detail})
 d=read('mechanical/H14-manufacturing/dimensions.json');o=read('verification/h14/manufacturing/tolerance-stack-results.json')
 bom=read('mechanical/H14-manufacturing/procurement.json')
 src=read('verification/h14/manufacturing/sources/index.json')
 for row in src['sources']:
  if 'path' in row:ck('new_official_cache:'+row['path'],sha(ROOT/row['path'])==row['sha256'])
 for p in bom['purchase_candidates']:
  s=p['source'];ck('purchased_MPN_source:'+p['mpn'],sha(ROOT/s['path'])==s['sha256'])
  ck('quantity:'+p['mpn'],p['quantity_six_fixtures']==p['quantity_per_fixture']*6)
 ck('132_standard_hardware_items',sum(p['quantity_six_fixtures'] for p in bom['purchase_candidates'])==132)
 for p in (M/'drawings').glob('*.svg'):
  tree=ET.parse(p);ck('valid_svg:'+p.name,tree.getroot().tag.endswith('svg'))
 for c in d['cases']:
  for loc in c['locators']:
   ck('guide_endpoints:'+c['case_id']+str(loc['index']),abs(loc['guide_z_mm'][1]-loc['guide_z_mm'][0]-(18.9 if c['panel_size_mm'][2]==1 else 18.3))<1e-9)
  cc=next(a for a in o['fastener_cases'] if a['case_id']==c['case_id'])
  ck('shim_range_is_not_silently_accepted:'+c['case_id'],cc['shim_required_for_zero_nominal_compression'][0]<cc['shim_available_H13'][0] and cc['shim_status'].startswith('FAIL'))
 plan=read('mechanical/H14-manufacturing/correction-and-selection-plan.json')
 ck('all_supplier_answers_unknown',all(a['answer'] is None for a in plan['supplier_questionnaire']))
 ck('no_material_approval',all('candidate' in p for p in read('mechanical/H14-manufacturing/material-and-process-candidates.json')['parts']))
 summary={'status':'DOCUMENT_AND_SOURCE_CONSISTENCY_ONLY','checks':checks,'passed':sum(c['passed'] for c in checks),'count':len(checks),'all_pass':all(c['passed'] for c in checks),'physical_test_pass':False}
 write('verification/h14/manufacturing/final-document-check.json',summary)
 assert summary['all_pass']

def freeze():
 target=V/'delivery-manifest.json'
 if target.exists():raise SystemExit('Refuse overwrite frozen manifest')
 peer=ROOT/'verification/h14/independent/independent-review-manifest.json'
 if not peer.exists():raise SystemExit('Peer manifest not yet present; no freeze')
 info=read('verification/h14/manufacturing/document-consistency.json')
 review={'batch':'H14','status':'COMPLETE_DOCUMENT_REVIEW_WITH_OPEN_MANUFACTURING_GATES','entry':'requirements/h14-manufacturing.md',
  'CAD_changed':False,'six_fixtures':6,'review_drawings':8,'blank_measurements':168,
  'document_checks':{'passed':info['passed'],'count':info['count'],'scope':'source integrity and arithmetic only'},
  'manufacturing_status':'NOT_APPROVED_NOT_MEASURED',
  'open_gates':['Axial closure tolerances need measured selection','Two-pin NPTH contract/actual fit unknown; sensitivity negative','Shim/contact error range exceeds inherited scope','Actual thread flanks/tools/preload unqualified','Monolithic lower ESD stock thickness unconfirmed'],
  'outputs':{'dimensions':'mechanical/H14-manufacturing/dimensions.json','calculations':'verification/h14/manufacturing/tolerance-stack-results.json','selection':'mechanical/H14-manufacturing/correction-and-selection-plan.json','procurement':'mechanical/H14-manufacturing/procurement.json','first_article':'mechanical/H14-manufacturing/first-article-blank.json'},
  'independent_review':rec(peer),
  'preserved':'H13 original36 closed nominal interfaces, raw198/234 service representation failures and later bounded supplement remain unchanged; original34+8 manual acceptance IDs retained.',
  'next':'Confirm material/tool/NPTH contracts; machine one Mic first article and paired functional gauge; measure selection and strain/dust before other five.'}
 write('requirements/h14-manufacturing.json',review)
 old=read('verification/h13/fixtures/delivery-manifest.json')
 sources={a['path']:a for a in old['files']+old['source_bindings']}
 for p in ['verification/h13/fixtures/delivery-manifest.json','verification/h14/independent/independent-review-manifest.json']:
  sources[p]=rec(p)
 # New independent files are source-bound, not rewritten by the author.
 peerj=read(peer)
 for a in peerj.get('files',[]):sources[a['path']]=a
 paths=list(M.rglob('*'))+list(V.rglob('*'))+list((ROOT/'requirements').glob('h14-manufacturing.*'))
 files=[rec(p) for p in sorted(set(paths)) if p.is_file() and p!=target and '__pycache__' not in p.parts]
 for s in sources.values():assert sha(ROOT/s['path'])==s['sha256'],s['path']
 write(target,{'status':'FROZEN_REVIEW_NOT_MANUFACTURING_APPROVAL','entry':'requirements/h14-manufacturing.md','files':files,
   'file_count':len(files),'bytes':sum(x['bytes'] for x in files),'source_bindings':list(sources.values()),'source_path_base':'project-relative',
   'CAD_changed':False,'physical_manufacturing_pass':False})
 print(json.dumps({'path':target.relative_to(ROOT).as_posix(),'sha256':sha(target),'files':len(files),'sources':len(sources)}))

if __name__=='__main__':
 if '--freeze' in sys.argv:check();freeze()
 else:plot();check()
