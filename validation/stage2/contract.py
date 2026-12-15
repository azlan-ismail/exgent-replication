"""Fail-closed admission for Stage 2 claims; this is not a Scala type checker or proof."""
import json
from pathlib import Path
ALLOWED={'scope':'discrete_model','state_composition':'flat','ensemble_count':1,'utility':'strictly_positive_additive','selection':'stable_rank_then_id','message_delay_periods':0,'environment':'bounded_mean_preserving_integer_drift','noise':'rounding_only','budget_observation_phase':2,'comfort_observation_phase':0,'reward_observation_phase':2}
def validate(c):
 errors=[f'{k}: expected {v!r}, got {c.get(k)!r}' for k,v in ALLOWED.items() if c.get(k)!=v]
 if c.get('claims_source_equivalence') is not False:errors.append('Source equivalence is not established; claims_source_equivalence must be false')
 return errors
if __name__=='__main__':
 import sys
 c=json.loads(Path(sys.argv[1]).read_text());e=validate(c);print(json.dumps({'accepted':not e,'errors':e},indent=2));sys.exit(bool(e))
