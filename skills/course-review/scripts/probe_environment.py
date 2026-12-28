"""Read-only environment probe; no installs, browser restarts, proxy or power changes."""
import argparse
import ctypes
import importlib.util
import json
from pathlib import Path
import shutil
import sys

p=argparse.ArgumentParser(description=__doc__)
p.add_argument('--work-dir',type=Path,required=True)
p.add_argument('--models-dir',type=Path)
a=p.parse_args()
target=a.work_dir.resolve()
while not target.exists():target=target.parent
info={'python':sys.executable,'version':sys.version.split()[0],
      'modules':{n:importlib.util.find_spec(n) is not None for n in ['av','numpy','sherpa_onnx','faster_whisper','PIL','pypdf','pptx']},
      'node':shutil.which('node'),'npx':shutil.which('npx'),'temporary_volume_free_gib':round(shutil.disk_usage(target).free/1024**3,2)}
if sys.platform=='win32':
 class Memory(ctypes.Structure):
  _fields_=[('dwLength',ctypes.c_ulong),('dwMemoryLoad',ctypes.c_ulong)]+[(name,ctypes.c_ulonglong) for name in ['ullTotalPhys','ullAvailPhys','ullTotalPageFile','ullAvailPageFile','ullTotalVirtual','ullAvailVirtual','ullAvailExtendedVirtual']]
 m=Memory();m.dwLength=ctypes.sizeof(m)
 if ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(m)):info['free_ram_gib']=round(m.ullAvailPhys/1024**3,2)
if a.models_dir:
 info['local_models']={name:(a.models_dir/name).is_dir() for name in ['sensevoice-small-int8','faster-whisper-large-v3-turbo']}
print(json.dumps(info,ensure_ascii=False,indent=2))
