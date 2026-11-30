import hashlib
from pathlib import Path

def fingerprint(folder):
 folder=Path(folder)
 paths=[folder/'cipher.v',folder/'dataset_top.v',folder/'constraints.xdc',*sorted((folder/'rtl').glob('*.v'))]
 h=hashlib.sha256()
 for p in paths:
  h.update(str(p.relative_to(folder)).encode()+b'\0'+p.read_bytes()+b'\0')
 return h.hexdigest()
