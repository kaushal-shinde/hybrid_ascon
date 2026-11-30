#!/usr/bin/env python3
"""CW505/CW502 experiment entry point; reuse verified FPGA capture machinery."""
import argparse,subprocess,sys,json
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2]
BASE=ROOT/'dataset-generation'
PROJECT=ROOT/'em-dataset-generation'
def main():
 p=argparse.ArgumentParser(description=__doc__)
 p.add_argument('--algorithm',default='ascon')
 p.add_argument('--traces',type=int,default=10)
 p.add_argument('--gain-db',type=float,default=0)
 p.add_argument('--port',default='/dev/serial/by-id/usb-Digilent_Digilent_USB_Device_210292B9D180-if01-port0')
 p.add_argument('--position',required=True,help='Probe x/y location, height, orientation and holder reference')
 p.add_argument('--amplifier',choices=['cw502','none'],default='cw502')
 p.add_argument('--out',type=Path,required=True,help='New directory within em-dataset-generation/runs')
 p.add_argument('--synthetic',action='store_true')
 a=p.parse_args();out=a.out.resolve();runs=(PROJECT/'runs').resolve()
 if not out.is_relative_to(runs) or out==runs:p.error('--out must be a subdirectory of em-dataset-generation/runs')
 profile={'measurement':'cw505-em','probe':'CW505','amplifier':a.amplifier,'amplifier_nominal_gain_db':20 if a.amplifier=='cw502' else 0,'probe_position':a.position,'target_clock_hz':10000000,'adc_nominal_hz':40000000,'samples':6000,'key_policy':'fixed','gain_db':a.gain_db,'algorithm':a.algorithm,'traces':a.traces,'units':'normalized_adc_relative','note':'No calibrated voltage, current, power or magnetic-field conversion. Shared capture manifest shunt_ohms is inapplicable to EM.'}
 out.mkdir(parents=True,exist_ok=True);file=out/'em-setup.json'
 if file.exists() and json.loads(file.read_text())!=profile:p.error('EM setup differs from saved profile; choose a new directory')
 file.write_text(json.dumps(profile,indent=2)+'\n')
 notes=json.dumps(profile,sort_keys=True)
 cmd=[sys.executable,str(BASE/'host/capture.py'),'--backend','cw-lite','--algorithm',a.algorithm,'--port',a.port,'--mode','enc','--traces',str(a.traces),'--key-policy','fixed','--samples','6000','--gain-db',str(a.gain_db),'--window','full','--measurement','cw505-em','--probe-gain','1','--chunk-size','100','--notes',notes,'--out',str(out)]
 if a.synthetic:cmd.append('--synthetic')
 subprocess.run(cmd,check=True)
if __name__=='__main__':main()
