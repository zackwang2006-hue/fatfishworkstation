"""Reproduce the selected no-bridge front from the recorded closed local repair.
Shoulder fragments 1/2 are retained separately and transferred to the arm owner.
This author-side selection does not replace independent interface verification.
"""
from pathlib import Path
import hashlib,shutil,json
import trimesh
D=Path(__file__).resolve().parents[1]
p=D/'joints/construction/H6_front_float64_tolerance_0.stl'
o=D/'joints/output/H6_front_dressed_roundtrip.stl'
expected='376f4de02859c3b006b624657c0db80a8e32278050da37ca0bc8c952b1769a5f'
def sha(x):return hashlib.sha256(x.read_bytes()).hexdigest()
assert sha(p)==expected,'Source differs from the reviewed local topology repair.'
if o.exists():assert sha(o)==expected,'Do not overwrite a different published candidate.'
else:shutil.copyfile(p,o)
m=trimesh.load_mesh(o,process=True)
assert m.is_volume and len(m.split(only_watertight=False))==1
print(json.dumps({'path':str(o),'sha256':sha(o),'faces':len(m.faces),'volume_mm3':float(m.volume),'closed_single':True,'independent_acceptance':False}))
