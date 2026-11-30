#!/usr/bin/env python3
"""Export website-style key groups; legacy Ascon attack labels are not fabricated."""
import argparse,json,os
from pathlib import Path
import numpy as np
import h5py

def main():
 p=argparse.ArgumentParser();p.add_argument('dataset',type=Path);p.add_argument('output',type=Path);a=p.parse_args()
 if a.output.exists():raise SystemExit('Refusing to overwrite HDF5')
 files=sorted(a.dataset.glob('chunk-*.npz'))
 if not files:raise SystemExit('No committed traces')
 tmp=a.output.with_suffix('.h5.tmp');a.output.parent.mkdir(parents=True,exist_ok=True)
 fields=['key','nonce','plaintext','associated_data','ciphertext','tag']
 with h5py.File(tmp,'w') as h:
  h.attrs['manifest_json']=(a.dataset/'manifest.json').read_text()
  h.attrs['labels_status']='Absent: legacy website Ascon intermediate-value model is not validated for these cores. Not a drop-in attack dataset.'
  h.attrs['reference']='https://zenodo.org/records/10229484'
  for name in ('random_keys','fixed_keys'):h.create_group(name)
  count=0
  for f in files:
   with np.load(f,allow_pickle=False) as z:
    n=len(z['trace_id']);assert np.array_equal(z['trace_id'],np.arange(count,count+n));count+=n
    for cls,name in ((0,'random_keys'),(1,'fixed_keys')):
     sel=z['key_class']==cls
     if not sel.any():continue
     g=h[name];v=z['traces'][sel];md=np.empty(len(v),dtype=[(k,'u1',(z[k].shape[1],)) for k in fields])
     for k in fields:md[k]=z[k][sel]
     for key,data in [('traces',v),('metadata',md)]:
      if key not in g:g.create_dataset(key,shape=(0,)+data.shape[1:],maxshape=(None,)+data.shape[1:],dtype=data.dtype,chunks=True,compression='gzip')
      ds=g[key];start=len(ds);ds.resize(start+len(data),axis=0);ds[start:]=data
  h.attrs['accepted_traces']=count
 os.replace(tmp,a.output);print(a.output)
if __name__=='__main__':main()
