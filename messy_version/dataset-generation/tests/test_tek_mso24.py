"""MSO24 protocol tests using a fake VISA instrument; no physical I/O."""
import sys
from pathlib import Path
import unittest
import numpy as np
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'host'))
from tek_mso24 import TekMSO24,usb_resources,lan_resource

class Instrument:
    def __init__(self):
        self.commands=[];self.closed=False;self.states=['READY'];self.esr=0
        self.values={'*IDN?':'TEKTRONIX,MSO24,B012345,CF:91.1CT FV:2.0',
            '*OPC?':'1','HORIZONTAL:MODE:SAMPLERATE?':'625000000',
            'HORIZONTAL:MODE:RECORDLENGTH?':'6000','CH1:SCALE?':'.02','CH1:OFFSET?':'0',
            'TRIGGER:A:LEVEL:CH2?':'1.65','CH1:PROBEFUNC:EXTATTEN?':'1','CH2:PROBEFUNC:EXTATTEN?':'10',
            'CH1:BANDWIDTH?':'100000000','CH1:CLIPPING?':'0','CH2:CLIPPING?':'0',
            'CH1:TERMINATION?':'1000000','CH1:COUPLING?':'DC','ACQUIRE:MODE?':'SAMPLE',
            'ACQUIRE:STATE?':'0','ACQUIRE:STOPAFTER?':'SEQUENCE','ALLEV?':'100,"bad command"',
            'WFMOUTPRE:XINCR?':'1.6e-9','WFMOUTPRE:XZERO?':'0','WFMOUTPRE:PT_OFF?':'0',
            'WFMOUTPRE:YMULT?':'.001','WFMOUTPRE:YZERO?':'.1','WFMOUTPRE:YOFF?':'10.5',
            'WFMOUTPRE:NR_PT?':'6000','WFMOUTPRE:XUNIT?':'"s"','WFMOUTPRE:YUNIT?':'"V"',
            'WFMOUTPRE:BN_FMT?':'RI','WFMOUTPRE:BYT_NR?':'1'}
        self.raw=np.tile(np.array([-10,0,10],dtype=np.int8),2000)
    def write(self,x):self.commands.append(x)
    def query(self,x):
        if x=='*ESR?':return str(self.esr)
        if x=='TRIGGER:STATE?':return self.states.pop(0) if len(self.states)>1 else self.states[0]
        return self.values[x]
    def query_binary_values(self,x,**kw):
        assert x=='CURVE?' and kw['datatype']=='b' and kw['expect_termination']
        return self.raw
    def close(self):self.closed=True

class Tests(unittest.TestCase):
    def test_lan_resource(self):
        self.assertEqual(lan_resource('192.168.0.103'),'TCPIP0::192.168.0.103::inst0::INSTR')
        self.assertEqual(lan_resource('192.168.0.103',4000),'TCPIP0::192.168.0.103::4000::SOCKET')
        for port in (0,-1,65536):
            with self.assertRaises(ValueError):lan_resource('192.168.0.103',port)
        for bad in ('192.168.0.999','host::inst0','https://192.168.0.103'):
            with self.assertRaises(ValueError):lan_resource(bad)

    def test_ethernet_connection_avoids_discovery(self):
        fake=Instrument()
        class Manager:
            def open_resource(self,resource):
                self.opened=resource
                return fake
            def list_resources(self):raise AssertionError('Explicit LAN connection must not enumerate USB or broadcast')
        manager=Manager();resource=lan_resource('192.168.0.103')
        scope=TekMSO24(resource,manager=manager)
        self.assertEqual(manager.opened,resource)
        self.assertEqual(scope.actual['transport'],'ethernet')
        scope.arm();scope.capture();self.assertEqual(len(scope.get_last_trace()),6000)
        scope.dis()

    def test_usb_selection(self):
        class Manager:
            def list_resources(self):return ('USB0::0x0699::0x0522::B123::INSTR','USB0::0x1234::0x1::OTHER::INSTR','TCPIP::other::INSTR')
        self.assertEqual(usb_resources(Manager()),['USB0::0x0699::0x0522::B123::INSTR'])

    def test_configuration_readiness_and_scaling(self):
        fake=Instrument();scope=TekMSO24(instrument=fake)
        fake.states=['SAVE','ARMED','READY'];scope.arm()
        self.assertTrue(scope.armed)
        self.assertIn('TRIGGER:A:EDGE:SOURCE CH2',fake.commands)
        self.assertIn('DATA:RESAMPLE 1',fake.commands)
        self.assertFalse(scope.capture())
        np.testing.assert_allclose(scope.get_last_trace()[:3],[.0795,.0895,.0995],atol=1e-8)
        self.assertEqual(scope.preamble['xincr'],1.6e-9)
        self.assertEqual(scope.get_last_trace(as_int=True).dtype,np.int8)
        scope.dis();self.assertTrue(fake.closed)

    def test_coerced_record_rejected(self):
        fake=Instrument();fake.values['HORIZONTAL:MODE:RECORDLENGTH?']='10000'
        with self.assertRaisesRegex(RuntimeError,'coerced'):TekMSO24(instrument=fake)
        self.assertTrue(fake.closed)

    def test_wrong_model_rejected(self):
        fake=Instrument();fake.values['*IDN?']='TEKTRONIX,MSO2024,123,1'
        with self.assertRaisesRegex(RuntimeError,'Expected Tektronix MSO24'):TekMSO24(instrument=fake)

    def test_continuous_mode_rejected_before_run(self):
        fake=Instrument();scope=TekMSO24(instrument=fake)
        fake.values['ACQUIRE:STOPAFTER?']='RUNSTOP'
        with self.assertRaisesRegex(RuntimeError,'single-sequence'):scope.arm()
        scope.dis()

    def test_premature_trigger_rejected(self):
        fake=Instrument();scope=TekMSO24(instrument=fake);fake.states=['TRIGGER']
        with self.assertRaisesRegex(RuntimeError,'no FPGA RUN'):scope.arm()
        scope.dis()

    def test_short_transfer_rejected_and_no_stale_waveform(self):
        fake=Instrument();scope=TekMSO24(instrument=fake);scope.arm();fake.raw=fake.raw[:30]
        with self.assertRaisesRegex(RuntimeError,'Truncated'):scope.capture()
        with self.assertRaisesRegex(RuntimeError,'No fresh'):scope.get_last_trace()
        scope.dis()

    def test_trigger_phase_variation_is_preserved(self):
        fake=Instrument();scope=TekMSO24(instrument=fake);scope.arm();scope.capture()
        scope.arm();fake.values['WFMOUTPRE:XZERO?']='0.8e-9'
        scope.capture()
        self.assertEqual(scope.preamble['xzero'],.8e-9)
        scope.dis()

    def test_changed_preamble_rejected(self):
        fake=Instrument();scope=TekMSO24(instrument=fake);scope.arm();scope.capture()
        scope.arm();fake.values['WFMOUTPRE:YMULT?']='.002'
        with self.assertRaisesRegex(RuntimeError,'changed'):scope.capture()
        scope.dis()

    def test_channel_clipping_rejected(self):
        fake=Instrument();scope=TekMSO24(instrument=fake);scope.arm()
        fake.values['CH1:CLIPPING?']='1'
        with self.assertRaisesRegex(RuntimeError,'clipping'):scope.capture()
        scope.dis()

    def test_scope_errors_rejected(self):
        fake=Instrument();fake.esr=32
        with self.assertRaisesRegex(RuntimeError,'SCPI error'):TekMSO24(instrument=fake)

    def test_timing_grid_rejected(self):
        fake=Instrument();scope=TekMSO24(instrument=fake);scope.arm();fake.values['WFMOUTPRE:XINCR?']='4e-9'
        with self.assertRaisesRegex(RuntimeError,'sample grid'):scope.capture()
        scope.dis()

if __name__=='__main__':unittest.main()
