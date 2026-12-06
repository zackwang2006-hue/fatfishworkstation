"""Official Espressif release mirror; resumable bounded chunks, upstream SHA mandatory."""
from pathlib import Path
import concurrent.futures,hashlib,json,urllib.request,zipfile,tarfile,time
R=Path(__file__).resolve().parent;T=R/'.tools';V=R.parents[1]/'verification/h10/firmware'
meta=json.loads((V/'official-tools-v6.0.1.json').read_text())
def one_tool(name):
 t=next(x for x in meta['tools'] if x['name']==name);v=next(x for x in t['versions'] if x['status']=='recommended');d=v.get('win64',v.get('any'))
 url=d['url'].replace('https://github.com/','https://dl.espressif.com/github_assets/')
 archive=T/Path(d['url']).name;parts=T/(name+'-chunks');parts.mkdir(exist_ok=True)
 size=d['size'];chunk=4*1024*1024
 def piece(start):
  end=min(size,start+chunk);f=parts/f'{start:012d}.part';got=f.stat().st_size if f.exists() else 0
  if got>end-start:raise RuntimeError('oversized chunk')
  retries=0
  while got<end-start:
   try:
    # A unique range query prevents intermediary caches replaying another Range response.
    req=urllib.request.Request(url+f'?h10range={start+got}-{end-1}',headers={'User-Agent':'H10-headless-build','Range':f'bytes={start+got}-{end-1}'})
    with urllib.request.urlopen(req,timeout=45) as r:
     assert r.status==206 and r.headers['Content-Range'].startswith(f'bytes {start+got}-')
     with f.open('ab') as w:
      while True:
       b=r.read(min(1024*1024,end-start-got))
       if not b:break
       w.write(b);got+=len(b)
       if got==end-start:break
    retries+=1
   except Exception:
    retries+=1;time.sleep(min(retries,3))
   if retries>15:raise RuntimeError(f'download retries exhausted {name} at {start+got}')
  return f
 if not archive.exists():
  with concurrent.futures.ThreadPoolExecutor(max_workers=8) as pool:fs=list(pool.map(piece,range(0,size,chunk)))
  partial=archive.with_suffix('.joining')
  with partial.open('wb') as w:
   for f in fs:w.write(f.read_bytes())
  partial.rename(archive)
 h=hashlib.sha256(archive.read_bytes()).hexdigest();assert h==d['sha256'],name+' SHA mismatch'
 dest=T/name;dest.mkdir(exist_ok=True)
 if not (dest/'.complete').exists():
  if archive.suffix=='.zip':
   with zipfile.ZipFile(archive) as z:
    assert z.testzip() is None
    for n in z.namelist():assert (dest/n).resolve().is_relative_to(dest.resolve())
    z.extractall(dest)
  else:
   with tarfile.open(archive) as z:z.extractall(dest,filter='data')
  (dest/'.complete').write_text(h)
 print('SHA verified/extracted',name,flush=True)
 return {'name':name,'version':v['name'],'upstream_url':d['url'],'official_mirror_url':url,'sha256':h,'size':size}
records=[one_tool(n) for n in ['xtensa-esp-elf','esp32ulp-elf','ninja','esp-rom-elfs']]
(V/'portable-tools-verified.json').write_text(json.dumps({'records':records,'upstream_metadata_sha256':hashlib.sha256((V/'official-tools-v6.0.1.json').read_bytes()).hexdigest()},indent=2))
