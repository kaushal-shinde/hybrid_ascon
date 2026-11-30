#!/usr/bin/env python3
"""Attach to a campaign; restart only after confirmed communication failures."""
import argparse,datetime,fcntl,json,os,subprocess,sys,time
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2]

def now():return datetime.datetime.now(datetime.timezone.utc).isoformat()
def dump(p,d):
 t=p.with_suffix('.json.tmp');t.write_text(json.dumps(d,indent=2)+'\n');t.replace(p)
def recoverable(error):
 return any(x in error for x in ['Scope not READY; no FPGA operation started','VI_ERROR_TMO','VI_ERROR_CONN_LOST','Connection reset by peer','Broken pipe','No route to host'])
def alive(pid,out):
 try:
  cmd=Path(f'/proc/{int(pid)}/cmdline').read_bytes().replace(b'\0',b' ').decode()
  return 'run_all_scope.py' in cmd and out.name in cmd
 except (OSError,ValueError,TypeError):return False

def main():
 ap=argparse.ArgumentParser();ap.add_argument('--out',type=Path,required=True);a=ap.parse_args();out=a.out.resolve()
 lock=(out/'supervisor.lock').open('w');fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
 state={'enabled':True,'state':'watching','pid':os.getpid(),'started_utc':now(),'supervisor_restarts':0,'policy':'Restart only VISA/network timeouts or connection loss, never user stops or data validation failures'}
 dest=out/'supervisor.json';dump(dest,state);child=None;backoff=0;last_health_check=0
 print(now(),'SUPERVISOR ATTACHED',out,flush=True)
 try:
  while True:
   if (out/'STOP').exists() or (out/'DISABLE_AUTO_RESUME').exists():
    state.update(enabled=False,state='stopped_by_user',updated_utc=now());dump(dest,state);return
   if not (out/'status.json').exists():time.sleep(1800);continue
   status=json.loads((out/'status.json').read_text())
   if alive(status.get('pid'),out):
    if time.monotonic()-last_health_check>=1800:
     state.update(last_check_utc=now(),accepted_total=status.get('accepted_total'),algorithm=status.get('algorithm'),mode=status.get('mode'),acquisition_pid=status.get('pid'));dump(dest,state);last_health_check=time.monotonic()
    if state.get('state')!='watching':state.update(state='watching',updated_utc=now());dump(dest,state)
    if int(status.get('accepted_total',0))>int(state.get('last_restart_accepted',-1)):backoff=0
    time.sleep(1800);continue
   if child is not None:child.poll()
   if status.get('state')=='complete':
    state.update(enabled=False,state='complete',updated_utc=now());dump(dest,state);return
   if status.get('state')=='stopped' or not recoverable(status.get('error','')):
    state.update(enabled=False,state='requires_attention',error=status.get('error','Unexpected acquisition exit'),updated_utc=now());dump(dest,state);return
   # First restart is immediate; repeated failures without progress back off.
   delay=0 if backoff==0 else min(30,5*backoff)
   state.update(state='restarting',retry_delay_s=delay,last_error=status.get('error'),updated_utc=now());dump(dest,state)
   for _ in range(delay):
    if (out/'STOP').exists() or (out/'DISABLE_AUTO_RESUME').exists():break
    time.sleep(1)
   if (out/'STOP').exists() or (out/'DISABLE_AUTO_RESUME').exists():continue
   if alive(json.loads((out/'status.json').read_text()).get('pid'),out):continue
   state['supervisor_restarts']+=1;state['last_restart_accepted']=int(status.get('accepted_total',0));backoff+=1
   event={'utc':now(),'action':'Automatic checkpoint restart after acquisition process exhausted communication retries','accepted_total':status.get('accepted_total'),'error':status.get('error'),'supervisor_restart':state['supervisor_restarts']}
   (out/'logs').mkdir(exist_ok=True)
   with (out/'logs/recovery.jsonl').open('a') as f:f.write(json.dumps(event)+'\n')
   cmd=[sys.executable,'-u',str(ROOT/'final_runs/measurement/run_all_scope.py'),'--out',str(out),'--ip','TCPIP0::192.168.0.100::4000::SOCKET','--operations','10000','--batch-size','100']
   with (out/'acquisition.log').open('a') as log:
    child=subprocess.Popen(cmd,cwd=ROOT,stdout=log,stderr=subprocess.STDOUT,start_new_session=True)
   state.update(state='watching_restart',last_child_pid=child.pid,updated_utc=now());dump(dest,state)
   print(now(),'RESTART',child.pid,'from',state['last_restart_accepted'],'accepted rows',flush=True)
   # Wait for the new process to replace the previous failed status, avoiding
   # duplicate starts while it rebuilds the combined CSV/checkpoint index.
   for _ in range(30):
    if child.poll() is not None:break
    current=json.loads((out/'status.json').read_text())
    if current.get('pid')==child.pid:break
    if (out/'STOP').exists():break
    time.sleep(1)
   if child.poll() is not None:
    current=json.loads((out/'status.json').read_text())
    if current.get('pid')!=child.pid:
     state.update(enabled=False,state='requires_attention',error='Restart exited before publishing status; inspect acquisition.log',updated_utc=now());dump(dest,state);return
 finally:
  lock.close()
if __name__=='__main__':main()
