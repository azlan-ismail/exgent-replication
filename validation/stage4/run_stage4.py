"""Re-execute Stage 4 in place. Use a fresh checkout to retain published evidence."""
from pathlib import Path
import subprocess,sys
S=Path(__file__).resolve().parent
for script in ['run_runtime.py','check_runtime.py','compare_policy.py','run_mdp.py','check_target.py','run_external.py','check_sensitivity.py','run_sensitivity.py','make_outputs.py','audit.py']:
    print('Running',script,flush=True)
    subprocess.run([sys.executable,str(S/script)],check=True)
