from pathlib import Path
import subprocess,tarfile,tempfile,sqlite3,json,os
root=Path(__file__).resolve().parents[1];out=root/'apps/android/evidence/0.8C2A7';adb=str(Path(os.environ['LOCALAPPDATA'])/'Android/Sdk/platform-tools/adb.exe');base=[adb,'-s','emulator-5556'];pkg='cn.jingjing.workstation.dev';name='jingjing-foundation.db'
def run(*args):return subprocess.run(base+list(args),check=True,capture_output=True).stdout
assert run('shell','getprop','ro.hardware').strip()==b'ranchu'
run('shell','am','force-stop',pkg)
folder=Path(tempfile.mkdtemp(prefix='restore-',dir=out));old=folder/'before';old.mkdir()
for suffix in ['', '-wal','-shm']:
 r=subprocess.run(base+['exec-out','run-as',pkg,'cat','databases/'+name+suffix],capture_output=True)
 if r.returncode==0:(old/(name+suffix)).write_bytes(r.stdout)
c=sqlite3.connect(old/name);assert c.execute("select value from metadata where name='automation_test_profile'").fetchone()==('draft-tests',);c.close()
fixture=folder/'fixture';fixture.mkdir()
with tarfile.open(root/'apps/android/evidence/0.8C2A2/scale-final-database.tar') as t:
 for suffix in ['', '-wal','-shm']:(fixture/(name+suffix)).write_bytes(t.extractfile('databases/'+name+suffix).read())
c=sqlite3.connect(fixture/name);assert c.execute('select count(*) from records').fetchone()[0]==51001;assert c.execute("select value from metadata where name='automation_test_profile'").fetchone()==('draft-tests',);c.execute('pragma wal_checkpoint(TRUNCATE)');c.close()
run('push',str(fixture/name),'/data/local/tmp/c2a7-scale.db')
run('shell','run-as',pkg,'cp','/data/local/tmp/c2a7-scale.db','databases/'+name)
for suffix in ['-wal','-shm']:run('shell','run-as',pkg,'rm','-f','databases/'+name+suffix)
(out/'restore.json').write_text(json.dumps({'passed':True,'records':51001,'original_profile_backup':str(old),'fixture':str(fixture)},indent=2))
print('Restored guarded emulator fixture: 51001 records')
