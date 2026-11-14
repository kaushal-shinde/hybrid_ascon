"""Algorithm registry, deterministic experiment inputs, and C-reference oracle."""
from dataclasses import dataclass
from pathlib import Path
import ctypes as C
import hashlib
import hmac
import struct

ROOT = Path(__file__).resolve().parents[2]
PROJECT = ROOT / 'dataset-generation'

@dataclass(frozen=True)
class Algorithm:
    id: int
    module: str
    source: str
    nonce: int
    tag: int
    block: int = 0

ALGORITHMS = {
    'ascon': Algorithm(1, 'ascon_aead128', 'ascon_aead128.v', 16, 16, 16),
    'sipcon64': Algorithm(2, 'sipcon64_aead', 'sipcon64_aead.v', 16, 16, 8),
    'tinyjambu': Algorithm(3, 'tinyjambu_lwc', 'tinyjambu_lwc.v', 12, 8),
    'xoodyak': Algorithm(4, 'xoodyak_lwc', 'xoodyak_lwc.v', 16, 16),
    'giftcofb': Algorithm(5, 'giftcofb_lwc', 'giftcofb_lwc.v', 16, 16),
    'grain': Algorithm(6, 'grain128aead_lwc', 'grain128aead_lwc.v', 12, 8),
    'sparkle': Algorithm(7, 'sparkle_lwc', 'sparkle_lwc.v', 32, 16),
    'elephant': Algorithm(8, 'elephant_lwc', 'elephant_lwc.v', 12, 8),
    'isap': Algorithm(9, 'isap_lwc', 'isap_lwc.v', 16, 16),
    'photonbeetle': Algorithm(10, 'photonbeetle_lwc', 'photonbeetle_lwc.v', 16, 16),
    'romulus': Algorithm(11, 'romulus_n_lwc', 'romulus_n_lwc.v', 16, 16),
}


def derive(seed, name, index, field, size):
    """Stable across process restarts and independent of capture failures."""
    prefix = f'{name}/{index}/{field}/'.encode()
    return b''.join(hmac.new(seed, prefix + struct.pack('<I', i), hashlib.sha256).digest()
                    for i in range((size + 31) // 32))[:size]


def inputs(seed, name, index, total, policy, message_bytes, ad_bytes):
    fixed = policy == 'fixed' or (policy == 'split' and index >= total // 2)
    return dict(key=derive(seed, name, 0 if fixed else index, 'fixed-key' if fixed else 'key', 16),
                nonce=derive(seed, name, index, 'nonce', ALGORITHMS[name].nonce),
                plaintext=derive(seed, name, index, 'plaintext', message_bytes),
                ad=derive(seed, name, index, 'ad', ad_bytes), key_class=int(fixed))


class Reference:
    def __init__(self, name, directory=None):
        self.alg = ALGORITHMS[name]
        self.lib = C.CDLL(str((Path(directory) if directory else PROJECT/'build/references') / (name+'.so')))
        bytep = C.POINTER(C.c_ubyte)
        self.lib.bench_encrypt.argtypes = [bytep, C.POINTER(C.c_ulonglong), bytep, C.c_ulonglong,
                                          bytep, C.c_ulonglong, bytep, bytep]
        self.lib.bench_decrypt.argtypes = self.lib.bench_encrypt.argtypes
        self.lib.bench_encrypt.restype = self.lib.bench_decrypt.restype = C.c_int
        for f in ('bench_key_bytes','bench_npub_bytes','bench_abytes'):
            getattr(self.lib,f).restype=C.c_int
        assert (self.lib.bench_key_bytes(),self.lib.bench_npub_bytes(),self.lib.bench_abytes()) == (16,self.alg.nonce,self.alg.tag)

    def call(self, mode, key, nonce, ad, data):
        def buf(x): return (C.c_ubyte * max(1,len(x))).from_buffer_copy(x or b'\x00')
        out=(C.c_ubyte*(len(data)+32))(); length=C.c_ulonglong()
        rc=getattr(self.lib,'bench_'+('encrypt' if mode=='enc' else 'decrypt'))(
            out,C.byref(length),buf(data),len(data),buf(ad),len(ad),buf(nonce),buf(key))
        if rc != 0: raise ValueError('Reference authentication/operation failed')
        return bytes(out[:length.value])


def segment(kind, data, *, eoi=False, last=False):
    header=(kind<<28) | ((len(data)%4 != 0)<<27) | (int(eoi)<<26) | (1<<25) | (int(last)<<24) | len(data)
    words=[header]
    words += [int.from_bytes(data[i:i+4].ljust(4,b'\0'),'little') for i in range(0,len(data),4)]
    return words


def request_words(name, mode, key, nonce, ad, data, tag):
    a=ALGORITHMS[name]
    words=[0]*256
    def put(base,blob):
        for i in range(0,len(blob),4):words[base+i//4]=int.from_bytes(blob[i:i+4].ljust(4,b'\0'),'little')
    if a.block:
        words[0:3]=[int(mode=='dec'),len(ad),len(data)]
        put(4,key);put(8,nonce);put(16,ad);put(32,data);put(96,tag)
        return words[:100]
    sdi=[0x40000000]+segment(0xc,key,last=True)
    pdi=[0x70000000,0x30000000 if mode=='dec' else 0x20000000]
    pdi+=segment(0xd,nonce,eoi=(not ad and not data))
    pdi+=segment(0x1,ad,eoi=(bool(ad) and not data))
    pdi+=segment(0x5 if mode=='dec' else 0x4,data,eoi=bool(data),last=(mode=='enc'))
    if mode=='dec':pdi+=segment(0x8,tag,last=True)
    words[0:2]=[len(sdi),len(pdi)]
    words[16:16+len(sdi)]=sdi;words[32:32+len(pdi)]=pdi
    return words[:32+len(pdi)]


def decode_lwc(words):
    """Return typed payload segments; reject incomplete/failed status streams."""
    segments={}; i=0
    while i<len(words):
        w=words[i];i+=1;kind=w>>28
        if kind in (0xe,0xf):
            if kind!=0xe or i!=len(words):raise ValueError('FPGA status failure/trailing data')
            return segments
        if kind not in (4,5,8):raise ValueError(f'Unexpected LWC segment type {kind}')
        n=w&0xffff;count=(n+3)//4
        if i+count>len(words):raise ValueError('Truncated LWC output')
        segments[kind]=segments.get(kind,b'')+b''.join(x.to_bytes(4,'little') for x in words[i:i+count])[:n]
        i+=count
    raise ValueError('Missing LWC success status')
