#!/usr/bin/env python3
"""Sequential build, simulation, programming, pilot and full-operation collection."""
import sys,os,subprocess,json,datetime,argparse
from pathlib import Path
BASE=Path(__file__).resolve().parent;ROOT=BASE.parents[1]
sys.path.insert(0,str(ROOT/'dataset-generation/host'))
from common import ALGORITHMS

def main():
 p=argparse.ArgumentParser();p.add_argument('--port',required=True);p.add_argument('--out',type=Path,required=True)
 a=p.parse_args();a.out.mkdir(parents=True,exist_ok=True)
 state={};status=a.out/'status.json'
 def update(name,stage):
  state[name]={'stage':stage,'utc':datetime.datetime.now(datetime.timezone.utc).isoformat()}
  status.write_text(json.dumps(state,indent=2)+'\n');print(name,stage,flush=True)
 def run(args,log,**kw):
  subprocess.run(args,stdout=log,stderr=subprocess.STDOUT,check=True,**kw)
 for name in ALGORITHMS:
  try:
   with (a.out/f'{name}.log').open('a',buffering=1) as log:
    update(name,'reference and full-operation simulation')
    run([sys.executable,str(ROOT/'dataset-generation/host/build_references.py'),'--algorithms',name],log)
    run([sys.executable,str(BASE/'simulate_full.py'),'--algorithms',name,'--work','/tmp/nexys-full-benchmark-sim'],log)
    update(name,'building full-operation bitstream')
    run(['vivado','-mode','batch','-nojournal','-nolog','-source',str(BASE/'build.tcl'),'-tclargs',name,f'/tmp/nexys-full-benchmark-build/{name}'],log,cwd='/tmp')
    update(name,'programming FPGA')
    run(['vivado','-mode','batch','-nojournal','-nolog','-source',str(ROOT/'dataset-generation/fpga/program.tcl'),'-tclargs',str(BASE/'build'/name/'dataset.bit')],log,cwd='/tmp')
    update(name,'full-operation pilots and 10000 enc + 10000 dec captures')
    run([sys.executable,str(BASE/'capture_full.py'),'--algorithm',name,'--port',a.port,'--out',str(a.out),'--traces','10000'],log)
    update(name,'captures complete')
  except BaseException as e:
   update(name,'failed: '+str(e));raise
if __name__=='__main__':main()
