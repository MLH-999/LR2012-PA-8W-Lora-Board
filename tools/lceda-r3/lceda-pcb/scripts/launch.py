"""Launcher for an environment with dependencies installed. No global environment changes or network installs."""
import sys,subprocess,os,hashlib,shutil,runpy,platform
from pathlib import Path
base=Path(__file__).resolve().parent.parent
modes={'test301':'../tests/test_rc301.py','screen':'screen.py','pcb':'pcb.py','project':'project.py','readback':'readback.py','test':'../tests/test_pcb.py','test30':'../tests/test_rc30.py'}
modes.update(cluster='cluster.py',test302='../tests/test_rc302.py',summary='summary.py')
modes.update(outline='outline.py',test302r1='../tests/test_rc302r1.py')
modes.update(nudge='nudge.py',rescue='rescue.py')
if len(sys.argv)<2 or sys.argv[1] not in modes:
    sys.exit('Run from lceda-pcb: run.cmd pcb demo --out runs/demo01   or   run.cmd test')
def deps():
    try:
        import numpy,shapely
        if hasattr(shapely,'contains_xy'):return
    except ImportError:pass
    sys.exit('Install requirements.txt with Python 3.10+ to use NumPy and Shapely >=2.')
deps()
mode=sys.argv.pop(1)
script=(base/'scripts'/modes[mode]).resolve()
sys.argv[0]=str(script)
runpy.run_path(str(script),run_name='__main__')
