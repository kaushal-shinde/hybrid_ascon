"""Protocol, oracle, pairing and resume tests; no measurement hardware required."""
import binascii
import json
from pathlib import Path
import struct
import sys
import tempfile
import unittest
import numpy as np
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'host'))
from common import ALGORITHMS,Reference,inputs,request_words,decode_lwc
from store import Store
from transport import frame,Target

class Tests(unittest.TestCase):
    def test_all_references_roundtrip(self):
        for name in ALGORITHMS:
            r=Reference(name)
            for size in (0,1,16,17):
                v=inputs(bytes(32),name,size,100,'random',size,size)
                ct=r.call('enc',v['key'],v['nonce'],v['ad'],v['plaintext'])
                self.assertEqual(r.call('dec',v['key'],v['nonce'],v['ad'],ct),v['plaintext'])
                bad=ct[:-1]+bytes([ct[-1]^1])
                with self.assertRaises(ValueError):r.call('dec',v['key'],v['nonce'],v['ad'],bad)

    def test_split_policy_and_reproducibility(self):
        make=lambda i:inputs(bytes(32),'ascon',i,100,'split',16,16)
        self.assertEqual(make(50)['key'],make(99)['key'])
        self.assertNotEqual(make(0)['key'],make(1)['key'])
        self.assertNotEqual(make(50)['nonce'],make(99)['nonce'])
        self.assertEqual(make(23),make(23))
        self.assertEqual(make(49)['key_class'],0);self.assertEqual(make(50)['key_class'],1)

    def test_initialization_registry(self):
        from initialization import INITIALIZATION,instrument
        self.assertEqual(set(INITIALIZATION),set(ALGORITHMS))
        for name in ALGORITHMS:
            from common import ROOT
            source=(ROOT/'hardware/rtl'/ALGORITHMS[name].source).read_text()
            observed=instrument(name,source)
            self.assertIn('output wire init_trace,',observed)
            self.assertIn('dataset_init_active',observed)

    def test_protocol_crc(self):
        data=frame(0xa5,1,23,0x01234567)
        self.assertEqual(len(data),10)
        self.assertEqual(struct.unpack('<H',data[8:])[0],binascii.crc_hqx(data[:8],0xffff))
        target=object.__new__(Target)
        class FakeSerial:
            def write(self,b):self.data=b
            def flush(self):pass
            def read(self,n):return frame(0x5a,0,23,0x01234567)
        target.serial=FakeSerial()
        self.assertEqual(target.command(1,23,0x01234567),0x01234567)
        target.serial.read=lambda n:bytes(10)
        with self.assertRaises(RuntimeError):target.command(1,23,0)

    def test_lwc_word_order_and_parser(self):
        words=request_words('tinyjambu','enc',bytes(range(16)),bytes(12),b'',b'\x01\x02\x03',bytes(8))
        self.assertEqual(words[18],0x03020100)
        self.assertEqual(decode_lwc([0x53000003,0x00030201,0xe0000000])[5],b'\x01\x02\x03')
        with self.assertRaises(ValueError):decode_lwc([0xf0000000])
        with self.assertRaises(ValueError):decode_lwc([0x53000008,0])

    def test_atomic_chunk_resume(self):
        with tempfile.TemporaryDirectory() as tmp:
            s=Store(tmp,{'test':1})
            rows=[{'trace_id':i,'traces':np.zeros(8),'key':bytes(16),'associated_data':b'','verified':1} for i in range(3)]
            s.append(rows);s.close()
            (Path(tmp)/'chunk-000000003.npz.tmp').write_bytes(b'interrupted write')
            s=Store(tmp,{'test':1});self.assertEqual(s.next_id,3);s.close()
            with self.assertRaises(ValueError):Store(tmp,{'test':2})
            p=Path(tmp)/'chunk-000000000.npz'
            with np.load(p,allow_pickle=False) as z:self.assertEqual(z['associated_data'].shape,(3,0))

if __name__=='__main__':unittest.main()
