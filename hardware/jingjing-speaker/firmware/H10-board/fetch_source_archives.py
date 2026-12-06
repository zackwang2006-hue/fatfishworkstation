"""Fetch official fixed-commit source archives; verify every extracted Git blob."""
from pathlib import Path
import concurrent.futures,hashlib,json,tarfile,urllib.request,time,subprocess
R=Path(__file__).resolve().parent; T=R/'.tools'; V=R.parents[1]/'verification/h10/firmware'
COMMIT='8c19b156084a0753687347cca1f5355782893533'
def fetch(url,dest):
 for i in range(8):
  try:
   with urllib.request.urlopen(urllib.request.Request(url+('&' if '?' in url else '?')+'h10SDK='+str(i+1),headers={'User-Agent':'H10-headless-build'}),timeout=45) as r,dest.open('wb') as w:
    while True:
     b=r.read(1024*1024)
     if not b:break
     w.write(b)
   return
  except Exception as e: print(type(e).__name__,str(e),flush=True);time.sleep(2)
 raise RuntimeError(url)
def tree(repo,commit):
 p=V/(repo.split('/')[-1]+'-'+commit+'-tree.json')
 if repo=='espressif/esp-idf':
  if not (T/'esp-idf/.git').exists():
   subprocess.run(['git','-c','credential.helper=','-c','core.longpaths=true','clone','--no-checkout','--depth','1','--branch','v6.0.1','--filter=blob:none','https://github.com/espressif/esp-idf.git',str(T/'esp-idf')],check=True)
  rows=subprocess.check_output(['git','ls-tree','-r',commit],cwd=T/'esp-idf').decode().splitlines()
  entries=[]
  for line in rows:
   meta,path=line.split('\t',1);mode,kind,sha=meta.split();entries.append({'mode':mode,'type':kind,'sha':sha,'path':path})
  p.write_text(json.dumps({'tree':entries}));return entries
 if not p.exists() or not p.stat().st_size:fetch('https://api.github.com/repos/'+repo+'/git/trees/'+commit+'?recursive=1',p)
 return json.loads(p.read_text())['tree']
def archive(repo,commit,dest):
 entries=tree(repo,commit); a=T/(repo.split('/')[-1]+'-'+commit+'.tar.gz')
 if not a.exists() or not a.stat().st_size:fetch('https://codeload.github.com/'+repo+'/tar.gz/'+commit,a)
 with tarfile.open(a) as z:
  prefix=z.getmembers()[0].name+'/'
  for m in z.getmembers():
   if not m.isfile():continue
   rel=m.name.removeprefix(prefix)
   p=dest/rel
   assert p.resolve().is_relative_to(dest.resolve())
   p.parent.mkdir(parents=True,exist_ok=True);p.write_bytes(z.extractfile(m).read())
 checked=0
 for e in entries:
  if e['type']!='blob' or e.get('mode')=='120000':continue
  p=dest/e['path']; b=p.read_bytes()
  assert hashlib.sha1(b'blob '+str(len(b)).encode()+b'\0'+b).hexdigest()==e['sha'],e['path']
  checked+=1
 print(repo,'verified',checked,'Git blobs',flush=True)
 return {'repository':repo,'commit':commit,'archive_sha256':hashlib.sha256(a.read_bytes()).hexdigest(),'verified_git_blobs':checked,'path':str(dest)},entries
sdk=T/'esp-idf-source'
rec,entries=archive('espressif/esp-idf',COMMIT,sdk); records=[rec]
# Only submodules required by the deliberately minimal non-network board image.
repos={'components/heap/tlsf':'espressif/tlsf','components/mbedtls/mbedtls':'espressif/mbedtls','components/bootloader/subproject/components/micro-ecc/micro-ecc':'kmackay/micro-ecc'}
for path,repo in repos.items():
 e=next(x for x in entries if x['path']==path); rec,_=archive(repo,e['sha'],sdk/path);records.append(rec)
(V/'sdk-source-lock.json').write_text(json.dumps({'records':records,'scope':'official commit archive plus minimal build submodules; all ordinary files checked against Git blob SHA1'},indent=2))
print('SDK READY',flush=True)
