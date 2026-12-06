"""Reuse the recorded export audit with explicit R3e names and texture checks.
The R3d script and its failed outputs remain unchanged as iteration evidence.
"""
from pathlib import Path
ROOT=Path(__file__).resolve().parent
code=(ROOT/'export_and_verify.py').read_text(encoding='utf-8')
changes=[
 ("PRE=ROOT/'preview-final'", "PRE=ROOT/'preview-R3e-final'"),
 ("Jingjing_H1R3_face_candidate", "Jingjing_H1R3e_face_candidate"),
 ("H1R3_face_", "H1R3e_face_"),
 ("final-export-audit.json", "R3e-final-export-audit.json"),
 ("assert prims and all('COLOR_0' in p['attributes'] for p in prims);unlit.append({'material':name,'unlit_verified':True,'vertex_COLOR_0_verified':True,'primitive_count':len(prims)})", "assert prims\n if name=='H1R3_Painted_Skin':\n  assert all('COLOR_0' in p['attributes'] for p in prims);details={'vertex_COLOR_0_verified':True}\n else:\n  assert 'baseColorTexture' in mat['pbrMetallicRoughness'];assert all('TEXCOORD_0' in p['attributes'] for p in prims);details={'fine_UV_texture_verified':True,'alphaMode':mat.get('alphaMode','OPAQUE')}\n unlit.append({'material':name,'unlit_verified':True,'primitive_count':len(prims),**details})"),
 ("'status':'GEOMETRY_EXPORT_CHECKS_PASS_FACE_AND_BODY_APPEARANCE_NOT_ACCEPTED'", "'status':'R3E_GEOMETRY_EXPORT_CHECKS_PASS_FACE_AND_BODY_APPEARANCE_NOT_ACCEPTED'"),
 ("FACE_FINAL_EXPORT_AND_CHECKS_PASS", "R3E_FINAL_EXPORT_AND_CHECKS_PASS"),
]
for before,after in changes:
 assert before in code,before
 code=code.replace(before,after)
exec(compile(code,str(ROOT/'export_and_verify.py'),'exec'))
