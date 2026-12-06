from pathlib import Path
import subprocess,os,json,time,re
root=Path(__file__).resolve().parents[1];out=root/'apps/android/evidence/0.8C2A5';adb=[str(Path(os.environ['LOCALAPPDATA'])/'Android/Sdk/platform-tools/adb.exe'),'-s','emulator-5556'];pkg='cn.jingjing.workstation.dev';samples=[]
def run(*args):return subprocess.run(adb+list(args),check=True,capture_output=True).stdout.decode('utf-8',errors='replace')
assert run('shell','getprop','ro.hardware').strip()=='ranchu'
for i in range(20):
 run('shell','am','force-stop',pkg);started=time.perf_counter();launch=run('shell','am','start','-W','-a','android.intent.action.MAIN','-c','android.intent.category.LAUNCHER','-n',pkg+'/cn.jingjing.workstation.MainActivity');pid=run('shell','pidof',pkg).strip();assert pid.isdigit();phases={};deadline=time.monotonic()+60
 while 'home_animation_frame' not in phases and time.monotonic()<deadline:
  logs=run('logcat','-d','--pid='+pid,'-s','WhaleStartup:I','*:S');phases={k:int(v) for k,v in re.findall(r'WhaleStartup: ([a-z_]+)=(\d+)',logs)};time.sleep(.05)
 assert 'home_animation_frame' in phases,(pid,logs)
 samples.append({'index':i,'pid':pid,'phases':phases,'launch_output':launch,'observed_elapsed_ms':(time.perf_counter()-started)*1000});(out/'launcher-cold.json').write_text(json.dumps({'passed':i==19,'samples':samples,'scope':'Actual MAIN/LAUNCHER intent, force-stop before each launch. Phase clock from process start; animation callback precedes draw, not display-present measurement. No instrumentation. OS file cache retained.'},indent=2),encoding='utf-8');print(i,phases,flush=True)
run('shell','am','force-stop',pkg)
