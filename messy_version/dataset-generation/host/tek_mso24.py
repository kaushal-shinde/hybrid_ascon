#!/usr/bin/env python3
"""Tektronix 2 Series MSO24 SCPI USB or LAN acquisition using PyVISA.

Commands: Tektronix 2 Series MSO Programmer Manual 077177603.
Use the instrument's USB DEVICE port, not its USB host ports.
"""
import argparse
import ipaddress
import json
import math
import time
import numpy as np


def lan_resource(address, port=None):
    """Use VXI-11, or an explicitly configured SCPI socket port."""
    address=str(ipaddress.IPv4Address(address))
    if port is not None:
        if not isinstance(port,int) or not 1<=port<=65535:
            raise ValueError('Socket port must be an integer in 1..65535')
        return f'TCPIP0::{address}::{port}::SOCKET'
    return f'TCPIP0::{address}::inst0::INSTR'


def usb_resources(manager):
    """Select Tektronix USB instruments by their USB vendor ID (0x0699)."""
    found=[]
    for resource in manager.list_resources():
        parts=resource.split('::')
        if resource.upper().startswith('USB') and len(parts)>2:
            try:vendor=int(parts[1],0)
            except ValueError:continue
            if vendor==0x0699:found.append(resource)
    return found


class TekMSO24:
    def __init__(self, resource='auto', *, samples=6000, sample_rate=625e6,
                 volts_per_div=.02, offset=0, trigger_level=1.65,
                 timeout=10, instrument=None, manager=None):
        self.rm=None;self.instrument=instrument;self.samples=samples
        self.sample_rate=sample_rate;self.timeout=timeout
        self.raw=None;self.trace=None;self.preamble=None;self._baseline=None
        self.armed=False
        try:
            if self.instrument is None:
                if manager is None:
                    import pyvisa
                    manager=pyvisa.ResourceManager('@py')
                    self.rm=manager
                if resource=='auto':
                    candidates=usb_resources(manager)
                    if len(candidates)!=1:
                        raise RuntimeError(f'Expected exactly one Tektronix USB device; found {candidates}. Use tek_mso24.py --list and --visa-resource.')
                    resource=candidates[0]
                if not resource.upper().startswith(('USB','TCPIP')):
                    raise ValueError('Expected a USB or TCPIP VISA resource')
                self.instrument=manager.open_resource(resource)
            self.resource=resource
            self.instrument.timeout=int(timeout*1000)
            self.instrument.read_termination='\n';self.instrument.write_termination='\n'
            self.instrument.chunk_size=1024*1024
            self.write('HEADER OFF')
            self.identity=self.query('*IDN?')
            fields=[x.strip().upper() for x in self.identity.split(',')]
            if len(fields)<2 or fields[0]!='TEKTRONIX' or fields[1] not in ('MSO24','MSO24-EDU'):
                raise RuntimeError(f'Expected Tektronix MSO24, got {self.identity!r}')
            self.write('ACQUIRE:STATE STOP');self.write('*CLS')
            # No *RST: retain the user's probe attenuation/compensation settings.
            commands=[
                'DISPLAY:WAVEVIEW1:CH1:STATE ON','DISPLAY:WAVEVIEW1:CH2:STATE ON',
                'CH1:COUPLING DC','CH2:COUPLING DC',
                f'CH1:SCALE {volts_per_div:.12g}',f'CH1:OFFSET {offset:.12g}',
                'CH2:SCALE 1','CH2:OFFSET 0',
                'ACQUIRE:MODE SAMPLE','ACQUIRE:STOPAFTER SEQUENCE',
                'HORIZONTAL:MODE MANUAL','HORIZONTAL:MODE:MANUAL:CONFIGURE HORIZONTALSCALE',
                f'HORIZONTAL:MODE:SAMPLERATE {sample_rate:.12g}',
                f'HORIZONTAL:MODE:RECORDLENGTH {samples}',
                'HORIZONTAL:DELAY:MODE OFF','HORIZONTAL:POSITION 0',
                'TRIGGER:A:TYPE EDGE','TRIGGER:A:MODE NORMAL',
                'TRIGGER:A:EDGE:SOURCE CH2','TRIGGER:A:EDGE:SLOPE RISE',
                'TRIGGER:A:EDGE:COUPLING DC',f'TRIGGER:A:LEVEL:CH2 {trigger_level:.12g}',
                'DATA:SOURCE CH1','DATA:ENCDG RIBINARY','DATA:WIDTH 1',
                'DATA:RESAMPLE 1','DATA:START 1',f'DATA:STOP {samples}',
            ]
            for command in commands:
                self.write(command)
                self.check_errors(f'configuration command {command}')
            if self.query('*OPC?')!='1':raise RuntimeError('Scope configuration did not complete')
            self.check_errors('configuration')
            rate=self.number('HORIZONTAL:MODE:SAMPLERATE?')
            points=int(self.number('HORIZONTAL:MODE:RECORDLENGTH?'))
            if not math.isclose(rate,sample_rate,rel_tol=1e-6) or points!=samples:
                raise RuntimeError(f'Scope coerced requested settings: {rate:g} samples/s, {points} points; requested {sample_rate:g}, {samples}. Select supported settings explicitly.')
            if not math.isclose(self.number('CH1:SCALE?'),volts_per_div,rel_tol=1e-6):
                raise RuntimeError('CH1 scale was coerced; select a supported volts/div setting')
            self.actual={'backend':'tek-mso24','resource':resource,'identity':self.identity,
                'transport':'ethernet' if resource.upper().startswith('TCPIP') else 'usb',
                'samples':points,'adc_hz':rate,'decimate':1,'signal_channel':'CH1',
                'trigger_channel':'CH2','trigger_level_v':self.number('TRIGGER:A:LEVEL:CH2?'),
                'volts_per_div':self.number('CH1:SCALE?'),'offset_v':self.number('CH1:OFFSET?'),
                'signal_external_attenuation':self.number('CH1:PROBEFUNC:EXTATTEN?'),
                'trigger_external_attenuation':self.number('CH2:PROBEFUNC:EXTATTEN?'),
                'signal_bandwidth_hz':self.number('CH1:BANDWIDTH?'),
                'signal_termination_ohms':self.number('CH1:TERMINATION?'),
                'signal_coupling':self.query('CH1:COUPLING?'),
                'acquisition_mode':self.query('ACQUIRE:MODE?')}
            self.check_errors('settings readback')
        except BaseException:
            self.dis();raise

    def write(self,command):self.instrument.write(command)
    def query(self,command):return self.instrument.query(command).strip()
    def number(self,command):return float(self.query(command))

    def check_errors(self,context):
        status=int(self.query('*ESR?'))
        if status&0x3c:
            raise RuntimeError(f'Tektronix SCPI error during {context}: ESR={status}')

    def arm(self):
        self.raw=None;self.trace=None;self.preamble=None;self.armed=False
        self.write('ACQUIRE:STATE STOP');self.write('ACQUIRE:STOPAFTER SEQUENCE')
        self.write('*CLS');self.write('ACQUIRE:STATE RUN')
        deadline=time.monotonic()+self.timeout
        while time.monotonic()<deadline:
            state=self.query('TRIGGER:STATE?').upper()
            if state=='READY':
                self.check_errors('arming')
                if not self.query('ACQUIRE:STOPAFTER?').upper().startswith('SEQ'):
                    raise RuntimeError('Scope is not in single-sequence mode; no FPGA RUN was issued')
                self.armed=True;return
            # Firmware may report the previous SAVE state for ~0.2 s after RUN.
            # Wait for READY; never issue FPGA RUN while SAVE/ARMED is reported.
            if state not in ('ARMED','SAVE'):
                raise RuntimeError(f'Scope was not waiting for the FPGA trigger (state {state}); no FPGA RUN was issued')
            time.sleep(.01)
        self.write('ACQUIRE:STATE STOP')
        raise TimeoutError('MSO24 did not reach READY; no FPGA RUN was issued')

    def capture(self):
        if not self.armed:raise RuntimeError('Scope must be armed before capture')
        try:
            deadline=time.monotonic()+self.timeout
            while self.number('ACQUIRE:STATE?')!=0:
                if time.monotonic()>=deadline:raise TimeoutError('MSO24 acquisition timed out; record not accepted')
                time.sleep(.005)
            if self.number('CH1:CLIPPING?') or self.number('CH2:CLIPPING?'):
                raise RuntimeError('Scope reports CH1/CH2 clipping; record not accepted')
            p={key:self.number('WFMOUTPRE:'+command+'?') for key,command in (
                ('xincr','XINCR'),('xzero','XZERO'),('pt_off','PT_OFF'),
                ('ymult','YMULT'),('yzero','YZERO'),('yoff','YOFF'),('points','NR_PT'))}
            p['xunit']=self.query('WFMOUTPRE:XUNIT?').strip('"').lower()
            p['yunit']=self.query('WFMOUTPRE:YUNIT?').strip('"').lower()
            encoding=self.query('WFMOUTPRE:BN_FMT?').upper().strip('"')
            width=int(self.number('WFMOUTPRE:BYT_NR?'))
            if encoding!='RI' or width!=1:raise RuntimeError('Unexpected waveform binary encoding')
            if p['points']!=self.samples or not math.isclose(p['xincr'],1/self.sample_rate,rel_tol=1e-6):
                raise RuntimeError('Waveform preamble disagrees with requested sample grid')
            if p['xunit'] not in ('s','seconds') or p['yunit'] not in ('v','volts'):
                raise RuntimeError(f'Unexpected waveform units: {p}')
            if not all(math.isfinite(p[k]) for k in ('xincr','xzero','pt_off','ymult','yzero','yoff')) or p['ymult']<=0:
                raise RuntimeError('Invalid waveform scale factors')
            # Keep a small timing margin for the documented first-point-after-trigger offset.
            start=p['xzero']-p['pt_off']*p['xincr']
            if abs(start)>8*p['xincr']:raise RuntimeError(f'Unexpected record start {start:g}s; set trigger position to zero and delay off')
            # XZERO/PT_OFF describe per-trigger phase, which varies with the
            # scope's asynchronous timebase. The start-time bound above still
            # applies, and each row saves its own timing origin.
            calibration={k:v for k,v in p.items() if k not in ('xzero','pt_off')}
            if self._baseline is not None and calibration!=self._baseline:
                raise RuntimeError('Waveform scaling/timing changed during the dataset; stop and use a new run')
            raw=np.asarray(self.instrument.query_binary_values('CURVE?',datatype='b',
                is_big_endian=False,container=np.array,expect_termination=True),dtype=np.int8)
            if len(raw)!=self.samples:raise RuntimeError('Truncated waveform transfer')
            self.check_errors('waveform transfer')
            self.raw=raw;self.trace=((raw.astype(np.float64)-p['yoff'])*p['ymult']+p['yzero']).astype(np.float32)
            self.preamble=p;self._baseline=calibration.copy()
            return False
        finally:
            self.armed=False
            self.write('ACQUIRE:STATE STOP')

    def get_last_trace(self,as_int=False):
        data=self.raw if as_int else self.trace
        if data is None:raise RuntimeError('No fresh waveform available')
        return data.copy()

    def dis(self):
        if self.instrument is not None:
            try:self.instrument.write('ACQUIRE:STATE STOP')
            except Exception:pass
            try:self.instrument.close()
            except Exception:pass
            self.instrument=None
        if self.rm is not None:self.rm.close();self.rm=None


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--list',action='store_true')
    connection=parser.add_mutually_exclusive_group()
    connection.add_argument('--resource',default='auto')
    connection.add_argument('--ip',help='Scope IPv4 address; uses VXI-11 over Ethernet')
    parser.add_argument('--socket-port',type=int,help='With --ip, use the explicitly configured SCPI socket port instead of VXI-11')
    args=parser.parse_args()
    if args.socket_port is not None and not args.ip:parser.error('--socket-port requires --ip')
    import pyvisa
    manager=pyvisa.ResourceManager('@py')
    try:
        if args.list:
            resources=usb_resources(manager)
            print(json.dumps({'tektronix_usb_resources':resources,'all_visa_resources':list(manager.list_resources())},indent=2));return
        resource=lan_resource(args.ip,args.socket_port) if args.ip else args.resource
        if resource=='auto':
            resources=usb_resources(manager)
            if len(resources)!=1:raise SystemExit(f'Choose --resource from {resources}')
            resource=resources[0]
        with manager.open_resource(resource) as instrument:
            instrument.timeout=5000
            instrument.read_termination=instrument.write_termination='\n'
            print(instrument.query('*IDN?').strip())
    finally:manager.close()

if __name__=='__main__':main()
