from pathlib import Path
import os,subprocess,json
root=Path(__file__).resolve().parents[1];out=root/'apps/android/evidence/0.8C2A6';base=[str(Path(os.environ['LOCALAPPDATA'])/'Android/Sdk/platform-tools/adb.exe'),'-s','emulator-5556'];pkg='cn.jingjing.workstation.dev'
def run(*args):return subprocess.run(base+list(args),check=True,capture_output=True).stdout
run('shell','am','force-stop',pkg)
run('pull','/sdcard/Android/data/'+pkg+'/files/c2a6-scale/metrics.jsonl',str(out/'metrics-final.jsonl'))
run('pull','/sdcard/Android/data/'+pkg+'/files/c2a6-scale/frames.jsonl',str(out/'frames-final.jsonl'))
path=run('shell','pm','path',pkg).decode().strip().split(':',1)[1]
with (out/'installed-main.apk').open('wb') as f:subprocess.run(base+['exec-out','cat',path],stdout=f,check=True)
files=run('shell','run-as',pkg,'ls','databases').decode().splitlines();names=['databases/'+n for n in files if n in ['jingjing-foundation.db','jingjing-foundation.db-wal','jingjing-foundation.db-shm']];assert 'databases/jingjing-foundation.db' in names
with (out/'scale-final-database.tar').open('wb') as f:subprocess.run(base+['exec-out','run-as',pkg,'tar','-cf','-']+names,stdout=f,check=True)
print('Captured final metrics, installed APK, and isolated scale database')

