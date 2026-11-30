#!/usr/bin/env python3
import sys,subprocess,argparse,json,datetime
from pathlib import Path
BASE=Path(__file__).resolve().parent;ROOT=BASE.parents[1]
sys.path.insert(0,str(ROOT/'dataset-generation/host'))
from common import ALGORITHMS

def main():
 p=argparse.ArgumentParser();p.add_argument('--port',required=True);p.add_argument('--out',type=Path,required=True);a=p.parse_args()
 a.out.mkdir(parents=True,exist_ok=True);state={}
 def update(n,stage):
  state[n]={'stage':stage,'utc':datetime.datetime.now(datetime.timezone.utc).isoformat()}
  (a.out/'status.json').write_text(json.dumps(state,indent=2)+'\n');print(n,stage,flush=True)
 def run(args,log):subprocess.run(args,stdout=log,stderr=subprocess.STDOUT,check=True,cwd='/tmp')
 for name in ALGORITHMS:
  try:
   with (a.out/f'{name}.log').open('a',buffering=1) as log:
    update(name,'C reference and full-operation correctness regression')
    run([sys.executable,str(ROOT/'dataset-generation/host/build_references.py'),'--algorithms',name],log)
    run([sys.executable,str(BASE/'simulate_full.py'),'--algorithms',name,'--work','/tmp/nexys-batch-core-sim'],log)
    run([sys.executable,str(BASE/'prepare_batch.py'),name],log)
    update(name,'building autonomous batch bitstream')
    run(['vivado','-mode','batch','-nojournal','-nolog','-source',str(BASE/'batch-build.tcl'),'-tclargs',name,f'/tmp/nexys-batch-build/{name}'],log)
    update(name,'programming FPGA')
    run(['vivado','-mode','batch','-nojournal','-nolog','-source',str(ROOT/'dataset-generation/fpga/program.tcl'),'-tclargs',str(BASE/'batch/build'/name/'dataset.bit')],log)
    update(name,'running 10000 encryption and 10000 decryption operations')
    run([sys.executable,str(BASE/'run_batch.py'),'--algorithm',name,'--port',a.port,'--out',str(a.out)],log)
    update(name,'complete')
  except BaseException as e:update(name,'failed: '+str(e));raise
if __name__=='__main__':main()
