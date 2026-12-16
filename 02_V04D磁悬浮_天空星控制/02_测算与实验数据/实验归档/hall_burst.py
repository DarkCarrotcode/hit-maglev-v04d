"""GD32F407VE passive 1 kHz Hall ADC measurements. RAM only with J1 off."""
from link_v04d import ROOT,BASE,connect,info,block,Target,sha,time
from phase_timing import check
from phase_scan import inputs_low
import sys,datetime,csv,numpy as np
OUT=0x20006000
def ready(t):
    inputs_low(t)
    m=t.read_memory_block32(0x20000000,24)
    print('diag ms/flags',m[2:7],'XYZ',m[12:15],'VM V',round(m[23]*3300*11/4096000,4),flush=True)
    check(m[0]==0x56443031 and m[3:7]==[0,0,0,15] and not m[7] and m[23]<30 and max(m[15:19])<40,'requires inactive diagnostics, J1 off, KEY up')
    check(all(1100<n<3450 for n in m[12:15]+m[19:23]),'Hall or temperature out of range')
    return m[2]
def acquire():
    code=(ROOT/'hall_burst.bin').read_bytes()
    check(len(code)==912 and sha(code)=='4bd262fa3266e94ae6fad681206897b1fc1c60baa5f507dacd1569735efb0b21','image')
    s=connect(resume_on_disconnect=False)
    check(s.probe.unique_id.upper()=='000100010668FF554954657287255818A5A5A5A597969908','probe')
    with s:
        t=s.target
        check(info(t)==(0x410fc241,0x16080413,512) and t.get_state()==Target.State.RUNNING,'core')
        check(sha(block(t,BASE,1344))=='7a656ffbe77dcee1679ca0268bd939ed6a2286797edf78f52c9b64f144f45ecf','diag')
        first=ready(t);time.sleep(.32);check(ready(t)>first,'heartbeat')
        t.halt()
        try:
            ready(t)
            t.write_memory_block8(0x20001000,code)
            t.write_memory_block32(OUT,[0]*8)
            check(block(t,0x20001000,len(code))==code,'SRAM verify')
            t.write_core_registers_raw(['primask','sp','xpsr','pc'],[1,0x20020000,0x01000000,0x20001001])
            stamp=datetime.datetime.now().strftime('%Y%m%d_%H%M%S_%f')
            start=time.monotonic();t.resume()
            while t.get_state()==Target.State.RUNNING and time.monotonic()-start<4.0:time.sleep(.025)
            check(t.get_state()==Target.State.HALTED,'timeout')
            inputs_low(t)
            m=t.read_memory_block32(OUT,4)
            print(stamp,round(time.monotonic()-start,3),hex(m[0]),m[1:],flush=True)
            check(m==[0x48414c31,0,2048,0] or (m[0]==0x48414c31 and m[1]==7 and m[2]<2048 and m[3]==0),'capture invalid')
            count=m[2]+int(m[1]==7)
            raw=block(t,OUT+32,48*count)
        finally:
            if t.get_state()!=Target.State.HALTED:t.halt()
            t.reset(Target.ResetType.SYSRESETREQ)
            time.sleep(.2)
            if t.get_state()==Target.State.HALTED:t.resume()
            time.sleep(.35)
            a=ready(t);time.sleep(.25);check(ready(t)>a,'heartbeat')
            print('RESTORED diagnostics all inputs low',flush=True)
    data=np.frombuffer(raw,dtype='<u2').astype(int).reshape(count,24)
    check(np.all((data[:,0]<data[:,12])&(data[:,12]<16000)&(data[:,13]==0)),'timing/outputs')
    a=data[:,1:4]*3300/4096
    b=data[:,4:7]*3300/(4096*8)
    c=data[:,18:21]*3300/(4096*6)
    filt=data[:,21:24]*3300/(4096*6)
    fn=ROOT/'记录'/('霍尔1kHz_板端滤波_'+stamp+'.csv')
    with fn.open('x',encoding='utf-8-sig',newline='') as f:
        w=csv.writer(f)
        w.writerow('ms,t_start_16MHz,X0,Y0,Z0,X_sum8,Y_sum8,Z_sum8,I1,I2,I3,I4,VMdiv11,t_end_16MHz,bad,VM1,VM2,VM3,VM4,X_sum6,Y_sum6,Z_sum6,X_med3,Y_med3,Z_med3,X_mV,Y_mV,Z_mV,X_trim_mV,Y_trim_mV,Z_trim_mV,X_filt_mV,Y_filt_mV,Z_filt_mV,VM_median_est_V,stop'.split(','))
        for j,d in enumerate(data):w.writerow([j,*d,*np.round(b[j],5),*np.round(c[j],5),*np.round(filt[j],5),round(np.median(d[[11,14,15,16,17]])*.0088623046875,5),int(j==m[2])])
    print(fn)
    if count<3:raise RuntimeError('abort before filter warmup')
    check(np.array_equal(np.median(np.lib.stride_tricks.sliding_window_view(data[:,18:21],3,axis=0),axis=-1),data[2:,21:24]),'device median differs')
    print('medians checked',count-2,'mean/std/maxdev',filt[2:].mean(0).round(4),filt[2:].std(0).round(4),np.max(abs(filt[2:]-np.median(filt[2:],axis=0)),axis=0).round(4))
    print('scan us min/median/max',np.percentile((data[:,12]-data[:,0])/16,[0,50,100]))
    print('single sample mean and SD',a.mean(0).round(3),a.std(0).round(3))
    print('mean8 mean/sd',b.mean(0).round(3),b.std(0).round(3),'median',np.median(b,axis=0).round(3))
    print('robust 0/1/99/100 percentiles',np.percentile(b,[0,1,99,100],axis=0).round(2))
    print('trimmed6 mean/sd/peak err',c.mean(0).round(3),c.std(0).round(3),abs(c-np.median(c,axis=0)).max(0).round(3))
    vm=data[:,[11,14,15,16,17]]
    print('last frame',data[-1], 'top VM vector',vm[vm.max(axis=1).argmax()], 'median max',np.median(vm,axis=1).max(),'stop',m[1])
    print('VM ADC median and max',np.median(data[:,11]),data[:,11].max())
if __name__=='__main__':
    check(sys.argv[1:]==['--j1-off'],'only with J1 off')
    acquire()
