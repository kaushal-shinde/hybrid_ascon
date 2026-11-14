#!/usr/bin/env python3
"""Build independent C oracles without changing prior benchmark products."""
import argparse
import hashlib
import json
import subprocess
from common import ROOT, PROJECT, ALGORITHMS

SOURCES={
'ascon':('ascon-aead128',['aead.c']),
'sipcon64':('sipcon64',['sipcon64.c']),
 'tinyjambu':('lwc-finalists/tinyjambu',['encrypt.c']),
'xoodyak':('lwc-finalists/xoodyak',['encrypt.c','Xoodyak.c','Xoodoo-reference.c']),
'giftcofb':('lwc-finalists/gift-cofb',['encrypt.c','gift128.c']),
'grain':('lwc-finalists/grain-128aead',['grain128aead-v2.c']),
'sparkle':('lwc-finalists/sparkle',['encrypt.c','sparkle_ref.c']),
'elephant':('lwc-finalists/elephant',['encrypt.c','spongent.c']),
'isap':('lwc-finalists/isap',['crypto_aead.c','isap.c','Ascon-reference.c']),
'photonbeetle':('lwc-finalists/photon-beetle',['encrypt.c','photon.c']),
'romulus':('lwc-finalists/romulus',['encrypt.c','decrypt.c','romulus_n_reference.c','skinny_reference.c'])}

def main():
    ap=argparse.ArgumentParser();ap.add_argument('--algorithms',nargs='+',choices=ALGORITHMS,default=list(ALGORITHMS));args=ap.parse_args()
    out=PROJECT/'build/references';out.mkdir(parents=True,exist_ok=True)
    for name in args.algorithms:
        folder,files=SOURCES[name];src=ROOT/'algorithms'/folder
        cmd=['gcc','-shared','-fPIC','-O2','-std=gnu11','-Wno-implicit-function-declaration',
             '-Wno-unused-result','-I'+str(src),'-I'+str(ROOT/'algorithms/lwc-finalists')]
        if name=='sipcon64':
            cmd+=['-DKEYBYTES=16','-DNPUBBYTES=16','-DABYTES=16',
                  '-DENCRYPT_FN=sipcon64_aead_encrypt','-DDECRYPT_FN=sipcon64_aead_decrypt']
        else:cmd+=['-include',str(src/'api.h')]
        cmd += [str(src/f) for f in files]+[str(ROOT/'software/bench/wrap/wrapper.c'),'-o',str(out/(name+'.so'))]
        subprocess.run(cmd,check=True)
        # Include headers as well as C files in the provenance fingerprint.
        paths=sorted(p for p in src.rglob('*') if p.suffix in ('.c','.h','.inc'))+[ROOT/'software/bench/wrap/wrapper.c']
        manifest={str(p.relative_to(ROOT)):hashlib.sha256(p.read_bytes()).hexdigest() for p in paths}
        (out/(name+'.json')).write_text(json.dumps({'command':cmd,'sources':manifest},indent=2)+'\n')
        print('Built reference:',name,flush=True)

if __name__=='__main__':main()
