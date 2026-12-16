"""V04D TIMER0/3 dry timing. Do not supply J1. Does not enable PE7 or modify flash."""
from link_v04d import ROOT,BASE,connect,info,block,Target,sha,time
import csv,sys,datetime,numpy as np
def check(ok,msg):
    if not ok:raise RuntimeError(msg)
def low(t):
    m=t.read_memory_block32(0x20000000,24)
    check(m[0]==0x56443031 and m[3:7]==[0,0,0,15] and m[23]<30 and max(m[15:19])<40,'inactive power and self-test required')
    check(all(0<r<4050 for r in m[12:15]) and all(abs(r*3300/4096-q)<45 for r,q in zip(m[12:15],[1683,1666,1860])),'clear the base')
    for a,mask in [(0x40020c00,0xf000),(0x40021000,0x6a80)]:
        check((t.read32(a+16)|t.read32(a+20))&mask==0,'outputs')
        check(all(((t.read32(a)>>(2*k))&3)==1 for k in range(16) if mask&(1<<k)),'mode')
    return m[2]
def run():
    check(sys.argv[1:]==['--logic-only'],'requires no power stage')
    code=(ROOT/'phase_timing.bin').read_bytes()
    check(sha(code)=='9a3b6166e99ea2d49733b8990813891f14ed309022ccb530384416b8c247175e','unexpected image')
    s=connect(resume_on_disconnect=False)
    check(s.probe.unique_id.upper()=='000100010668FF554954657287255818A5A5A5A597969908','probe')
    with s:
        t=s.target
        check(info(t)==(0x410fc241,0x16080413,512) and t.get_state()==Target.State.RUNNING,'core')
        check(sha(block(t,BASE,1344))=='7a656ffbe77dcee1679ca0268bd939ed6a2286797edf78f52c9b64f144f45ecf','flash')
        a=low(t);time.sleep(.25); check(low(t)>a,'heartbeat')
        t.halt()
        try:
            low(t)
            t.write_memory_block8(0x20001000,code)
            t.write_memory_block32(0x20006000,[0]*8)
            check(block(t,0x20001000,len(code))==code,'SRAM verify')
            t.write_core_registers_raw(['primask','sp','xpsr','pc'],[1,0x20018000,0x01000000,0x20001001])
            t.resume()
            end=time.monotonic()+2
            while t.get_state()==Target.State.RUNNING and time.monotonic()<end:time.sleep(.01)
            check(t.get_state()==Target.State.HALTED,'timeout')
            m=t.read_memory_block32(0x20006000,8)
            print('flag',hex(m[0]),'code',m[1],'count',m[2])
            check(m[0]==0x44525931 and m[2]<=288,'unexpected result')
            low(t)
            if m[1]:
                print('failed record',t.read_memory_block32(0x20006020+40*m[2],10))
                raise RuntimeError('timing check')
            raw=block(t,0x20006020,40*m[2])
        finally:
            if t.get_state()!=Target.State.HALTED:t.halt()
            t.reset(Target.ResetType.SYSRESETREQ)
            time.sleep(.2)
            if t.get_state()==Target.State.HALTED:t.resume()
            time.sleep(.32)
            a=low(t);time.sleep(.25);check(low(t)>a,'self-test')
            print('resumed diagnostics, PE7 and IN low')
    data=np.frombuffer(raw,dtype='<u4').reshape(-1,10).astype(int)
    fn=ROOT/'记录'/('信号时序_'+datetime.datetime.now().strftime('%H%M%S')+'.csv')
    with fn.open('x',encoding='utf-8-sig',newline='') as f:
        w=csv.writer(f);w.writerow(['端子','逻辑方向','霍尔','空闲霍尔码','空闲测流码','起采计数','引脚掩码','脉冲测流码','第二采样计数','脉冲霍尔码','采后计数','结束掩码','定时器状态'])
        for k,row in enumerate(data):w.writerow(['J'+str(4+(k//6)%4),'+1' if k%2==0 else '-1','XYZ'[(k//2)%3],*row])
    print(fn)
    verify(data)
def verify(data):
    check(len(data)==288 and ((data[:,9]&1)==1).all(),'records')
    for n in range(8):
        q=data[np.arange(len(data))//6%4*2+np.arange(len(data))%2==n]
        expected=1<<([9,11,13,14][n//2] if not n%2 else 4+12+n//2)
        check(len(q)==36 and (q[:,3]==expected).all() and not q[:,8].any(),'pin')
        print('J'+str(4+n//2),'+-'[n%2],len(q),'samples',q[:,2].min(),q[:,5].max(),q[:,7].max(),'max I ADC',q[:,4].max())
if __name__=='__main__':run()
