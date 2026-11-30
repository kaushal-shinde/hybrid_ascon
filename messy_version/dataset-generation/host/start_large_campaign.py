#!/usr/bin/env python3
"""Sequential nine-cipher CW-Lite campaign; stop on first failure."""
import subprocess,sys,json,datetime
from pathlib import Path
from common import PROJECT
names=['ascon']
out=PROJECT/'runs/final-cwlite-nine-fixed100k-20261108';out.mkdir(parents=True,exist_ok=True)
status={}
for name in names:
 status[name]={'state':'running','started_utc':datetime.datetime.now(datetime.timezone.utc).isoformat()}
 (out/'status.json').write_text(json.dumps(status,indent=2)+'\n')
 try:
  with (out/f'{name}.log').open('a') as log:
   subprocess.run([sys.executable,str(PROJECT/'host/run_campaign.py'),'--algorithms',name,'--port','/dev/serial/by-id/usb-Digilent_Digilent_USB_Device_210292B9D180-if01-port0','--out',str(out),'--traces','100000','--capture-args','--backend','cw-lite','--samples','6000','--gain-db','0','--window','full','--key-policy','fixed','--chunk-size','100','--notes','Fixed-key-only nine-algorithm campaign; CW501 to CW-Lite MEASURE; JA1 TIO4; JA2 HS1; nominal uncalibrated 0.1 ohm shunt; 10 MHz core and synchronized 40 MS/s ADC.'],stdout=log,stderr=subprocess.STDOUT,check=True)
   subprocess.run([sys.executable,str(PROJECT/'host/export_grouped_hdf5.py'),str(out/name/'enc'),str(out/f'{name}_hw_unprotected.h5')],stdout=log,stderr=subprocess.STDOUT,check=True)
  status[name]['state']='complete'
 except Exception as e:
  status[name].update(state='failed',error=str(e));(out/'status.json').write_text(json.dumps(status,indent=2)+'\n');raise
 (out/'status.json').write_text(json.dumps(status,indent=2)+'\n')
