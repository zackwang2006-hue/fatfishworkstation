"""Headless SVG rendering for eight H14 drawings; no UI or CAD writes."""
from pathlib import Path
import pymupdf, json, hashlib
from PIL import Image
root=Path(__file__).resolve().parents[2]
src=root/'mechanical/H14-manufacturing/drawings'
out=root/'verification/h14/manufacturing/rendered';out.mkdir(exist_ok=True)
rows=[]
for p in sorted(src.glob('*.svg')):
    doc=pymupdf.open(p); img=out/(p.stem+'.png')
    pix=doc[0].get_pixmap(matrix=pymupdf.Matrix(1.25,1.25));pix.save(img)
    rows.append({'source':p.relative_to(root).as_posix(),'source_sha256':hashlib.sha256(p.read_bytes()).hexdigest(),
                 'render':img.relative_to(root).as_posix(),'render_sha256':hashlib.sha256(img.read_bytes()).hexdigest(),
                 'width':pix.width,'height':pix.height,'pages':len(doc)})
for start in [0,4]:
    canvas=Image.new('RGB',(1600,1140),'#ccc')
    for i,row in enumerate(rows[start:start+4]):
        im=Image.open(root/row['render']).convert('RGB');im.thumbnail((800,570))
        canvas.paste(im,((i%2)*800,(i//2)*570))
    canvas.save(out/f'montage-{start//4+1}.png')
(out/'render-index.json').write_text(json.dumps({'renderer':'PyMuPDF SVG document renderer, headless','files':rows},indent=2),encoding='utf8')
print(f'Rendered {len(rows)} SVG drawings')
