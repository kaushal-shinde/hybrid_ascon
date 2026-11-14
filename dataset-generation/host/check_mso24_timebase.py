#!/usr/bin/env python3
"""Non-acquiring MSO24 timebase investigation; restore the starting settings."""
import argparse,json,time
from pathlib import Path
import pyvisa
from tek_mso24 import lan_resource


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--ip',required=True);p.add_argument('--out',type=Path,required=True);args=p.parse_args()
    rm=pyvisa.ResourceManager('@py');scope=rm.open_resource(lan_resource(args.ip))
    scope.timeout=5000;scope.read_termination=scope.write_termination='\n'
    rows=[];saved={}
    def query(x):return scope.query(x).strip()
    def write(x):
        scope.write(x)
        status=int(query('*ESR?'))
        if status&0x3c:raise RuntimeError(f'SCPI error {status} after {x}')
    def readback(label):
        record={'case':label,'mode':query('HORIZONTAL:MODE?'),
            'actual_sample_rate':float(query('HORIZONTAL:MODE:SAMPLERATE?')),
            'points':int(float(query('HORIZONTAL:MODE:RECORDLENGTH?'))),
            'seconds_per_div':float(query('HORIZONTAL:MODE:SCALE?')),
            'enabled_channels':[query(f'DISPLAY:WAVEVIEW1:CH{i}:STATE?') for i in range(1,5)]}
        rows.append(record);print(json.dumps(record),flush=True)
    try:
        scope.write('HEADER OFF');scope.write('*CLS');identity=query('*IDN?');print(identity,flush=True)
        if ',MSO24,' not in identity and ',MSO24-EDU,' not in identity:raise RuntimeError('Unexpected instrument')
        saved={'mode':query('HORIZONTAL:MODE?'),'configuration':query('HORIZONTAL:MODE:MANUAL:CONFIGURE?'),
            'rate':query('HORIZONTAL:MODE:SAMPLERATE?'),'points':query('HORIZONTAL:MODE:RECORDLENGTH?'),
            'scale':query('HORIZONTAL:MODE:SCALE?'),'channels':[query(f'DISPLAY:WAVEVIEW1:CH{i}:STATE?') for i in range(1,5)]}
        write('ACQUIRE:STATE STOP');readback('initial')
        cases=[('CH1+CH2, manual, rate last','HORIZONTALSCALE',[1,1,0,0],False,False),
               ('CH1+CH2, manual, record-length configuration','RECORDLENGTH',[1,1,0,0],False,False),
               ('CH1 only, manual','HORIZONTALSCALE',[1,0,0,0],False,False),
               ('CH1+CH3, manual','HORIZONTALSCALE',[1,0,1,0],False,False),
               ('CH1+CH2, legacy sample-rate command','HORIZONTALSCALE',[1,1,0,0],True,False),
               ('CH1+CH2, explicit 12 us record duration','HORIZONTALSCALE',[1,1,0,0],False,True)]
        for label,config,channels,legacy,set_duration in cases:
            write('HORIZONTAL:MODE MANUAL');write('HORIZONTAL:MODE:MANUAL:CONFIGURE '+config)
            for i,on in enumerate(channels,1):write(f'DISPLAY:WAVEVIEW1:CH{i}:STATE {on}')
            write('HORIZONTAL:MODE:RECORDLENGTH 6000')
            write(('HORIZONTAL:SAMPLERATE' if legacy else 'HORIZONTAL:MODE:SAMPLERATE')+' 500000000')
            if set_duration:write('HORIZONTAL:MODE:SCALE 0.0000012')
            query('*OPC?');readback(label)
        write('HORIZONTAL:MODE AUTO');write('HORIZONTAL:MODE:SCALE 0.0000012');query('*OPC?');readback('CH1+CH2, automatic 12 us duration')
    finally:
        try:
            if saved:
                scope.write('ACQUIRE:STATE STOP');scope.write('HORIZONTAL:MODE MANUAL')
                for i,on in enumerate(saved['channels'],1):scope.write(f'DISPLAY:WAVEVIEW1:CH{i}:STATE {on}')
                scope.write('HORIZONTAL:MODE:MANUAL:CONFIGURE '+saved['configuration'])
                scope.write('HORIZONTAL:MODE:SAMPLERATE '+saved['rate'])
                scope.write('HORIZONTAL:MODE:RECORDLENGTH '+saved['points'])
                scope.write('HORIZONTAL:MODE '+saved['mode']);query('*OPC?')
                readback('restored, acquisition stopped')
        finally:
            args.out.parent.mkdir(parents=True,exist_ok=True)
            args.out.write_text(json.dumps({'identity':locals().get('identity'),'initial_settings':saved,'tests':rows,'acquisitions_started':0},indent=2)+'\n')
            scope.close();rm.close()
if __name__=='__main__':main()
