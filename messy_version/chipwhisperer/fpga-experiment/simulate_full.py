#!/usr/bin/env python3
"""Reuse C/RTL regression with zero-hold full-operation benchmark wiring."""
from pathlib import Path
import sys
BASE=Path(__file__).resolve().parent
ROOT=BASE.parents[1]
sys.path.insert(0,str(BASE))
sys.path.insert(0,str(ROOT/'dataset-generation/host'))
source=(ROOT/'dataset-generation/tests/simulate.py').read_text()
source=source.replace('from prepare_fpga import generate', 'from prepare import prepare\ndef generate(name, dest): return prepare(name)')
source=source.replace("lengths=[(0,0)","lengths=[(64,16),(0,0)")
source=source.replace('if(cycles<=init_cycles+65536) $fatal(1,"Initialization hold did not precede operation completion");', 'if(cycles<=init_cycles || cycles>=65536) $fatal(1,"Unexpected full-operation duration or residual initialization hold");')
source=source.replace('wire [8191:0] request;', 'wire trigger_out;wire [8191:0] request;',1) if False else source
source=source.replace('initialization/core cases (marker, hold, enc/dec, boundaries, bad tags)', 'full-operation cases (no hold, enc/dec, 64B/16B, boundaries, bad tags)')
exec(compile(source,str(ROOT/'dataset-generation/tests/simulate.py'),'exec'),{'__name__':'__main__','__file__':str(ROOT/'dataset-generation/tests/simulate.py')})
