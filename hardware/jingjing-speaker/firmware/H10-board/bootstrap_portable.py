"""Current preparation entry: pinned official sources; local tools; isolated Python.
No GUI/installers/global PATH modifications. Never flash/monitor/scan serial.
"""
from pathlib import Path
import concurrent.futures,subprocess,sys,os,shutil
R=Path(__file__).resolve().parent;T=R/'.tools';V=R.parents[1]/'verification/h10/firmware'
T.mkdir(exist_ok=True)
def run(args):
    env=os.environ.copy();env.update(GIT_TERMINAL_PROMPT='0',GCM_INTERACTIVE='Never',PYTHONUTF8='1')
    r=subprocess.run(list(map(str,args)),cwd=R,env=env,creationflags=subprocess.CREATE_NO_WINDOW if os.name=='nt' else 0)
    if r.returncode:raise RuntimeError(f'exit {r.returncode}: {args}')
with concurrent.futures.ThreadPoolExecutor(max_workers=3) as pool:
    jobs=[pool.submit(run,[sys.executable,R/name]) for name in ('download_tools_ranged.py','fetch_source_archives.py','fetch_codec_vendor.py')]
    for j in jobs:j.result()
venv=T/'python-env';py=venv/'Scripts/python.exe'
if not py.exists():run([sys.executable,'-m','venv',venv])
shutil.copy2(V/'espidf.constraints.v6.0.txt',T/'espidf.constraints.v6.0.txt')
lock=V/'python-requirements.lock.txt'
if not lock.exists():raise RuntimeError('Delivered Python dependency lock missing')
run([py,'-m','pip','--isolated','install','--index-url','https://pypi.org/simple','--require-hashes','-r',lock,
     '--cache-dir',T/'pip-cache','--log',T/'python-reproduction-install.log'])
print('Verified portable SDK/compiler and Python prepared. Run build_headless.py; no device action.',flush=True)
