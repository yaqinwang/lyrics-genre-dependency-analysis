from pathlib import Path
import subprocess,sys
R=Path(__file__).resolve().parent
for p in ['reproduce.py','analysis/revision/reproduce_revision.py','analysis/revision/reproduce_verified_diagnostics.py','analysis/revision/verify_manual_summary.py','analysis/revision/reproduce_eight_measure_sensitivity.py']:
 subprocess.run([sys.executable,'-B',str(R/p)],cwd=R.parent,check=True)
