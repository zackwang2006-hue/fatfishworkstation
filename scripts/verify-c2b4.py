"""Read-only release validation; only isolated fixtures are written. No installer/UI execution."""
import datetime,hashlib,ipaddress,json,os,re,shutil,subprocess,tempfile,zipfile
from pathlib import Path
from cryptography import x509
from cryptography.x509.oid import NameOID
from cryptography.hazmat.primitives import hashes,serialization
from cryptography.hazmat.primitives.asymmetric import rsa
ROOT=Path(__file__).resolve().parent.parent
OUT=ROOT/'ops/evidence/0.8C2B4';OUT.mkdir(exist_ok=True)
RUN=Path(tempfile.mkdtemp(prefix='b4-',dir=ROOT/'ops/evidence/private'))
def digest(p):
 h=hashlib.sha256()
 with p.open('rb') as f:
  for b in iter(lambda:f.read(1048576),b''):h.update(b)
 return h.hexdigest()
def run(args,cwd,log):
 r=subprocess.run([str(x) for x in args],cwd=cwd,capture_output=True,creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0),timeout=240)
 (OUT/log).write_bytes(r.stdout+r.stderr)
 assert r.returncode==0,log
 return r.stdout.decode('utf-8',errors='replace')
def safe(name):
 p=Path(name.replace('\\','/'));assert not p.is_absolute() and '..' not in p.parts and ':' not in name
 assert not any(x in name.lower() for x in ['.credentials.','.local.json','/secrets/','/evidence/','desktop.sqlite','jingjing.sqlite'])
report={'passed':False,'fixture':str(RUN),'nativeUiLaunched':False,'installerExecuted':False,'eightHourTestRun':False}
try:
 delivery=json.loads((ROOT/'ops/evidence/0.8C2B3/delivery.json').read_text())
 for a in delivery['artifacts']:assert digest(Path(a['path']))==a['sha256'],a['path']
 installer=Path(delivery['artifacts'][1]['path']);portable=Path(delivery['artifacts'][0]['path'])
 tool=ROOT/'ops/evidence/private/b4-tools/full/7z.exe';assert tool.is_file(),'official full 7-Zip console tool required'
 extracted=RUN/'installer';extracted.mkdir()
 run([tool,'x',installer,'-o'+str(extracted),'-y'],ROOT,'installer-extract.log')
 with zipfile.ZipFile(portable) as z:
  names=[n for n in z.namelist() if not n.endswith('/')]
  prefix=next(n[:-len('resources/app/package.json')] for n in names if n.endswith('resources/app/package.json'))
  expected=set()
  for name in names:
   relative=name[len(prefix):];safe(relative);expected.add(relative)
   p=extracted/relative;assert p.is_file(),relative
   h=hashlib.sha256()
   with z.open(name) as f:
    for b in iter(lambda:f.read(1048576),b''):h.update(b)
   assert digest(p)==h.hexdigest(),relative
  extras={p.relative_to(extracted).as_posix() for p in extracted.rglob('*') if p.is_file()}-expected
  assert extras<= {'$PLUGINSDIR/modern-wizard.bmp','uninstall.exe','Uninstall.exe'},extras
 for name,sha in delivery['sourceEntriesVerified'].items():
  source=ROOT/name.removeprefix('vendor/') if name.startswith('vendor/foundation/') else ROOT/'apps/windows'/name
  assert digest(source)==sha,name
  assert digest(extracted/'resources/app'/name)==sha,name
 report['installerFilesMatched']=len(expected);report['installerExtraFiles']=sorted(extras)
 server=Path(delivery['artifacts'][2]['path']);program=RUN/'server';program.mkdir()
 with zipfile.ZipFile(server) as z:
  manifest=json.loads(z.read('SHA256SUMS.json'));assert set(z.namelist())==set(manifest)|{'SHA256SUMS.json'}
  for name,sha in manifest.items():
   safe(name);assert hashlib.sha256(z.read(name)).hexdigest()==sha
   if name not in ['package.json','RUNBOOK.md']:assert digest(ROOT/name)==sha,name
  z.extractall(program)
 shutil.copytree(ROOT/'ops/tests',program/'ops/tests')
 private=program/'ops/evidence/private';private.mkdir(parents=True)
 key=rsa.generate_private_key(public_exponent=65537,key_size=2048);subject=x509.Name([x509.NameAttribute(NameOID.COMMON_NAME,'localhost')]);now=datetime.datetime.now(datetime.timezone.utc)
 cert=x509.CertificateBuilder().subject_name(subject).issuer_name(subject).public_key(key.public_key()).serial_number(x509.random_serial_number()).not_valid_before(now-datetime.timedelta(minutes=5)).not_valid_after(now+datetime.timedelta(days=2)).add_extension(x509.SubjectAlternativeName([x509.DNSName('localhost'),x509.IPAddress(ipaddress.ip_address('127.0.0.1'))]),False).sign(key,hashes.SHA256())
 (private/'test.crt').write_bytes(cert.public_bytes(serialization.Encoding.PEM));(private/'test.key').write_bytes(key.private_bytes(serialization.Encoding.PEM,serialization.PrivateFormat.PKCS8,serialization.NoEncryption()))
 tests=sorted((program/'ops/tests').glob('*.test.mjs'))
 tap=run(['node','--test','--test-concurrency=1','--test-reporter=tap',*tests],program,'packaged-ops.tap')
 count=int(re.search(r'^# tests (\d+)',tap,re.M)[1]);assert '# fail 0' in tap and count==33
 report.update(passed=True,packagedOpsTests=count,serverEntries=len(manifest),artifacts=delivery['artifacts'],toolSha256=digest(tool),toolSource='https://github.com/ip7z/7zip/releases/download/26.06/7z2606-x64.exe',sourceSha256=digest(Path(__file__)))
except Exception as e:
 report['error']=str(e);raise
finally:
 (OUT/'delivery.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8');print(json.dumps({k:v for k,v in report.items() if k!='artifacts'},ensure_ascii=False))
