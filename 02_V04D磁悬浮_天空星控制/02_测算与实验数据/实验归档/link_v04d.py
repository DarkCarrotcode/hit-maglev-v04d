"""Link to one GD32F407VE via the project's CMSIS-DAP. Never auto-unlock."""
import hashlib,sys,time
from pathlib import Path
ROOT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT.parents[1]/'work/lev_review/daq_packages'))
from pyocd.core.session import Session
from pyocd.core.target import Target
from pyocd.probe.cmsis_dap_probe import CMSISDAPProbe
OPT=dict(no_config=True,target_override='cortex_m',connect_mode='attach',
    frequency=1000000,dap_protocol='swd',auto_unlock=False,resume_on_disconnect=True)
OPT['warning.cortex_m_default']=False
BASE=0x08000000
def connect(**options):
    probes=CMSISDAPProbe.get_all_connected_probes()
    if len(probes)!=1: raise RuntimeError('需要一个 DAPLink，关闭 Keil 调试再试')
    return Session(probes[0],options={**OPT,**options})
def info(t):
    cpuid=t.read32(0xe000ed00)
    dbg=t.read32(0xe0042000)
    size=t.read16(0x1fff7a22)
    print('core',hex(cpuid),'DBG_ID',hex(dbg),'size reg',size,'KiB','state',t.get_state(),flush=True)
    return (cpuid,dbg,size)
def block(t,addr,n):
    return b''.join(bytes(t.read_memory_block8(addr+i,min(8192,n-i))) for i in range(0,n,8192))
def sha(buf):return hashlib.sha256(buf).hexdigest()
if __name__=='__main__':
    with connect() as s:
        t=s.target
        cpuid,dbg,size=info(t)
        if (cpuid>>4)&0xfff!=0xc24:raise RuntimeError('期望 Cortex M4')
        for a in [0x08000000,0x08000004,0x40023830,0x40023c0c,0x40023c10,0x40023c14,0x40021000,0x40021014]:
            print(hex(a),hex(t.read32(a)))
        if size==512 and '--backup' in sys.argv:
            b=block(t,BASE,512*1024)
            if len(b)!=512*1024:raise RuntimeError('incomplete read')
            out=ROOT/'backup'
            out.mkdir(exist_ok=True)
            name=out/('original_'+sha(b)[:12]+'.bin')
            if not name.exists():name.write_bytes(b)
            if name.read_bytes()!=b or b[:16384]!=block(t,BASE,16384):raise RuntimeError('backup error')
            print('backup OK',name.name,sha(b),'used',len(b.rstrip(b'\xff')),'bytes')
