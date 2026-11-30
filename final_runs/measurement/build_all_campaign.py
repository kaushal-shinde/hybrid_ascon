#!/usr/bin/env python3
import datetime,hashlib,json,os,shutil,subprocess,sys,time
from pathlib import Path
from campaign_sources import fingerprint
ROOT=Path(__file__).resolve().parents[2]
VIVADO='/home/2026.1/Vivado/bin/vivado'
def dump(p,d):
 tmp=p.with_suffix(p.suffix+'.tmp');tmp.write_text(json.dumps(d,indent=2)+'\n');tmp.replace(p)
def main():
 out=Path(sys.argv[1]).resolve();cfg=json.loads((out/'configuration.json').read_text())
 for name in cfg['algorithms']:
  if (out/'STOP').exists():return
  dest=out/'build'/name;status=dest/'status.json'
  if status.exists() and json.loads(status.read_text()).get('state')=='ready':continue
  work=Path('/tmp/mso24-final-N10000-msg800-20261123')/name;work.mkdir(parents=True,exist_ok=True)
  state={'algorithm':name,'state':'building','started_utc':datetime.datetime.now(datetime.timezone.utc).isoformat(),'pid':os.getpid(),'source_sha256':fingerprint(dest)};dump(status,state)
  print('BUILD START',name,flush=True)
  cmd=[VIVADO,'-mode','batch','-log',str(work/'vivado.log'),'-journal',str(work/'vivado.jou'),'-source',str(ROOT/'final_runs/measurement/build_campaign.tcl'),'-tclargs',str(dest),str(dest/'constraints.xdc'),str(work)]
  start=time.monotonic()
  with (dest/'build.log').open('w') as log:r=subprocess.run(cmd,cwd=work,stdout=log,stderr=subprocess.STDOUT)
  if fingerprint(dest)!=state['source_sha256']:
   state.update(state='failed',error='Sources changed during implementation');dump(status,state);raise RuntimeError('Sources changed during build')
  if r.returncode:
   state.update(state='failed',returncode=r.returncode);dump(status,state);raise RuntimeError(f'Vivado failed for {name}: see {dest}/build.log')
  for p in work.iterdir():
   if p.suffix in ['.rpt','.bit'] or p.name=='metrics.json':shutil.copy2(p,dest/p.name)
  sha=hashlib.sha256((dest/'dataset.bit').read_bytes()).hexdigest()
  state.update(state='ready',bitstream_sha256=sha,build_seconds=time.monotonic()-start,completed_utc=datetime.datetime.now(datetime.timezone.utc).isoformat());dump(status,state)
  print('BUILD READY',name,sha,flush=True)
if __name__=='__main__':main()
