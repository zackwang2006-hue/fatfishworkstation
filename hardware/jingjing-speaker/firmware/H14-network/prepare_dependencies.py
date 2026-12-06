"""Console-only dependency preparation using the existing read-only H10 toolchain.
Downloads component archives through the official IDF component manager only when absent.
This entry neither installs SDK/tools nor flashes a board.
"""
from pathlib import Path
import subprocess,sys,os
R=Path(__file__).resolve().parent
env=os.environ.copy();env['PYTHONDONTWRITEBYTECODE']='1'
for command in [[sys.executable,str(R/'prepare_lwip.py')],[sys.executable,str(R/'build_headless.py'),'reconfigure'],[sys.executable,str(R/'verify_dependencies.py')]]:
    subprocess.run(command,cwd=R,env=env,check=True,creationflags=subprocess.CREATE_NO_WINDOW)
