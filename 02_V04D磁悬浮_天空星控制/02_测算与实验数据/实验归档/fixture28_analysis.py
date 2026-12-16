"""Offline paired pickup analysis. No hardware access or commands.
Only completed off+, off-, on+, on- sets are used. The stop record is retained.
"""
from phase_reduce import load_rows, validate, require, MV
from pathlib import Path
from collections import Counter
import csv,numpy as np
root=Path(__file__).resolve().parent/'记录'
trial=root/'28mm_限位串扰实测_20261216_010106_723149.csv'
empty=root/'按反馈配对_短脉冲实测_20261215_233846_843321.csv'
def write(name,headers,records):
    with (root/name).open('w',encoding='utf-8-sig',newline='') as f:
        w=csv.writer(f);w.writerow(headers.split(','))
        for row in records:
            w.writerow([round(x,5) if isinstance(x,(np.floating,float)) else x for x in row])
def diff(tab,j,h,k,item):
    def delta(on,s):
        v=tab[j,h,k,s,on]
        return v[item]-v['H0']
    return (delta(1,1)-delta(1,-1)-delta(0,1)+delta(0,-1))*MV/2
def main():
    raw=load_rows(trial)
    require(len(raw)==319 and raw[-1]['code']==16 and raw[-1]['I']==188,'expected the unedited partial trial')
    prefix=raw[:-1];r=raw[-1]
    require(r['PE7']==1 and r['end']==128 and r['nFAULT_ok']==1 and r['status']&1 and r['pins']==(1<<14)+128,'stop pin state')
    print('stop',r,'indicative mA',(r['I']-r['I0'])*MV/1.233)
    tab=validate(prefix);old=validate(load_rows(empty))
    require(Counter(a['PE7'] for a in prefix)=={0:160,1:158},'unexpected gate count')
    for k,a in enumerate(raw):
        idx=k%48
        require((a['repeat'],a['J'],a['axis'],a['PE7'],a['sign'])==(k//48+1,4+idx//4%4,'ZXY'[idx//16],idx//2%2,(-1)**((k//48+k)%2)),'order')
        require(683<=min(a['VM0'],a['VM1'],a['VM2'])<=max(a['VM0'],a['VM1'],a['VM2'])<=734,'voltage')
    pairs=[];summary=[];currents=[]
    for j in range(4,8):
        for sign in (1,-1):
            p=[a for a in prefix if (a['J'],a['sign'],a['PE7'])==(j,sign,1)]
            i=np.array([a['I'] for a in p])
            ma=np.array([a['I']-a['I0'] for a in p])*MV/1.233
            currents.append([j,sign,len(i),i.min(),np.median(i),i.max(),np.median(ma),np.min(ma),np.max(ma)])
        for h in 'XYZ':
            ks=[k for k in range(1,13) if all((j,h,k,s,on) in tab for s in (1,-1) for on in (0,1))]
            v=np.array([[diff(tab,j,h,k,f) for f in ('H','H_after')] for k in ks])
            e=np.array([diff(old,j,h,k,'H') for k in range(1,13)])
            for k,(during,after) in zip(ks,v):pairs.append([j,h,k,during,after])
            x=v[:,0]
            summary.append([j,h,len(x),np.median(x),np.median(v[:,1]),(x<0).sum(),(x==0).sum(),(x>0).sum(),x.min(),x.max(),np.median(e)])
    require(len(pairs)==79,'completion')
    write('28mm_带电测流汇总.csv','端子J,指令方向,有效数,原码最小,原码中位,原码最大,扣底估计中位_mA,扣底估计最小_mA,扣底估计最大_mA',currents)
    write('28mm_串扰逐对.csv','端子J,霍尔,轮次,脉冲中差分_mV,关断后差分_mV',pairs)
    write('28mm_串扰汇总.csv','端子J,霍尔,完整对数,脉冲中位_mV,关断后中位_mV,脉冲负数,脉冲零值数,脉冲正数,脉冲最小_mV,脉冲最大_mV,历史空台脉冲中位_mV',summary)
    for row in summary:print(*[round(v,3) if isinstance(v,float) else v for v in row])
    for field in ('t1','t2','t3'):
        print(field,np.percentile([(q[field]-256)/16 for q in prefix],[0,50,100]))
    print('VM',np.percentile(np.array([[q[k] for k in ['VM0','VM1','VM2']] for q in raw])*MV*.011,[0,50,100]))
if __name__=='__main__':main()
