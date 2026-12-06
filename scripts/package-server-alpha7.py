import datetime,hashlib,ipaddress,json,re,shutil,subprocess,tempfile,zipfile
from pathlib import Path
from cryptography import x509
from cryptography.x509.oid import NameOID
from cryptography.hazmat.primitives import hashes,serialization
from cryptography.hazmat.primitives.asymmetric import rsa
ROOT=Path(__file__).resolve().parent.parent
OUT=ROOT/'ops/evidence/server-alpha7';OUT.mkdir(exist_ok=True)
stage=Path(tempfile.mkdtemp(prefix='alpha7-',dir=ROOT/'ops/evidence/private'))
old=ROOT/'ops/dist/jingjing-server-0.8.0-alpha.2.zip'
with zipfile.ZipFile(old) as z:
 manifest=json.loads(z.read('SHA256SUMS.json'))
 entries={name:(ROOT/name).read_bytes() if name not in ['package.json','RUNBOOK.md'] else z.read(name) for name in manifest}
package=json.loads(entries['package.json']);package['version']='0.8.0-alpha.7';entries['package.json']=(json.dumps(package,indent=2)+'\n').encode()
for path in (ROOT/'apps/web-demo').iterdir():
 if path.is_file() and path.suffix in ['.mjs','.js','.css','.html','.md','.conf','.service'] and not path.name.endswith('.test.mjs'):entries[path.relative_to(ROOT).as_posix()]=path.read_bytes()
queue=[ROOT/'apps/windows/controller.mjs',ROOT/'apps/windows/attachment-library.mjs'];seen=set()
while queue:
 path=queue.pop().resolve()
 if path in seen:continue
 seen.add(path);entries[path.relative_to(ROOT).as_posix()]=path.read_bytes()
 for name in re.findall(r"from\s+['\"]([^'\"]+)['\"]",path.read_text(encoding='utf-8')):
  if name.startswith('.'):queue.append(path.parent/name)
for directory in ['apps/windows/ui','foundation/client','apps/windows/assets/avatar','apps/windows/assets/avatar-runtime']:
 for path in (ROOT/directory).rglob('*'):
  if path.is_file() and not path.name.endswith('.test.mjs'):entries[path.relative_to(ROOT).as_posix()]=path.read_bytes()
for name in ['apps/windows/assets/icon.png','apps/windows/assets/avatar-provenance.json']:entries[name]=(ROOT/name).read_bytes()

manifest={name:hashlib.sha256(data).hexdigest() for name,data in entries.items()}
entries['SHA256SUMS.json']=json.dumps(manifest,indent=2).encode()
artifact=ROOT/'ops/dist/jingjing-server-0.8.0-alpha.7.zip'
assert not artifact.exists(),'Do not overwrite an existing release'
with zipfile.ZipFile(artifact,'w',zipfile.ZIP_DEFLATED) as z:
 for name,data in entries.items():z.writestr(name,data)
program=stage/'program'
with zipfile.ZipFile(artifact) as z:
 assert z.testzip() is None
 for name,sha in manifest.items():assert hashlib.sha256(z.read(name)).hexdigest()==sha
 z.extractall(program)
shutil.copytree(ROOT/'ops/tests',program/'ops/tests')
private=program/'ops/evidence/private';private.mkdir(parents=True)
key=rsa.generate_private_key(public_exponent=65537,key_size=2048);subject=x509.Name([x509.NameAttribute(NameOID.COMMON_NAME,'localhost')]);now=datetime.datetime.now(datetime.timezone.utc)
cert=x509.CertificateBuilder().subject_name(subject).issuer_name(subject).public_key(key.public_key()).serial_number(x509.random_serial_number()).not_valid_before(now-datetime.timedelta(minutes=5)).not_valid_after(now+datetime.timedelta(days=2)).add_extension(x509.SubjectAlternativeName([x509.DNSName('localhost'),x509.IPAddress(ipaddress.ip_address('127.0.0.1'))]),False).sign(key,hashes.SHA256())
(private/'test.crt').write_bytes(cert.public_bytes(serialization.Encoding.PEM));(private/'test.key').write_bytes(key.private_bytes(serialization.Encoding.PEM,serialization.PrivateFormat.PKCS8,serialization.NoEncryption()))
result=subprocess.run(['node','--test','--test-concurrency=1','--test-reporter=tap',*map(str,sorted((program/'ops/tests').glob('*.test.mjs')))],cwd=program,capture_output=True,creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0),timeout=240)
(OUT/'packaged-ops.tap').write_bytes(result.stdout+result.stderr)
report={'passed':result.returncode==0,'artifact':str(artifact),'sha256':hashlib.sha256(artifact.read_bytes()).hexdigest(),'entries':len(manifest),'tests':int(re.search(rb'# tests (\d+)',result.stdout)[1]),'fixture':str(stage),'native_ui':False,'credentials_included':False}
(OUT/'delivery.json').write_text(json.dumps(report,indent=2),encoding='utf-8');print(json.dumps(report));assert report['passed']
