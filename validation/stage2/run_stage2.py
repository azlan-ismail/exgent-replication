"""Run from repository root after validation/bootstrap.py. Does not rerun Stage 1."""
from pathlib import Path
import subprocess,sys
S=Path(__file__).resolve().parent
for name in ['bootstrap_runtime.py','check_source.py','home_diagnosis.py','run_runtime.py','check_runtime.py','check_observations.py','check_kernel.py','test_contract.py','run_heldout.py','retry_n4.py']:
 subprocess.run([sys.executable,str(S/name)],check=True)

for n,dt,tag in [(1,1.5,'kernel_N1'),(2,.75,'kernel_N2_fine')]:
 subprocess.run([sys.executable,str(S/'check_kernel.py'),'--N',str(n),'--DT',str(dt),'--model',str(S/f'results/heldout/N{n}_DT{dt}/model.sm'),'--tag',tag],check=True)
subprocess.run([sys.executable,str(S/'generate_home.py'),'--out',str(S/'results/generator_check')],check=True)
subprocess.run([sys.executable,str(S/'audit.py')],check=True)
