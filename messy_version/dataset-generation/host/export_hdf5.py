#!/usr/bin/env python3
"""Stream a committed NPZ dataset into HDF5; never load all traces into RAM."""
import argparse
import json
import os
from pathlib import Path
import numpy as np


def main():
    p=argparse.ArgumentParser();p.add_argument('dataset',type=Path);p.add_argument('output',type=Path);args=p.parse_args()
    import h5py
    if args.output.exists():raise SystemExit('Refusing to overwrite existing HDF5')
    chunks=sorted(args.dataset.glob('chunk-*.npz'))
    if not chunks:raise SystemExit('No committed chunks')
    temp=args.output.with_suffix(args.output.suffix+'.tmp')
    args.output.parent.mkdir(parents=True,exist_ok=True)
    total=0
    with h5py.File(temp,'w') as out:
        out.attrs['manifest_json']=(args.dataset/'manifest.json').read_text()
        out.attrs['layout']='traces + metadata; not the Zenodo intermediate-value label schema'
        metadata=out.create_group('metadata')
        for chunk in chunks:
            with np.load(chunk,allow_pickle=False) as data:
                n=len(data['trace_id'])
                if not np.array_equal(data['trace_id'],np.arange(total,total+n)):raise ValueError('Noncontiguous IDs')
                for key in data.files:
                    value=data[key];group=out if key=='traces' else metadata
                    if key not in group:
                        # Zero-byte AD/PT columns are valid, but HDF5 cannot chunk a zero extent.
                        if value.ndim==2 and value.shape[1]==0:
                            group.create_dataset(key,shape=(0,0),maxshape=(None,None),dtype=value.dtype,chunks=(100,1))
                        else:
                            group.create_dataset(key,shape=(0,)+value.shape[1:],maxshape=(None,)+value.shape[1:],
                                                 dtype=value.dtype,chunks=(min(n,100),)+value.shape[1:],compression='gzip')
                    ds=group[key];ds.resize(total+n,axis=0)
                    if value.size:ds[total:total+n]=value
            total+=n
        out.attrs['accepted_traces']=total
        out.flush()
    os.replace(temp,args.output)
    print(f'Exported {total} traces to {args.output}')
if __name__=='__main__':main()
