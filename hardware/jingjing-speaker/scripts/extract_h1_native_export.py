"""Extract verbatim native netlist and separately observed NC state from CLI evidence."""
from pathlib import Path
import argparse,json,hashlib
ROOT=Path(__file__).resolve().parents[1]
ap=argparse.ArgumentParser();ap.add_argument('evidence',type=Path);args=ap.parse_args()
record=json.loads(args.evidence.read_text(encoding='utf-8'))
assert record['returncode']==0 and record['result']['ok'] is True
r=record['result']['value'];board=r['board'];dest=ROOT/'verification/h1'
net=dest/(board+'-native-netlist.json');net.write_bytes(r['netlist'].encode('utf-8'))
sha=hashlib.sha256(net.read_bytes()).hexdigest()
flags={'board':board,'netlist_sha256':sha,'native_source_evidence':str(args.evidence.resolve()),'components':r['components']}
(dest/(board+'-nc-flags.json')).write_text(json.dumps(flags,ensure_ascii=False,indent=2),encoding='utf-8')
(dest/(board+'-schematic-drc.json')).write_text(json.dumps({'board':board,'netlist_sha256':sha,'source_evidence':str(args.evidence.resolve()),'violations':r['drc']},ensure_ascii=False,indent=2),encoding='utf-8')
print(json.dumps({'board':board,'components':len(r['components']),'netlist_sha256':sha,'drc_violations':len(r['drc'])}))
