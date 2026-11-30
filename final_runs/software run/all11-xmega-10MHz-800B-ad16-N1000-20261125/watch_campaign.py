"""30-minute health checks, result snapshots and checkpoint recovery."""
from pathlib import Path
import time,json,datetime,fcntl,subprocess,os
from export_results import export
OUT=Path(__file__).resolve().parent
DONE={'complete','complete_with_time_limits','stopped'}
def utc():return datetime.datetime.now(datetime.timezone.utc).isoformat()
def recoverable(status):
 error=status.get('error','')
 if status.get('state') in DONE:return False
 # A vanished process with an in-progress status can restart from durable rows.
 if status.get('state') in {'capturing','programming','preflight','preparing','phase_time_limit'}:return True
 return any(x in error for x in ['LIBUSB_ERROR_NO_DEVICE','LIBUSB_ERROR_IO','LIBUSB_ERROR_TIMEOUT','LIBUSB_ERROR_PIPE','VI_ERROR_TMO','VI_ERROR_CONN_LOST','No route to host','Connection reset by peer','Broken pipe','Connection refused','Network is unreachable','Scope not READY; operation not issued','Scope acquisition timeout'])
def alive(pid):
 try:
  cmd=Path(f'/proc/{int(pid)}/cmdline').read_bytes()
  return b'run_campaign.py' in cmd and OUT.name.encode() in cmd
 except (OSError,ValueError,TypeError):return False
def stopped():return (OUT/'STOP').exists() or (OUT/'DISABLE_AUTO_RESUME').exists()
def main():
 lock=(OUT/'monitor.lock').open('w');fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
 state={'pid':os.getpid(),'interval_seconds':1800,'automatic_recovery':True,'monitor_restarts':0};child=None
 while True:
  try:
   s=json.loads((OUT/'status.json').read_text());running=alive(s.get('pid'));export()
   state.update(last_check_utc=utc(),acquisition_alive=running,acquisition_state=s.get('state'),accepted_total=s.get('accepted_total',0),state='watching')
   if stopped() or s.get('state') in DONE:
    state.update(state='stopped_by_user' if stopped() else 'complete',automatic_recovery=False)
    (OUT/'monitor.json').write_text(json.dumps(state,indent=2)+'\n');return
   if not running:
    if child is not None:child.poll()
    if recoverable(s):
     python=OUT.parents[2]/'messy_version/dataset-generation/.venv/bin/python'
     with (OUT/'acquisition.log').open('a') as log:
      child=subprocess.Popen([str(python),'-u',str(OUT/'run_campaign.py')],cwd=OUT.parents[2],stdout=log,stderr=subprocess.STDOUT,start_new_session=True)
     state['monitor_restarts']+=1;state.update(state='restarting',last_child_pid=child.pid,last_error=s.get('error','Acquisition process exited unexpectedly'))
     with (OUT/'recovery-events.jsonl').open('a') as h:h.write(json.dumps({'utc':utc(),'action':'checkpoint restart','previous_pid':s.get('pid'),'new_pid':child.pid,'accepted_total':s.get('accepted_total'),'error':state['last_error']})+'\n')
     print(utc(),'RESTART',child.pid,flush=True)
    else:
     state.update(state='requires_attention',error=s.get('error','Unknown failure'),automatic_recovery=False)
     (OUT/'monitor.json').write_text(json.dumps(state,indent=2)+'\n');return
   (OUT/'monitor.json').write_text(json.dumps(state,indent=2)+'\n')
  except Exception as e:print(utc(),'Monitor check error:',repr(e),flush=True)
  for _ in range(1800):
   time.sleep(1)
   if stopped():break
   try:
    if json.loads((OUT/'status.json').read_text()).get('state') in DONE:break
   except (OSError,ValueError):pass
if __name__=='__main__':main()
