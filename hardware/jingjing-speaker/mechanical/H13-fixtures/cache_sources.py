"""Fetch only published vendor dimension references. No account/cart/contact calls."""
from pathlib import Path
import urllib.request,json,hashlib,datetime
P=Path(__file__).resolve().parents[2]
O=P/'verification/h13/fixtures/sources';O.mkdir(parents=True,exist_ok=True)
items=[
 ('Accu-SSCF-M3-30-A2.pdf','https://www.accu.co.uk/api/product-datasheet?id=642041'),
 ('Accu-SSCF-M3-10-A2.pdf','https://www.accu.co.uk/api/product-datasheet?id=3819'),
 ('Accu-HPN-M3-A2.pdf','https://www.accu.co.uk/api/product-datasheet?id=7888'),
 ('Accu-HPW-M3-A2.pdf','https://www.accu.co.uk/api/product-datasheet?id=72482'),
 ('Wera-05027103001.pdf','https://hybris-media.wera.de/download/pdfgenerator-datasheets/en/05027103001.pdf'),
 ('Wera-05028230001.pdf','https://hybris-media.wera.de/download/pdfgenerator-datasheets/en/05028230001.pdf'),
]
out=[]
for n,u in items:
 p=O/n
 try:
  b=urllib.request.urlopen(urllib.request.Request(u,headers={'User-Agent':'Mozilla/5.0'}),timeout=45).read()
  assert b.startswith(b'%PDF'),b[:40]
  p.write_bytes(b)
  out.append(dict(path=p.relative_to(P).as_posix(),url=u,sha256=hashlib.sha256(b).hexdigest(),bytes=len(b),fetched_utc=datetime.datetime.now(datetime.timezone.utc).isoformat(),primary_vendor=True))
 except Exception as e:out.append(dict(url=u,error=str(e)))
(O/'index.json').write_text(json.dumps({'sources':out,'availability':'Dimension/catalog references only. Dynamic product pages expose contradictory stock/status placeholders; no availability, quote or supplier approval inferred.'},indent=2),encoding='utf-8')
print(json.dumps(out,indent=2))
