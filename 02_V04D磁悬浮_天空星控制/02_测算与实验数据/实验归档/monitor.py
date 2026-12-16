"""Read-only V04D1 UART viewer. Start with python -B monitor.py or --seconds 8."""
import argparse, csv, datetime, sys, time, statistics
from pathlib import Path
ROOT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT.parents[1]/'work/lev_review/daq_packages'))
import serial
from serial.tools import list_ports
NAMES='ms error PE7 IN_high fault_lines KEY clicks event preview level_code X Y Z I1 I2 I3 I4 T1 T2 T3 T4 VM_div11'.split()
EVENTS=('无','单击','双击','预览开','预览关')
def port():
    devices=[p.device for p in list_ports.comports() if (p.vid,p.pid)==(0xd28,0x204)]
    if len(devices)!=1: raise RuntimeError('未定位唯一的黑色 DAPLink，检查 USB 连接')
    return devices[0]
def connect():
    ser=serial.Serial(port(),115200,timeout=.3)
    ser.reset_input_buffer()
    return ser
def decode(b):
    try:
        words=b.strip().split(b',')
        if words[0]!=b'V04D1' or len(words)!=23 or not all(v.isdigit() for v in words[1:]):return
        v=[int(x) for x in words[1:]]
        if v[0]%96 or max(v[10:])>4095 or v[2]>1 or v[4]>15 or v[5]>1 or v[7]>=len(EVENTS) or v[8]>1 or v[9]>2:return
        return v
    except (ValueError,IndexError):return
def mv(v,ref=3300):return [round(x*ref/4096,2) for x in v[10:]]
def faults(v):
    return ''.join('1' if v[4]&(1<<j) else '0' for j in range(4))
class Log:
    def __init__(self,ref):
        self.ref=ref
        (ROOT/'记录').mkdir(exist_ok=True)
        self.path=ROOT/'记录'/(datetime.datetime.now().strftime('%Y%m%d_%H%M%S_%f')+'_v04d.csv')
        self.file=self.path.open('x',newline='',encoding='utf-8-sig')
        self.out=csv.writer(self.file)
        self.out.writerow(['local_time','marker',*NAMES,*[i+'_mV' for i in NAMES[10:]],'VM_est_V','Vref_mV'])
    def append(self,v,mark=''):
        a=mv(v,self.ref)
        self.out.writerow([datetime.datetime.now().isoformat(timespec='milliseconds'),mark,*v,*a,round(a[-1]*.011,4),self.ref])
        self.file.flush()
    def close(self):self.file.close()
def capture(seconds,ref):
    samples=[]
    with connect() as p:
        print(p.port,'115200 8N1, read only',flush=True)
        f=Log(ref)
        print(f.path,flush=True)
        prev=-1
        try:
            start=time.monotonic()
            while time.monotonic()-start<seconds:
                v=decode(p.readline())
                if v is None:continue
                samples.append(v)
                f.append(v)
                if len(samples)%10==1 or v[6]!=prev:
                    a=mv(v,ref)
                    print(v[0],'ms | error,EN,IN',*v[1:4], 'nFLT',faults(v),'KEY',v[5],v[6],EVENTS[v[7]],'预览',v[8],v[9]-1,'| mV XYZ',*a[:3],'I',*a[3:7],'T',*a[7:11],'VM/11',a[-1],flush=True)
                prev=v[6]
        finally:f.close()
    if not samples:raise RuntimeError('未收到 V04D1 数据帧')
    print('frames',len(samples),'ERR/EN/IN/nFLT',set(tuple(v[1:5]) for v in samples))
    for name,seq in zip(NAMES[10:],zip(*(mv(v,ref) for v in samples))):
        print('%s min/avg/max, sd mV %.2f %.2f %.2f %.2f'%(name,min(seq),statistics.mean(seq),max(seq),statistics.pstdev(seq)))
if __name__=='__main__':
    ap=argparse.ArgumentParser()
    ap.add_argument('--seconds',type=float,default=0)
    ap.add_argument('--vref',type=float,default=3300)
    args=ap.parse_args()
    if not 2500<=args.vref<=3600:ap.error('参考电压单位为 mV')
    if args.seconds:
        capture(args.seconds,args.vref)
    else:
        from view import launch
        launch(args.vref)
