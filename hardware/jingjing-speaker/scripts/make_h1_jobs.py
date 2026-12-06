"""Produce reviewable native placement/wiring jobs from versioned electrical input.

Jobs are generated before execution; this script never launches an editor.
"""
from pathlib import Path
import argparse,json,hashlib,collections

ROOT=Path(__file__).resolve().parents[1]
ap=argparse.ArgumentParser();ap.add_argument('input',type=Path);ap.add_argument('--board',required=True)
args=ap.parse_args()
design=json.loads(args.input.read_text(encoding='utf-8'))
cache=json.loads((ROOT/'verification/h1/library-device-cache.json').read_text(encoding='utf-8'))
components=design['components']
assert len({c['ref'] for c in components})==len(components),'Duplicate designators'
missing=sorted({c.get('code') for c in components if c.get('code') not in cache},key=str)
if missing:raise SystemExit('Missing native device cache: '+str(missing))
for c in components:
 assert set(c['pins']).isdisjoint(map(str,c.get('nc_pins',[]))),c['ref']
 assert all(isinstance(v,str) and v for v in c['pins'].values()),c['ref']
groups=collections.OrderedDict()
for c in components:groups.setdefault(c.get('group','Circuit'),[]).append(c)
outdir=ROOT/'verification/h1/jobs'/args.board
outdir.mkdir(parents=True,exist_ok=True)
pages=[]
for group,parts in groups.items():
 large=[p for p in parts if len(p['pins'])+len(p.get('nc_pins',[]))>=14]
 small=[p for p in parts if p not in large]
 chunks=[]
 for big in large:
  chunks.append(([big]+small[:8],True));small=small[8:]
 while small:
  chunks.append((small[:9],False));small=small[9:]
 for num,(chunk,has_large) in enumerate(chunks,1):
  name=args.board+'_'+''.join(x if x.isalnum() else '_' for x in group)+f'_{num:02}'
  arranged=[]
  for i,original in enumerate(chunk):
   part=dict(original)
   if has_large and i==0:x,y=300,450
   elif has_large:
    j=i-1;x,y=700+(j%2)*300,650-(j//2)*160
   else:x,y=220+(i%3)*370,650-(i//3)*230
   part.update(x=x,y=y);arranged.append(part)
  spec={'board':args.board,'page':name,'components':arranged,
        'source':str(args.input.resolve()),'source_sha256':hashlib.sha256(args.input.read_bytes()).hexdigest()}
  selected={c['code']:cache[c['code']] for c in chunk}
  prefix='const SPEC='+json.dumps(spec,ensure_ascii=False)+';\n'
  place=prefix+'const DEVICES='+json.dumps(selected,ensure_ascii=False)+';\n'+(ROOT/'scripts/h1_place_page.js').read_text(encoding='utf-8')
  wire=prefix+(ROOT/'scripts/h1_wire_page.js').read_text(encoding='utf-8')
  (outdir/(name+'-place.js')).write_text(place,encoding='utf-8')
  (outdir/(name+'-wire.js')).write_text(wire,encoding='utf-8')
  pages.append(spec)
manifest={'board':args.board,'source':str(args.input),'source_sha256':hashlib.sha256(args.input.read_bytes()).hexdigest(),'component_count':len(components),'pages':pages}
(outdir/'job-manifest.json').write_text(json.dumps(manifest,ensure_ascii=False,indent=2),encoding='utf-8')
print(json.dumps({'pages':len(pages),'components':len(components),'directory':str(outdir)},ensure_ascii=False))
