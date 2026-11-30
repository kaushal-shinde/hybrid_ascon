#!/usr/bin/env python3
"""One wide-range Ascon capture for analog diagnosis; never adds dataset rows."""
import json
from pathlib import Path
import numpy as np
from common import Reference,PROJECT
from transport import Target
from tek_mso24 import TekMSO24,lan_resource


def main():
    target=None;scope=None
    v={'key':bytes(16),'nonce':bytes(16),'plaintext':bytes(4),'ad':bytes(4)}
    reference=Reference('ascon');expected=reference.call('enc',v['key'],v['nonce'],v['ad'],v['plaintext'])
    try:
        target=Target('/dev/serial/by-id/usb-Digilent_Digilent_USB_Device_210292B9D180-if01-port0','ascon')
        scope=TekMSO24(lan_resource('192.168.0.103'),samples=6000,sample_rate=625e6,volts_per_div=50,offset=0)
        target.load('enc',v,expected[:-16],expected[-16:]);scope.arm();target.run(4321);scope.capture()
        data,tag,cycles,init=target.result('enc',4,4321)
        if data+tag!=expected:raise RuntimeError('FPGA output mismatch')
        raw=scope.get_last_trace(as_int=True);trace=scope.get_last_trace()
        report={'diagnostic_only':True,'accepted_into_dataset':False,'shunt_ohms_nominal':.1,
            'scope':scope.actual,'preamble':scope.preamble,'raw_min':int(raw.min()),'raw_max':int(raw.max()),
            'reported_mean_volts':float(trace.mean()),'reported_std_volts':float(trace.std()),
            'approx_connector_dc_volts_if_direct_connection':float(trace.mean())/scope.actual['signal_external_attenuation'],
            'fpga_verified':True,'operation_cycles':cycles,'initialization_cycles':init}
        print(json.dumps(report,indent=2),flush=True)
        out=PROJECT/'build/0p1ohm-wide-range-diagnostic.json';out.write_text(json.dumps(report,indent=2)+'\n')
        np.savez_compressed(PROJECT/'build/0p1ohm-wide-range-diagnostic.npz',raw=raw,scope_reported_volts=trace)
    finally:
        if scope is not None:scope.dis()
        if target is not None:target.close()
if __name__=='__main__':main()
