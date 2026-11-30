#!/usr/bin/env python3
"""Build/program/capture all algorithms, sequentially, on a Nexys A7-100T."""
import argparse
import subprocess
import sys
from pathlib import Path
from common import ALGORITHMS,PROJECT


def main():
    p=argparse.ArgumentParser()
    p.add_argument('--algorithms',nargs='+',choices=ALGORITHMS,default=list(ALGORITHMS))
    p.add_argument('--port',required=True);p.add_argument('--out',type=Path,required=True)
    p.add_argument('--work',type=Path,default=Path('/tmp/nexys-dataset-vivado'))
    p.add_argument('--build',action='store_true',help='Synthesize/place/route before programming')
    p.add_argument('--traces',type=int,default=200000)
    p.add_argument('--capture-args',nargs=argparse.REMAINDER,default=[],help='Options passed to capture.py')
    args=p.parse_args()
    args.work.mkdir(parents=True,exist_ok=True)
    forbidden=('--algorithm','--mode','--traces','--port','--out','--synthetic','--bitstream')
    if any(x.split('=')[0] in forbidden for x in args.capture_args):p.error('Campaign-controlled capture argument cannot be overridden')
    subprocess.run([sys.executable,str(PROJECT/'host/build_references.py'),'--algorithms',*args.algorithms],check=True)
    for name in args.algorithms:
        if args.build:
            subprocess.run([sys.executable,str(PROJECT/'host/prepare_fpga.py'),'--algorithms',name],check=True)
            subprocess.run(['vivado','-mode','batch','-nojournal','-nolog','-source',str(PROJECT/'fpga/build.tcl'),
                            '-tclargs',name,str(args.work/name)],check=True,cwd=args.work.parent)
        bit=PROJECT/'build/fpga'/name/'dataset.bit'
        if not bit.is_file():raise SystemExit(f'Missing {bit}; use --build')
        subprocess.run(['vivado','-mode','batch','-nojournal','-nolog','-source',str(PROJECT/'fpga/program.tcl'),
                        '-tclargs',str(bit)],check=True,cwd=args.work.parent)
        subprocess.run([sys.executable,str(PROJECT/'host/capture.py'),'--algorithm',name,'--mode','enc',
            '--traces',str(args.traces),'--port',args.port,'--out',str(args.out),*args.capture_args],check=True)
if __name__=='__main__':main()
