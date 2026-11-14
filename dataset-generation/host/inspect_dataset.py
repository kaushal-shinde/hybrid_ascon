#!/usr/bin/env python3
"""Validate saved row pairing and report completeness without hardware."""
import argparse
import json
from pathlib import Path
import numpy as np


def main():
    p=argparse.ArgumentParser();p.add_argument('dataset',type=Path);args=p.parse_args()
    manifest=json.loads((args.dataset/'manifest.json').read_text());n=0;minimum=None;maximum=None
    for path in sorted(args.dataset.glob('chunk-*.npz')):
        with np.load(path,allow_pickle=False) as data:
            ids=data['trace_id'];length=len(ids)
            if not np.array_equal(ids,np.arange(n,n+length)):raise ValueError(f'ID gap: {path}')
            if any(len(data[k])!=length for k in data.files):raise ValueError(f'Unpaired arrays: {path}')
            if not np.isfinite(data['traces']).all() or not np.all(data['verified']==1) or not np.all(data['auth_ok']==1):raise ValueError(f'Invalid rows: {path}')
            lo,hi=float(data['traces'].min()),float(data['traces'].max())
            minimum=lo if minimum is None else min(minimum,lo);maximum=hi if maximum is None else max(maximum,hi)
            n+=length
    print(json.dumps({'algorithm':manifest['algorithm'],'mode':manifest['mode'],'synthetic':manifest['synthetic'],
        'accepted':n,'requested':manifest['requested_traces'],'complete':n==manifest['requested_traces'],
        'sample_min':minimum,'sample_max':maximum},indent=2))
if __name__=='__main__':main()
