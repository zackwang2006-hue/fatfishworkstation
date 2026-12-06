"""Official pinned lwIP in a project-local override; never modifies H10 SDK."""
from pathlib import Path
import urllib.request,json,hashlib,tarfile,shutil,base64
R=Path(__file__).resolve().parent;P=R.parents[1];V=P/'verification/h14/firmware';T=R/'.tools';T.mkdir(exist_ok=True)
COMMIT='fd432e4ee2cfb7f7f1c7eb7227e0173412e7b84e'
BASE=R/'components/lwip';LOCK=V/'lwip-source-lock.json'
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
def get(url):
 return urllib.request.urlopen(urllib.request.Request(url,headers={'User-Agent':'H14-headless-source-lock'}),timeout=60).read()
if LOCK.is_file():
 d=json.loads(LOCK.read_text());errors=[f['path'] for f in d['files'] if not (P/f['path']).is_file() or sha(P/f['path'])!=f['sha256']]
 if errors:raise SystemExit('Existing lwIP override hash mismatch: '+repr(errors[:10]))
 print(json.dumps({'passed':True,'files':len(d['files']),'action':'verify existing project override'}));raise SystemExit()
gitlink=json.loads((V/'official/IDF-lwip-gitlink.json').read_text());assert gitlink['sha']==COMMIT
archive=T/('esp-lwip-'+COMMIT+'.tar.gz');url='https://codeload.github.com/espressif/esp-lwip/tar.gz/'+COMMIT
if not archive.exists():archive.write_bytes(get(url))
treebytes=get('https://api.github.com/repos/espressif/esp-lwip/git/trees/'+COMMIT+'?recursive=1');(V/'official/lwip-git-tree.json').write_bytes(treebytes)
tree=json.loads(treebytes);assert not tree['truncated']
if not BASE.exists():shutil.copytree(P/'firmware/H10-board/.tools/esp-idf-source/components/lwip',BASE)
dest=BASE/'lwip';dest.mkdir(exist_ok=True)
with tarfile.open(archive) as z:
 for member in z.getmembers():
  if not member.isfile():continue
  parts=Path(member.name).parts[1:]
  q=dest.joinpath(*parts).resolve();assert q.is_relative_to(dest.resolve())
  q.parent.mkdir(parents=True,exist_ok=True);q.write_bytes(z.extractfile(member).read())
verified=0;archive_omitted=[]
for row in tree['tree']:
 if row['type']!='blob':continue
 q=dest/row['path']
 if not q.is_file():
  # GitHub export-ignore omits some tracked metadata; restore exact official blob.
  blob=json.loads(get('https://api.github.com/repos/espressif/esp-lwip/git/blobs/'+row['sha']));assert blob['encoding']=='base64'
  q.parent.mkdir(parents=True,exist_ok=True);q.write_bytes(base64.b64decode(blob['content']));archive_omitted.append(row['path'])
 b=q.read_bytes();actual=hashlib.sha1(b'blob '+str(len(b)).encode()+b'\0'+b).hexdigest()
 assert actual==row['sha'],row['path'];verified+=1
files=[{'path':q.relative_to(P).as_posix(),'bytes':q.stat().st_size,'sha256':sha(q)} for q in sorted(BASE.rglob('*')) if q.is_file()]
d={'repository':'espressif/esp-lwip','commit':COMMIT,'IDF_commit':'8c19b156084a0753687347cca1f5355782893533','archive_url':url,'archive_sha256':sha(archive),'verified_official_git_blobs':verified,'export_ignored_restored_from_official_blob':archive_omitted,'scope':'H14 project override of exact IDF lwIP component plus pinned official submodule; H10 SDK read only','files':files}
LOCK.write_text(json.dumps(d,indent=2));print(json.dumps({'passed':True,'files':len(files),'verified_git_blobs':verified,'archive_bytes':archive.stat().st_size,'archive_sha256':sha(archive)}))
