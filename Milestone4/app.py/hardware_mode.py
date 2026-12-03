"""Hardware mode policy, honoring Docker memory limits instead of host-only RAM."""
import os,importlib.util
from pathlib import Path
GIB=1024**3
def ram_gib():
    vals=[]
    try:vals.append(os.sysconf('SC_PHYS_PAGES')*os.sysconf('SC_PAGE_SIZE'))
    except (ValueError,OSError,AttributeError):pass
    for path in ('/sys/fs/cgroup/memory.max','/sys/fs/cgroup/memory/memory.limit_in_bytes'):
        try:
            val=int(Path(path).read_text().strip())
            if 0<val<2**60:vals.append(val)
        except (OSError,ValueError):pass
    return min(vals)/GIB if vals else 0
def choose(vram=0,ram=None,gguf=None):
    if vram>=12:return 'FULL'
    if vram>=4:return 'LITE'
    if gguf is None:gguf=importlib.util.find_spec('llama_cpp') is not None or os.getenv('CPU_BACKEND','gguf')=='torch'
    return 'LITE' if (ram if ram is not None else ram_gib())>=15.5 and gguf else 'OFF'
if __name__=='__main__':
    import subprocess
    try:
        lines=subprocess.check_output(['nvidia-smi','--query-gpu=memory.total','--format=csv,noheader,nounits'],text=True,timeout=5).splitlines();vram=float(lines[0].strip())/1024
    except (OSError,ValueError,IndexError,subprocess.SubprocessError):vram=0
    print(choose(vram))
