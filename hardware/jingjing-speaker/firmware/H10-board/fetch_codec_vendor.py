"""Pinned official ESP-ADF component; Git blob integrity for every vendored file."""
from pathlib import Path
import urllib.request,json,hashlib,time,concurrent.futures
R=Path(__file__).resolve().parent;V=R.parents[1]/'verification/h10/firmware'
C='af7b72fb2b73d4f513d3cede01c13518ab216735';PREFIX='components/esp_codec_dev/'
def get(u):
 for n in range(12):
  try:
   with urllib.request.urlopen(urllib.request.Request(u+('&' if '?' in u else '?')+'h10='+str(n),headers={'User-Agent':'H10-headless-build'}),timeout=40) as r:return r.read()
  except Exception as e:time.sleep(1)
 raise RuntimeError(u)
listing=json.loads(get(f'https://api.github.com/repos/espressif/esp-adf/contents/components?ref={C}'))
tree_sha=next(x['sha'] for x in listing if x['name']=='esp_codec_dev')
tree=json.loads(get(f'https://api.github.com/repos/espressif/esp-adf/git/trees/{tree_sha}?recursive=1'))['tree']
def one(e):
 p=R/PREFIX/e['path'];p.parent.mkdir(parents=True,exist_ok=True)
 b=p.read_bytes() if p.exists() else b''
 def good(b):return hashlib.sha1(b'blob '+str(len(b)).encode()+b'\0'+b).hexdigest()==e['sha']
 if not good(b):b=get(f'https://raw.githubusercontent.com/espressif/esp-adf/{C}/{PREFIX}{e["path"]}');assert good(b),e['path'];p.write_bytes(b)
 return {'path':str(p.relative_to(R)).replace('\\','/'),'sha256':hashlib.sha256(b).hexdigest(),'git_blob_sha1':e['sha']}
entries=[x for x in tree if x['type']=='blob' and not x['path'].startswith(('test_apps/','test/','docs/'))]
with concurrent.futures.ThreadPoolExecutor(max_workers=8) as pool:files=list(pool.map(one,entries))
(V/'codec-vendor-lock.json').write_text(json.dumps({'repository':'https://github.com/espressif/esp-adf','commit':C,'component':'esp_codec_dev','component_declared_version':'1.6.2','files':files},indent=2))
print('Verified codec files',len(files),flush=True)
