from pathlib import Path
import subprocess,sys
S=Path(__file__).resolve().parent
for name in ['make_inputs.py','run_runtime.py','check_runtime.py','compare_policy.py','run_thermal.py','generate_gaussian.py','check_gaussian_target.py','check_grid_target.py','make_figure.py','audit.py']:
 subprocess.run([sys.executable,str(S/name)],check=True)
