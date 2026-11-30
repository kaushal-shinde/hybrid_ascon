#!/usr/bin/env python3
"""Autonomous fixed-count batches in a distinct FPGA build tree."""
import json,hashlib,sys
from pathlib import Path
from prepare import prepare,BASE,ROOT

def prepare_batch(name):
 # Use the independently tested zero-hold adapter wiring in a separate tree.
 import prepare as full
 old=full.BASE;full.BASE=BASE/'batch'
 try:d=full.prepare(name)
 finally:full.BASE=old
 p=d/'rtl/control.v';s=p.read_text()
 s=s.replace("32'h46420100", "32'h42420100")
 s=s.replace('reg pending;', '''reg pending;
 reg batch_active;
 reg [31:0] batch_remaining,batch_completed,batch_errors;
 reg [63:0] batch_cycles,batch_elapsed;
''')
 s=s.replace('!pending && !start);','!pending && !start && !batch_active);')
 s=s.replace('quiet<=0;end','quiet<=0;batch_active<=0;batch_remaining<=0;batch_completed<=0;batch_errors<=0;batch_cycles<=0;batch_elapsed<=0;end',1)
 s=s.replace('start<=0;tx_valid<=0;\n   if(pending)', '''start<=0;tx_valid<=0;
   if(batch_active) batch_elapsed<=batch_elapsed+1;
   if(batch_active && done) begin
    batch_completed<=batch_completed+1;
    batch_cycles<=batch_cycles+cycles;
    if(error!=0) begin
     batch_errors<=batch_errors+1;batch_remaining<=0;batch_active<=0;
    end else if(batch_remaining==1) begin
     batch_remaining<=0;batch_active<=0;
    end else begin
     batch_remaining<=batch_remaining-1;pending<=1;quiet<=0;
    end
   end
   if(pending)''')
 s=s.replace('busy || pending || start)', 'busy || pending || start || batch_active)')
 s=s.replace('3:if(addr>=128)', '''5:if(busy || pending || start || batch_active) respond(2,0);
        else if(value==0 || value>1000000) respond(3,0);
        else begin
         seq<=addr;batch_active<=1;batch_remaining<=value;
         batch_completed<=0;batch_errors<=0;batch_cycles<=0;batch_elapsed<=0;
         pending<=1;quiet<=64;state<=0;
        end
      3:if(addr>=128)''')
 s=s.replace('8:respond(0,0);','''8:respond(0,0);
         9:respond(0,batch_completed);
         10:respond(0,batch_cycles[31:0]);
         11:respond(0,batch_cycles[63:32]);
         12:respond(0,{31'd0,batch_active});
         13:respond(0,batch_errors);
         14:respond(0,batch_elapsed[31:0]);
         15:respond(0,batch_elapsed[63:32]);''')
 p.write_text(s)
 m=json.loads((d/'sources.json').read_text())
 # full.prepare used a temporary BASE; its preparation script path is corrected here.
 m.update(protocol='BB-v1',capture_phase='full-operation-batch')
 paths=[ROOT/k for k in m['sources'] if not k.endswith('batch/prepare.py')]+[BASE/'prepare.py',Path(__file__).resolve()]
 m['sources']={str(p.relative_to(ROOT)):hashlib.sha256(p.read_bytes()).hexdigest() for p in paths}
 (d/'sources.json').write_text(json.dumps(m,indent=2)+'\n');return d
if __name__=='__main__':
 for n in sys.argv[1:]:print(prepare_batch(n))
