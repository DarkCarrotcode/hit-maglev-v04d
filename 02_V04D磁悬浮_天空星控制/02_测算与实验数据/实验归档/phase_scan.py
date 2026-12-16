"""One-shot V04D polarity test. No flash programming. Live bench requires a clear base and a local KEY press."""
from link_v04d import ROOT,BASE,connect,info,block,Target,sha,time
from phase_timing import check
import sys,csv,datetime,numpy as np
DIGEST=['a157152e85e72403c956ca687ce75c16bb7bd9ed0f040f5ac5449e1985ebc385','8aa519c176c065fd1075f2a4365e0257710af958708580e2177291a6d14e3afa']
OUT=0x20006000
def inputs_low(t):
    for a,mask in [(0x40020c00,0xf000),(0x40021000,0x6a80)]:
        check((t.read32(a+16)|t.read32(a+20))&mask==0,'outputs')
        mode=t.read32(a)
        check(all(((mode>>(2*k))&3)==1 for k in range(16) if mask&(1<<k)),'mode')
def diag(t,live,entry=True):
    m=t.read_memory_block32(0x20000000,24)
    inputs_low(t)
    print('diag',m[2:8], 'Hall',m[12:15], 'I',m[15:19], 'VM=%.3f V'%(m[23]*.0088623046875),flush=True)
    check(m[0]==0x56443031 and m[3:7]==[0,0,0,15] and max(m[15:19])<45,'inactive self-test required')
    if entry:
        check(m[7]==0 and t.read32(0x40020010)&1==0,'release KEY')
        check((642<=m[23]<=760) if live else m[23]<30,'unexpected VM')
        check(all(abs(r*3300/4096-q)<41 for r,q in zip(m[12:15],[1683,1666,1860])),'empty base required')
        check(all(1100<r<3450 for r in m[19:23]),'temperature channels')
    return m[2]
def store(records,live,rc,three=False,paired=False,center=False):
    name=('中心霍尔_' if center else '按反馈配对_' if paired else 'J5至J7_' if three else '')+('短脉冲实测_' if live else '短脉冲空测_')+datetime.datetime.now().strftime('%Y%m%d_%H%M%S_%f')
    fn=ROOT/'记录'/(name+'.csv')
    with fn.open('x',encoding='utf-8-sig',newline='') as file:
        w=csv.writer(file)
        w.writerow(('repeat,'+('PC' if paired else 'J')+',axis,sign,PE7,code,tag,VM0,VM1,H0,I0,t1,pins,I,t2,H,t3,end,status,nFAULT_ok,H_after,VM2').split(','))
        for k,row in enumerate(records):
            tag=row[0]
            w.writerow([1+k//((8 if center else 18 if three else 24)*(1+live)),(0 if paired else 4)+(tag>>8&3),'XYZ?'[tag>>4&3],1-2*(tag&1),tag>>12,rc if k==len(records)-1 else 0,*row])
    print(fn,flush=True)
    return fn
TAP_HASH=['31c402822970b3d7dcce30fbd24b0f9520cb7f653f61c2c631e1251f1e6e0132','137b45dbf244558de0b580812dabbe8636ab72489de20557db55f1eca2f63081']
TAP5_HASH=['c2ec732d268bf1c0cd276ce3e2b452817576491fb9fcb92097fe634a2288cce5','c1892e4bd4c2136d2620baee4198c1bce228fb8e6b520c8c8bdff6afb8b1c233']
def save_tap(t,live,count,rc,jack):
    fn=ROOT/'记录'/(f'J{jack}'+('多路实测_' if live else '多路空测_')+datetime.datetime.now().strftime('%y%m%d_%H%M%S_%f')+'.csv')
    with fn.open('x',encoding='utf-8-sig',newline='') as f:
        w=csv.writer(f)
        w.writerow('gate,code,t1,pins,t3,end,status,good,I1_0,I2_0,I3_0,I4_0,t4,I4,t3_0,I3,t2_0,I2,t1_0,I1'.split(','))
        for k in range(count):
            v=t.read_memory_block32(OUT+32+64*k,16)
            a=t.read_memory_block32(OUT+256+128*k,12)
            print(f'J{jack}+ gate',k,'meta',v,'observations',a,flush=True)
            print('I1..4 delta ADC', [a[11-2*i]-a[i] for i in range(4)],flush=True)
            w.writerow([k,rc if k==count-1 else 0,v[5],v[6],*v[10:14],*a])
            if k==count-1 and rc:continue
            check(v[0]==(k<<12)+((jack-4)<<8)+32 and v[7]==a[11-2*(jack-4)],'single pulse index')
            check(v[6]=={4:512,5:2048}[jack]+128*k and v[11]==128*k and v[13]==1 and v[12]&1,'single pulse pin check')
            check(675<=v[5]<a[4]<a[6]<a[8]<a[10]<v[10]<1343,'single pulse times')
            check(max(a[5::2])<260,'sense voltages')
    print(fn,flush=True)
THREE_HASH=['43b202b2b8702bbb30c313ba2777916584c8e0caebf6b3b26c60ae7196da620a','8099aeef05c7b57f622fa6cabe103a301ad9b87b5c7cca49a678a59480b21acd']
WIRE_HASH='52dc3ed89bfd882ae0e85b64b861ca4bd139ab19157c31d36a27ad6cbeb8c44c'
def save_wiring(t,count,rc):
    fn=ROOT/'记录'/('四路电流对应_'+datetime.datetime.now().strftime('%Y%m%d_%H%M%S_%f')+'.csv')
    print(fn,flush=True)
    with fn.open('x',encoding='utf-8-sig',newline='') as f:
        w=csv.writer(f)
        w.writerow('output,PE7,code,VM0,VM1,VM2,pins,end,t1,t3,healthy,I1_0,I2_0,I3_0,I4_0,t4,I4,t3_0,I3,t2_0,I2,t1_0,I1,d1,d2,d3,d4'.split(','))
        seen=[]
        for k in range(count):
            en=k//8;j=k%8//2;sg=k%2
            name=['E09','D12','E11','D13','E13','D14','E14','D15'][k%8]
            v=t.read_memory_block32(OUT+32+64*k,16)
            a=t.read_memory_block32(OUT+2048+128*k,12)
            d=[a[11-2*i]-a[i] for i in range(4)]
            fail=rc if k==count-1 else 0
            w.writerow([name,en,fail,v[1],v[2],v[15],v[6],v[11],v[5],v[10],v[13],*a,*d])
            print('gate',en,name,'delta ADC',d,'times',a[4::2],v[10],'error',fail,flush=True)
            if fail:continue
            bit=1<<([9,11,13,14][j] if sg==0 else 16+j)
            check(v[0]==((en<<12)+(j<<8)+32+sg) and v[6]==bit+en*128 and v[11]==en*128 and v[13]==1 and v[12]&1,'pins')
            check(675<=v[5]<a[4]<a[6]<a[8]<a[10]<v[10]<1343,'times')
            if en:
                check(sum(x>=22 for x in d)==1 and max(a[5::2])<=260,'currents')
                seen.append(d.index(max(d)))
        if not rc:print('PC order',seen,'same pairs',seen[::2]==seen[1::2],'bijection',sorted(seen[::2])==list(range(4)))
PAIR_HASH='7be2eac3fdd864a1bf80031d46516a2ca5ec76c5103875de9878c11ec06617ea'
CENTER_HASH='bca1c9e3c5afeae2dd5d633b87ce1325db32a49dc8af593c26b511d0c8e032a7'
def run(live,tap=0,three=False,wire=False,paired=False,center=False):
    check(not center or paired,'center requires corrected pairs')
    prefix,digests={0:('phase_',DIGEST),4:('tap_',TAP_HASH),5:('tap5_',TAP5_HASH)}[tap]
    if three:
        check(not tap,'conflicting options')
        prefix,digests='three_',THREE_HASH
    maximum=(1 if tap else 216 if three else 288)*(1+live)
    if wire:
        check(live and not tap and not three,'unexpected configuration')
        prefix,digests,maximum='wire_',[None,WIRE_HASH],16
    if paired:
        check(live and not (tap or three or wire),'unexpected configuration')
        prefix,digests='paired_',[None,PAIR_HASH]
        if center:prefix,digests='center_',[None,CENTER_HASH]
    code=(ROOT/(prefix+('key.bin' if live else 'cold.bin'))).read_bytes()
    check(len(code)<0x5000 and sha(code)==digests[live],'binary mismatch')
    s=connect(resume_on_disconnect=False)
    check(s.probe.unique_id.upper()=='000100010668FF554954657287255818A5A5A5A597969908','probe')
    with s:
        t=s.target
        check(info(t)==(0x410fc241,0x16080413,512) and t.get_state()==Target.State.RUNNING,'core')
        check(sha(block(t,BASE,1344))=='7a656ffbe77dcee1679ca0268bd939ed6a2286797edf78f52c9b64f144f45ecf','diag image')
        check(t.read32(0x40023808)&0xfcff==0,'clock')
        check((t.read32(0xe0042008)&4)==0 and (t.read32(0xe004200c)&1)==0,'timer freeze')
        start=diag(t,live);time.sleep(.32);check(diag(t,live)>start,'heartbeat')
        t.halt()
        try:
            diag(t,live)
            t.write_memory_block8(0x20001000,code)
            t.write_memory_block32(OUT,[0]*(1024 if wire else 128 if tap else 8))
            check(block(t,0x20001000,len(code))==code,'SRAM verify')
            t.write_core_registers_raw(['primask','sp','xpsr','pc'],[1,0x20018000,0x01000000,0x20001001])
            t.resume()
            deadline=time.monotonic()+(108 if live else 8)
            waiting=False
            while t.get_state()==Target.State.RUNNING and time.monotonic()<deadline:
                if live and not waiting and t.read32(OUT)==0x4b455931:
                    print('LOCAL KEY READY - release, press then release within 90 s',flush=True)
                    waiting=True
                time.sleep(.12)
            check(t.get_state()==Target.State.HALTED,'timeout')
            inputs_low(t)
            m=t.read_memory_block32(OUT,8)
            print('flag',hex(m[0]),'code',m[1],'completed',m[2],'power test',m[3],'final pins',m[4],flush=True)
            check(m[0]==0x454e4431 and m[3]==live and m[2]<=maximum and not m[4],'execution failure')
            count=m[2]+int(10<=m[1]<=20)
            if wire:
                if count:save_wiring(t,count,m[1])
                check(not m[1] and count==maximum,'incomplete wiring survey')
                return
            if tap:
                if count:save_tap(t,live,count,m[1],tap)
                check(not m[1] and count==maximum,'single pulse diagnostic stopped (see code)')
                return
            if count:
                raw=block(t,OUT+32,64*count)
                v=np.frombuffer(raw,dtype='<u4').reshape(-1,16).astype(int)
                store(v,live,m[1],three,paired,center)
                print('last',v[-1].tolist(),flush=True)
            check(not m[1] and count==maximum,'incomplete scan')
        finally:
            t.reset(Target.ResetType.SYSRESETREQ)
            time.sleep(.2)
            if t.get_state()==Target.State.HALTED:t.resume()
            time.sleep(.34)
            ts=diag(t,live,False);time.sleep(.25);check(diag(t,live,False)>ts,'diagnostics')
            print('RESTORED: diagnostic heartbeat, PE7 and all IN low',flush=True)
    for j in range(int(three),4):
        for n in range(2):
            col=v[((v[:,0]>>8)&3==j)&((v[:,0]&1)==n)&((v[:,0]>>12)==live)]
            exp=1<<(([9,13,11,14] if paired else [9,11,13,14])[j] if n==0 else 16+j)
            check(len(col)==36 and (col[:,6]==exp+128*live).all() and (col[:,11]==live*128).all(),'pins')
            print(('C0'+str(j)) if paired else ('J'+str(j+4)),'ED'[n],len(col),'I ADC min/median/max',col[:,7].min(),np.median(col[:,7]),col[:,7].max())
    print('counter range t1,t2,t3',v[:,[5,8,10]].min(0),v[:,[5,8,10]].max(0))
if __name__=='__main__':
    choices={'--'+name+suffix:(i,jack) for name,jack in [('',0),('tap-',4),('tap5-',5)] for i,suffix in enumerate(['cold','clear-base-local-key'])}
    choices.update({'--three-cold':(0,0,True),'--three-clear-base-local-key':(1,0,True)})
    choices['--wire-clear-base-local-key']=(1,0,False,True)
    choices['--paired-clear-base-local-key']=(1,0,False,False,True)
    choices['--center-clear-base-local-key']=(1,0,False,False,True,True)
    check(len(sys.argv)==2 and sys.argv[1] in choices,'select explicit test')
    run(*choices[sys.argv[1]])
