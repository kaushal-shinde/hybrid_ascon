"""Atomic immutable NPZ chunks and strict resume configuration checks."""
import hashlib
import json
import os
from pathlib import Path
import numpy as np


class Store:
    def __init__(self,path,manifest):
        self.path=Path(path);self.path.mkdir(parents=True,exist_ok=True)
        # Exclusive lock prevents two collectors from assigning the same trace IDs.
        import fcntl
        self.lock=open(self.path/'.lock','a')
        try:fcntl.flock(self.lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        except BlockingIOError:raise RuntimeError('Another collector has this dataset open')
        meta=self.path/'manifest.json'
        encoded=json.dumps(manifest,sort_keys=True,indent=2)+'\n'
        if meta.exists():
            if json.loads(meta.read_text())!=manifest:raise ValueError('Resume configuration/provenance mismatch; use a new output folder')
        else:
            temporary=self.path/'manifest.json.tmp';temporary.write_text(encoded);os.replace(temporary,meta)
        self.next_id=0
        for chunk in sorted(self.path.glob('chunk-*.npz')):
            with np.load(chunk,allow_pickle=False) as z:
                ids=z['trace_id'];n=len(ids)
                if not n or ids[0]!=self.next_id or not np.array_equal(ids,np.arange(self.next_id,self.next_id+n)):
                    raise ValueError(f'Noncontiguous/corrupt dataset: {chunk}')
                if any(len(z[k])!=n for k in z.files):raise ValueError(f'Unpaired arrays: {chunk}')
                if not np.isfinite(z['traces']).all():raise ValueError(f'Nonfinite trace: {chunk}')
                self.next_id+=n

    def append(self,records):
        if not records:return
        n=len(records);ids=[r['trace_id'] for r in records]
        if ids!=list(range(self.next_id,self.next_id+n)):raise ValueError('Trace IDs out of sequence')
        arrays={}
        for key in records[0]:
            values=[r[key] for r in records]
            if isinstance(values[0],bytes):
                width=len(values[0]);arrays[key]=np.asarray([list(v) for v in values],dtype=np.uint8).reshape(n,width)
            elif key=='traces':arrays[key]=np.asarray(values,dtype=np.float32)
            else:arrays[key]=np.asarray(values)
        name=self.path/f'chunk-{self.next_id:09d}.npz';tmp=name.with_suffix('.npz.tmp')
        with open(tmp,'wb') as stream:
            np.savez_compressed(stream,**arrays);stream.flush();os.fsync(stream.fileno())
        os.replace(tmp,name);self.next_id+=n

    def log_failure(self,index,message):
        with open(self.path/'failures.jsonl','a') as f:
            f.write(json.dumps({'trace_id':index,'error':str(message)})+'\n')

    def close(self):self.lock.close()

    def __del__(self):
        if hasattr(self,"lock"):self.lock.close()


def sha256(path):
    h=hashlib.sha256()
    with open(path,'rb') as f:
        for block in iter(lambda:f.read(1024*1024),b''):h.update(block)
    return h.hexdigest()
