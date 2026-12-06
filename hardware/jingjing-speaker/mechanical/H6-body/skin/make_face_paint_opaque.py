"""Bake the existing material's alpha-over-warm-skin mix into an interoperable RGB texture.
No drawing, retouching, new face geometry or facial restyling.
"""
from pathlib import Path
from PIL import Image
import numpy as np,json,hashlib
R=Path(__file__).resolve().parent;src=R/'output/H6_original_visible_face_paint.png';dst=R/'output/H6_original_face_paint_opaque.png';a=np.asarray(Image.open(src).convert('RGBA'),dtype=np.float64)/255
def linear(x):return np.where(x<=.04045,x/12.92,((x+.055)/1.055)**2.4)
def srgb(x):return np.where(x<=.0031308,x*12.92,1.055*x**(1/2.4)-.055)
c=linear(a[:,:,:3])*a[:,:,3:4]+np.array([.985,.915,.865])*(1-a[:,:,3:4]);out=np.clip(np.round(srgb(c)*255),0,255).astype(np.uint8);Image.fromarray(out,'RGB').save(dst)
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest();(R/'evidence/opaque-face-paint-equivalence.json').write_text(json.dumps({'source':str(src.relative_to(R)),'source_sha256':sha(src),'output':str(dst.relative_to(R)),'sha256':sha(dst),'operation':'Exact existing linear-RGB alpha mix with(.985,.915,.865)skin background, encoded to8-bit sRGB; direct texture-color output gives glTF KHR_materials_unlit compatibility.','facial_geometry_or_features_changed':False,'maximum_8bit_encoding_quantization_per_channel':.5/255,'no_artist_skin_overlay':True},indent=2));print(sha(dst))
