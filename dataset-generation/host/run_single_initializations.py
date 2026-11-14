#!/usr/bin/env python3
"""Build missing bitstreams and capture one verified CW-Lite row per algorithm."""
import json, subprocess, sys, datetime
from pathlib import Path
from common import PROJECT, ALGORITHMS, ROOT
from store import sha256

out=PROJECT/'runs/all-algorithms-cwlite-single-01'
out.mkdir(parents=True,exist_ok=True)
status_path=out/'status.json'
status=json.loads(status_path.read_text()) if status_path.exists() else {}
def save():
    (out/'status.json').write_text(json.dumps(status,indent=2)+'\n')
def run(argv,log,cwd=None):
    with log.open('a') as f:
        subprocess.run(argv,stdout=f,stderr=subprocess.STDOUT,cwd=cwd,check=True)
for name in ALGORITHMS:
    if status.get(name,{}).get('state')=='complete':
        print(f'{name}: preserving completed capture',flush=True)
        continue
    status[name]={'state':'checking','updated_utc':datetime.datetime.now(datetime.timezone.utc).isoformat()};save()
    try:
        generated=PROJECT/'build/fpga'/name
        bit=generated/'dataset.bit'
        valid=False
        try:
            manifest=json.loads((generated/'built-sources.json').read_text())
            valid=sha256(bit)==(generated/'bitstream.sha256').read_text().strip() and all(sha256(ROOT/p)==h for p,h in manifest['sources'].items())
        except (OSError,ValueError,KeyError):pass
        if not valid:
            status[name]['state']='building';save()
            run([sys.executable,str(PROJECT/'host/prepare_fpga.py'),'--algorithms',name],out/f'{name}-build.log')
            work=Path('/tmp/nexys-single-init-builds')/name;work.mkdir(parents=True,exist_ok=True)
            run(['vivado','-mode','batch','-nojournal','-nolog','-source',str(PROJECT/'fpga/build.tcl'),'-tclargs',name,str(work)],out/f'{name}-build.log',work)
        status[name]['state']='programming';save()
        run(['vivado','-mode','batch','-nojournal','-nolog','-source',str(PROJECT/'fpga/program.tcl'),'-tclargs',str(bit)],out/f'{name}-program.log',Path('/tmp'))
        status[name]['state']='capturing';save()
        run([sys.executable,str(PROJECT/'host/capture.py'),'--backend','cw-lite','--algorithm',name,'--port','/dev/serial/by-id/usb-Digilent_Digilent_USB_Device_210292B9D180-if01-port0','--mode','enc','--traces','1','--key-policy','random','--chunk-size','1','--samples','6000','--gain-db','0','--window','full','--out',str(out),'--notes','One initialization per algorithm; CW-Lite 40 MS/s from JA2, nominal uncalibrated 0.1 ohm shunt and CW501.'],out/f'{name}-capture.log')
        status[name]['state']='complete';save()
    except Exception as exc:
        status[name].update(state='failed',error=str(exc));save()
print(json.dumps(status,indent=2),flush=True)
