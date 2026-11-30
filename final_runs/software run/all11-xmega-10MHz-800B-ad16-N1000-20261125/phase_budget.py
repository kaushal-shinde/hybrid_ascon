"""Persistent active collection time per algorithm/direction; paused time excluded."""
import json,time,datetime
from pathlib import Path
LIMIT_SECONDS=5*60*60
TERMINAL={'complete','time_limit_reached'}
def read(folder):
 p=Path(folder)/'phase-budget.json'
 return json.loads(p.read_text()) if p.exists() else {}
def terminal(folder):return read(folder).get('state') in TERMINAL
class PhaseBudget:
 def __init__(self,folder,accepted=0,clock=time.monotonic,limit=LIMIT_SECONDS):
  self.folder=Path(folder);self.folder.mkdir(parents=True,exist_ok=True);self.clock=clock;self.limit=limit;self.data=read(folder);self.base=float(self.data.get('elapsed_active_seconds',0));self.anchor=clock();self.active=True
  self.data.setdefault('accepted_before_budget_policy',accepted);self.checkpoint(accepted)
 def elapsed(self):return self.base+(self.clock()-self.anchor if self.active else 0)
 def exhausted(self):return self.elapsed()>=self.limit
 def checkpoint(self,accepted,state='running'):
  elapsed=self.elapsed();self.base=elapsed;self.anchor=self.clock();self.data.update(state=state,elapsed_active_seconds=elapsed,limit_seconds=self.limit,accepted_operations=accepted,updated_utc=datetime.datetime.now(datetime.timezone.utc).isoformat())
  p=self.folder/'phase-budget.json';tmp=p.with_suffix('.json.tmp');tmp.write_text(json.dumps(self.data,indent=2)+'\n');tmp.replace(p)
 def finish(self,accepted,state):
  self.checkpoint(accepted,state);self.active=False
