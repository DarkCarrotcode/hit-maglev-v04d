"""SRAM-only, all bridges disabled. Independent physical ADC capture and offline A direction replay."""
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
def acquire(sample,trace):
    if trace:
        code=(ROOT/'a_trace.bin').read_bytes()
        check(len(code)==1804 and sha(code)=='9b4ba15d89595488b62f5f640efbd61c7691ea86e2f6119327e460e9ddab4d0e','trace image')
    else:
        code=(ROOT/'a_passive.bin').read_bytes()
        check(len(code)==1336 and sha(code)=='e45fc5229f2b38ed250a8edbc7c8daf11a0675c6ab348c5a8220502b38eb24d6','image')
    extra=None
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
            t.write_memory_block8(0x20003800,sample)
            t.write_memory_block32(0x20004800,[0]*32)
            check(block(t,0x20003800,len(sample))==sample and block(t,0x20004800,128)==bytes(128),'replay inputs/stats')
            check(t.read_memory_block32(0x20000000,24)[14] in range(2300,2350),'requires empty base')
            check(block(t,0x20001000,len(code))==code,'SRAM verify')
            t.write_core_registers_raw(['primask','sp','xpsr','pc'],[1,0x20020000,0x01000000,0x20001001])
            stamp=datetime.datetime.now().strftime('%Y%m%d_%H%M%S_%f')
            start=time.monotonic();t.resume()
            while t.get_state()==Target.State.RUNNING and time.monotonic()-start<13.0:time.sleep(.025)
            check(t.get_state()==Target.State.HALTED,'timeout')
            inputs_low(t)
            m=t.read_memory_block32(OUT,7)
            print(stamp,round(time.monotonic()-start,3),hex(m[0]),m[1:],flush=True)
            check(m[0]==0x41504153 and m[1] in (0,7) and 0<m[2]<=10000 and m[3:5]==[0,144],'invalid run')
            if trace:
                check(m[5]<=256 and m[6] in (0,6),'trace length')
                extra=(block(t,0x20004a00,288),block(t,0x20004c00,108),block(t,0x20005000,m[5]*12) if m[5] else b'')
            count=(m[2]+4)//5
            decoded=block(t,0x20004000,144*10)
            stats=block(t,0x20004800,128)
            raw=block(t,OUT+32,48*count)
        finally:
            if t.get_state()!=Target.State.HALTED:t.halt()
            t.reset(Target.ResetType.SYSRESETREQ)
            time.sleep(.2)
            if t.get_state()==Target.State.HALTED:t.resume()
            time.sleep(.35)
            a=ready(t);time.sleep(.25);check(ready(t)>a,'heartbeat')
            print('RESTORED diagnostics all inputs low',flush=True)
    return stamp,m,np.frombuffer(decoded,'<i2').astype(int).reshape(144,5),np.frombuffer(stats,'<u4').astype(int).reshape(4,2,4),np.frombuffer(raw,'<u2').astype(int).reshape(count,24),extra

def historical():
    from xy35 import readlog
    t,a,p=readlog('20261215_235842_345342_v04d.csv')
    z=[p['O'+str(i)] for i in (1,2,3)]
    log=[]
    for lab in ('XP','XM','YP','YM'):
        mask=(t>=p[lab][3])&(t<=p[lab][4])
        ref=np.column_stack([np.interp(t[mask],[b[0] for b in z],[b[1][ch] for b in z]) for ch in (0,1)])
        for tm,(x,y) in zip(t[mask],np.rint((a[mask,:2]-ref)*1000).astype(int)):
            log.append([lab,tm,x,y])
    vals=np.array([r[2:] for r in log],dtype=int)
    check(vals.shape==(144,2) and np.max(abs(vals))<32000,'historical input')
    return log,vals

def save(stamp,key,header,rows):
    f=ROOT/'记录'/('A_'+key+'_'+stamp+'.csv')
    with f.open('x',encoding='utf-8-sig',newline='') as fp:
        w=csv.writer(fp);w.writerow(header.split());w.writerows(rows)
    print(f.name)
def main():
    check(sys.argv[1:] in (['--empty-j1-off'],['--empty-j1-off','--trace']),'requires empty base with J1 off')
    log,v=historical()
    stamp,m,replay,stats,data,extra=acquire(v.astype('<i2').tobytes(),'--trace' in sys.argv)
    n=data[:,20]
    check(n.sum()==m[2] and np.all((n>=1)&(n<=5)) and np.all(stats[:,:,0].sum(1)==n.sum()),'record length')
    check(not np.any(data[:,18:20]) and np.all(data[:,17]<16000),'unexpected IO or time')
    save(stamp,'断功率空台实采','ms末 X_mV Y_mV Z_mV J4原码峰 J5原码峰 J6原码峰 J7原码峰 J4三读中值峰 J5三读中值峰 J6三读中值峰 J7三读中值峰 T1_mV T2_mV T3_mV T4_mV VM原码峰 VM三读中值均值_V 结束计数最大值 异常 KEY 帧数 Z最小码 Z最大码 起始计数最大值',
         [[j*5+c,*np.round(d[:3]*3300/(4096*c),4),*d[3:11],*np.round(d[11:15]*3300/(4096*c),4),d[15],round(d[16]*36.3/(4096*c),5),*d[17:]] for j,(d,c) in enumerate(zip(data,n))])
    save(stamp,'断功率测流比较','端子 采样位置 组三读次数 首笔过30 次末笔过30合计 三读中值过30',
        [[j+4,('紧接Z','接其它测流')[q],*stats[j,q]] for j in range(4) for q in range(2)])
    signs={1:[-1,1,1,-1],-1:[1,-1,-1,1],2:[1,1,-1,-1],-2:[-1,-1,1,1],0:[0,0,0,0]}
    loc={1:'XP',-1:'XM',2:'YP',-2:'YM',0:'UN'}
    x,y=(v@np.array([[-2070,541],[203,-2527]])).T
    ids=np.where(abs(x)>abs(y),np.sign(x),np.where(abs(x)<abs(y),2*np.sign(y),0))
    check(np.array_equal(replay[:,0],ids) and np.array_equal(replay[:,1:],[signs[i] for i in ids]),'direction parity')
    good=[int(row[0]==loc[r[0]]) for row,r in zip(log,replay)]
    save(stamp,'35mm历史移位板端回放','位置 旧记录芯片ms dX_uV dY_uV 板端判向 J4候选 J5候选 J6候选 J7候选 标签一致',
         [[*row,loc[r[0]],*r[1:],g] for row,r,g in zip(log,replay,good)])
    print('frames',m[2],'stop',m[1],'max scan end us',data[:,17].max()/16,'group VM avg median',np.median(data[:,16]*36.3/(4096*n)))
    print('bad',data[:,18].max(),'KEY',data[:,19].max(),'I max and median3max',data[:,3:11].max(0),'stats',stats.sum(1).tolist())
    print('labels good',sum(good),'of 144, matches host 144; exceptions',[(row,loc[r[0]]) for row,r,g in zip(log,replay,good) if not g])
    if extra:
        filtered=np.frombuffer(extra[0],'<i2').astype(int)
        latest=np.frombuffer(extra[1],'<u2').astype(int)
        outliers=np.frombuffer(extra[2],'<u2').astype(int).reshape(-1,6)
        save(stamp,'三读高值原始记录','帧序号从0起 ADC通道 第一笔 第二笔 第三笔 本帧采样次序',outliers)
        seq=[[k,'循环',*latest[3*(k%16):3*(k%16)+3]] for k in range(max(0,m[2]-16),m[2])]
        seq.extend([[m[2],'已停机连续读',*latest[48+i:51+i]] for i in range(0,m[6],3)])
        save(stamp,'母线尾段','帧序号从0起 状态 VM0 VM1 VM2',seq)
        print('VM trail',seq[-4:],'event count',len(outliers))
        v3=np.median(np.lib.stride_tricks.sliding_window_view(v.reshape(4,36,2),3,axis=1),axis=-1).reshape(-1,2)
        x,y=(v3@np.array([[-2070,541],[203,-2527]])).T
        ids3=np.where(abs(x)>abs(y),np.sign(x),np.where(abs(x)<abs(y),2*np.sign(y),0))
        ok=np.arange(144)%36>=2
        check(np.array_equal(filtered[ok],ids3) and (filtered[~ok]==0).all(),'device median direction parity')
        matched=[[row[0],row[1],loc[r[0]],loc[w],int(row[0]==loc[w])] for i,(row,r,w) in enumerate(zip(log,replay,filtered)) if ok[i]]
        save(stamp,'35mm历史移位中值板端回放','原位置 旧记录芯片ms 单帧判向 三帧判向 三帧标签一致',matched)
        print('median labels',sum(z[-1] for z in matched),'of',len(matched))
if __name__=='__main__':main()
