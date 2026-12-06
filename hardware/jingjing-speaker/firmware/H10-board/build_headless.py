"""Build only, never flash/monitor/enumerate ports. Environment changes stay in child processes."""
from pathlib import Path
import os,subprocess,sys,json,hashlib,datetime,shutil
R=Path(__file__).resolve().parent;T=R/'.tools';V=R.parents[1]/'verification/h10/firmware'
sdk=T/'esp-idf-source';py=T/'python-env/Scripts/python.exe'
env=os.environ.copy();env.update(IDF_PATH=str(sdk),IDF_TOOLS_PATH=str(T/'idf-state'),IDF_PYTHON_ENV_PATH=str(T/'python-env'),IDF_COMPONENT_MANAGER='0',IDF_CCACHE_ENABLE='0',IDF_ENV_FPGA='0',PYTHONUTF8='1')
bins=[T/'python-env/Scripts',T/'ninja',T/'xtensa-esp-elf/xtensa-esp-elf/bin',T/'esp32ulp-elf/esp32ulp-elf/bin']
env['PATH']=os.pathsep.join(map(str,bins))+os.pathsep+env['PATH']
env['IDF_SKIP_CHECK_SUBMODULES']='1'
env['GIT_CEILING_DIRECTORIES']=str(T)
env['ESP_IDF_VERSION']='6.0.1'
env['ESP_ROM_ELF_DIR']=str(T/'esp-rom-elfs/esp-rom-elfs-20241011')
# codeload has no .git/version.txt; this generated version marker cannot alter SDK code.
(sdk/'version.txt').write_text('v6.0.1\n')
# Constraint copied from official URL; idf.py expects it in the private tools root.
(T/'idf-state').mkdir(exist_ok=True)
shutil.copy2(T/'espidf.constraints.v6.0.txt',T/'idf-state/espidf.constraints.v6.0.txt')
stamp=datetime.datetime.now(datetime.timezone.utc).strftime('%Y%m%dT%H%M%SZ')
def source_hashes():
    fs=[R/'CMakeLists.txt',R/'sdkconfig.defaults',R/'sdkconfig']
    fs+=list((R/'main').rglob('*'))+list((R/'components').rglob('*'))
    return {str(p.relative_to(R)).replace('\\','/'):hashlib.sha256(p.read_bytes()).hexdigest() for p in fs if p.is_file()}
before=source_hashes()
cmd=[str(py),str(sdk/'tools/idf.py'),'-B',str(R/'build'),'build']
log=V/(stamp+'-build.log')
with log.open('wb') as f:r=subprocess.run(cmd,cwd=R,env=env,stdout=f,stderr=subprocess.STDOUT,creationflags=subprocess.CREATE_NO_WINDOW)
after=source_hashes()
rec={'command':cmd,'cwd':str(R),'exit_code':r.returncode,'log':str(log.relative_to(R.parents[1])).replace('\\','/'),'global_environment_modified':False,'device_connected':False,'source_before':before,'source_after':after,'source_unchanged_during_build':before==after}
(V/(stamp+'-build-result.json')).write_text(json.dumps(rec,indent=2));print(json.dumps(rec),flush=True)
if r.returncode or before!=after:print(log.read_text(errors='replace')[-9000:]);sys.exit(r.returncode or 3)
out=V/'build-artifacts';out.mkdir(exist_ok=True)
for rel in ['jingjing_h10_board.elf','jingjing_h10_board.bin','jingjing_h10_board.map','bootloader/bootloader.bin','partition_table/partition-table.bin','flasher_args.json','project_description.json','config/sdkconfig.json']:
 p=R/'build'/rel;d=out/rel;d.parent.mkdir(parents=True,exist_ok=True);shutil.copy2(p,d)
print('Artifacts copied; no flash operation executed.',flush=True)
