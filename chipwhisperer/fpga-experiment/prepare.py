#!/usr/bin/env python3
"""Separate full-operation benchmark build; original dataset files untouched."""
import sys,json,hashlib,shutil
from pathlib import Path
BASE=Path(__file__).resolve().parent
ROOT=BASE.parents[1]
sys.path.insert(0,str(ROOT/'dataset-generation/host'))
from common import ALGORITHMS,PROJECT
from prepare_fpga import generate

def prepare(name):
 d=BASE/'build'/name
 generate(name,d)
 rtl=d/'rtl';rtl.mkdir(exist_ok=True)
 for p in (PROJECT/'fpga/rtl').glob('*.v'):shutil.copy2(p,rtl/p.name)
 p=rtl/'control.v';s=p.read_text().replace("32'h44530200", "32'h46420100").replace('8:respond(0,65536);','8:respond(0,0);');p.write_text(s)
 p=d/'dataset_top.v';s=p.read_text().replace('assign trigger_out=core_init;', 'assign trigger_out=busy;')
 s=s.replace('initialization_window capture_window(clk,rst,start,core_init,allow_data,init_cycles);', "wire unused_window_allow;\nassign allow_data=1'b1;\ninitialization_window #(.HOLD_CYCLES(0)) capture_window(clk,rst,start,core_init,unused_window_allow,init_cycles);")
 p.write_text(s)
 m=json.loads((d/'sources.json').read_text());m.update(capture_phase='full-operation',post_init_hold_cycles=0,protocol='FB-v1',message_bytes=64,ad_bytes=16)
 paths=[ROOT/p for p in m['sources'] if '/fpga/rtl/' not in p]
 paths += list(rtl.glob('*.v'))+[Path(__file__).resolve()]
 m['sources']={str(p.relative_to(ROOT)):hashlib.sha256(p.read_bytes()).hexdigest() for p in paths}
 (d/'sources.json').write_text(json.dumps(m,indent=2)+'\n')
 return d
if __name__=='__main__':
 for name in sys.argv[1:] or ALGORITHMS:print(prepare(name))
