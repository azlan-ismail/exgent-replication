from pathlib import Path
import sys,json
S=Path(__file__).resolve().parent;V=S.parent;sys.path.insert(0,str(V/'corrected/exgent-v2/experiments'));import run_all as h
h.PRISM=json.loads((V/'toolchain.json').read_text())['prism'];o=S/'results/heldout/N4_DT1.5';(o/'prism_sparse_error.log').write_bytes((o/'prism.log').read_bytes())
r=h.prism(str(o),180,engine='-explicit');(S/'results/n4_explicit_retry.json').write_text(json.dumps(r,indent=2));print(r)
