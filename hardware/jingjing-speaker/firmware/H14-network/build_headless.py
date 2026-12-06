"""H14 build only; H10 portable SDK/Python/compiler are read-only dependencies."""
from pathlib import Path
import os,subprocess,sys,json,hashlib,datetime,shutil
R=Path(__file__).resolve().parent;P=R.parents[1];V=P/'verification/h14/firmware';T=R/'.tools';T.mkdir(exist_ok=True)
OLD=Path(os.environ.get('H14_PORTABLE_TOOLS',str(R.parent/'H10-board/.tools'))).resolve();sdk=OLD/'esp-idf-source';py=OLD/'python-env/Scripts/python.exe'
args=sys.argv[1:] or ['build']
if len(args)!=1 or args[0] not in ['build','reconfigure','size']:
 raise SystemExit('Only build, reconfigure and size are allowed; this entry never flashes or opens a monitor.')
for required in [sdk/'version.txt',py,OLD/'ninja/ninja.exe',OLD/'xtensa-esp-elf/xtensa-esp-elf/bin/xtensa-esp32s3-elf-gcc.exe']:
 if not required.is_file():raise SystemExit('Missing read-only portable prerequisite: '+str(required))
env=os.environ.copy();env.update(IDF_PATH=str(sdk),IDF_TOOLS_PATH=str(T/'idf-state'),IDF_PYTHON_ENV_PATH=str(OLD/'python-env'),IDF_COMPONENT_MANAGER='1',IDF_CCACHE_ENABLE='0',PYTHONUTF8='1',PYTHONDONTWRITEBYTECODE='1',IDF_SKIP_CHECK_SUBMODULES='1',GIT_CEILING_DIRECTORIES=str(OLD),ESP_IDF_VERSION='6.0.1',ESP_ROM_ELF_DIR=str(OLD/'esp-rom-elfs/esp-rom-elfs-20241011'),IDF_COMPONENT_CACHE_PATH=str(T/'component-cache'),GIT_TERMINAL_PROMPT='0',GCM_INTERACTIVE='Never')
env['PATH']=os.pathsep.join(str(OLD/x) for x in ['python-env/Scripts','ninja','xtensa-esp-elf/xtensa-esp-elf/bin','esp32ulp-elf/esp32ulp-elf/bin'])+os.pathsep+env['PATH']
(T/'idf-state').mkdir(exist_ok=True);shutil.copy2(P/'verification/h10/firmware/espidf.constraints.v6.0.txt',T/'idf-state/espidf.constraints.v6.0.txt')
stamp=datetime.datetime.now(datetime.timezone.utc).strftime('%Y%m%dT%H%M%SZ')
def source_hashes():
 fs=[R/'CMakeLists.txt',R/'sdkconfig.defaults',R/'sdkconfig',R/'partitions.csv',R/'dependencies.lock']
 for folder in ['main','components','managed_components']:fs+=list((R/folder).rglob('*'))
 return {str(p.relative_to(R)).replace('\\','/'):hashlib.sha256(p.read_bytes()).hexdigest() for p in fs if p.is_file()}
before=source_hashes();cmd=[str(py),str(sdk/'tools/idf.py'),'-B',str(R/'build'),*args];log=V/(stamp+'-build.log')
with log.open('wb') as f:r=subprocess.run(cmd,cwd=R,env=env,stdout=f,stderr=subprocess.STDOUT,creationflags=subprocess.CREATE_NO_WINDOW)
after=source_hashes();rec={'command':cmd,'exit_code':r.returncode,'log':str(log.relative_to(P)).replace('\\','/'),'source_before':before,'source_after':after,'source_unchanged_during_build':before==after,'H10_toolchain_read_only':True,'no_device_action':True}
(V/(stamp+'-build-result.json')).write_text(json.dumps(rec,indent=2),encoding='utf-8');print(json.dumps({k:v for k,v in rec.items() if not k.startswith('source_')}),flush=True)
if r.returncode:print(log.read_text(encoding='utf-8',errors='replace')[-7000:]);sys.exit(r.returncode)
if 'build' in cmd:
 out=V/'build-artifacts';out.mkdir(exist_ok=True)
 for rel in ['jingjing_h14_network.elf','jingjing_h14_network.bin','jingjing_h14_network.map','bootloader/bootloader.bin','partition_table/partition-table.bin','srmodels/srmodels.bin','flasher_args.json','project_description.json','config/sdkconfig.json']:
  p=R/'build'/rel
  if p.exists():d=out/rel;d.parent.mkdir(parents=True,exist_ok=True);shutil.copy2(p,d)
 print('H14 artifacts copied; no flash or serial operation.',flush=True)
