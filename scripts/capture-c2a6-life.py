from pathlib import Path
import os,subprocess
adb=str(Path(os.environ['LOCALAPPDATA'])/'Android/Sdk/platform-tools/adb.exe')
r=subprocess.run([adb,'-s','emulator-5556','exec-out','run-as','cn.jingjing.workstation.dev','cat','files/life-performance.json'],capture_output=True,check=True)
Path('apps/android/evidence/0.8C2A6/life-performance.json').write_bytes(r.stdout)

for name in ['life-map.png']:
 r=subprocess.run([adb,'-s','emulator-5556','exec-out','run-as','cn.jingjing.workstation.dev','cat','files/'+name],capture_output=True,check=True)
 Path('apps/android/evidence/0.8C2A6',name).write_bytes(r.stdout)
