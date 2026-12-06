"""Extract saved/reopened editor netlists and NC flags without replacing H1 evidence."""
from pathlib import Path
import argparse, hashlib, json
ROOT=Path(__file__).resolve().parents[1]
ap=argparse.ArgumentParser();ap.add_argument('evidence',type=Path);args=ap.parse_args()
record=json.loads(args.evidence.read_text(encoding='utf-8'))
assert record['returncode']==0 and record['result']['ok'] is True
dest=ROOT/'verification/h1'
for b in record['result']['value']['boards']:
    name=b['board'];net=dest/(name+'-reopened-netlist.json')
    # This is native JSON with equivalent ASCII escapes for safe CLI transport.
    net.write_bytes(b['netlist'].encode('utf-8'))
    flags={'board':name,'netlist_sha256':hashlib.sha256(net.read_bytes()).hexdigest(),
           'native_source_evidence':str(args.evidence.resolve()),
           'native_source_sha256':hashlib.sha256(args.evidence.read_bytes()).hexdigest(),
           'transport':'Non-ASCII JSON characters escaped before native CLI transport; parsed content unchanged',
           'components':b['schematicComponents']}
    (dest/(name+'-reopened-nc-flags.json')).write_text(json.dumps(flags,ensure_ascii=False,indent=2),encoding='utf-8')
    print(name,flags['netlist_sha256'])
