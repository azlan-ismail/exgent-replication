from pathlib import Path
import json
from contract import validate
from generate_home import PROPERTIES
S=Path(__file__).resolve().parent;base=json.loads((S/'contract.json').read_text());assert not validate(base)
bad={'scope':'source_runtime','state_composition':'nested','ensemble_count':2,'utility':'signed_additive','selection':'solver_unspecified','message_delay_periods':1,'environment':'continuous_gaussian','noise':'gaussian','budget_observation_phase':0,'comfort_observation_phase':2,'reward_observation_phase':0,'claims_source_equivalence':True}
checks=[]
for k,v in bad.items():
 c={**base,k:v};errors=validate(c);assert errors;checks.append({'changed':k,'rejected':True,'errors':errors})
for k in base:
 c=dict(base);del c[k];assert validate(c)
assert 'ph=2 & "over_budget"' in PROPERTIES and 'ph=0 & "all_comfortable"' in PROPERTIES
(S/'results/contract_checks.json').write_text(json.dumps({'valid_contract_accepted':True,'unsupported_contracts_rejected':checks,'missing_fields_rejected':len(base),'property_boundary_regression':True},indent=2))
print('Contract checks passed')
