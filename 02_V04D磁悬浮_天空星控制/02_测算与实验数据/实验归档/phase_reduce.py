"""Summarize direct pickup at the Hall probes. A Hall sign is not a force sign."""
import csv,sys
from pathlib import Path
import numpy as np
MV=3300/4096
def require(ok,msg):
    if not ok:raise ValueError(msg)
def load_rows(path):
    with open(path,encoding='utf-8-sig') as f:
        rows=[{k:(v if k=='axis' else int(v)) for k,v in row.items()} for row in csv.DictReader(f)]
    # J21.2->C01 and J21.3->C02 visually verified for this rig.
    for row in rows:
        if 'PC' in row:row['J']=row['PC']+4
    return rows
def validate(rows):
    tab={}
    for k,row in enumerate(rows):
        s=row['sign'];j=row['J']-4;h='XYZ'.index(row['axis']);en=row['PE7'];n=row['repeat']
        require(row['code']==0,'incomplete scan (error %d)'%row['code'])
        require(s in (-1,1) and en in (0,1) and j in range(4) and n>=1,'identity')
        exp=(en<<12)|(j<<8)|(h<<4)|(s==-1)
        bit=1<<(([9,13,11,14] if 'PC' in row else [9,11,13,14])[j] if s==1 else 16+j)
        require(row['tag']==exp and row['pins']==bit+en*128 and row['end']==en*128,'pin mismatch')
        require(row['nFAULT_ok']==1 and row['status']&1 and 930<=row['t1']<row['t2']<row['t3']<1343,'timing')
        idx=(row['J'],row['axis'],n,s,en)
        require(idx not in tab,'duplicate')
        tab[idx]=row
    return tab
def stat(v):
    # Median and conservative order-statistic interval. For 12 independent pairs,
    # order statistics 3 and 10 cover the population median with probability 96.14%.
    v=np.sort(v);n=len(v)
    edge=2 if n==12 else 0
    return np.array([np.median(v),v[edge],v[n-1-edge]])
def reduce(rows,verbose=True):
    tab=validate(rows)
    live=max(r['PE7'] for r in rows)
    n=max(r['repeat'] for r in rows)
    jacks=sorted({r['J'] for r in rows})
    require(jacks in ([4,5,6,7],[5,6,7]) and n==12 and len(tab)==n*len(jacks)*6*(1+live),'missing rows')
    a=np.array([[row[f] for f in ['VM0','VM1','VM2']] for row in rows])*MV*.011
    if verbose:print('VM range and median V',np.round([a.min(),np.median(a),a.max()],3))
    summary=[]
    for j in jacks:
        currents=[]
        for s in [1,-1]:
            part=[r for r in rows if r['J']==j and r['sign']==s and r['PE7']==live]
            v=np.array([r['I']-r['I0'] for r in part])*MV/1.233
            currents.append(np.median(v))
            if verbose:print('J%d%s I proxy mA (min/median/max)'%(j,'+' if s==1 else '-'),np.round([v.min(),np.median(v),v.max()],1))
        for h in 'XYZ':
            def pairs(en,which):
                def value(i,s):
                    r=tab[j,h,i,s,en]
                    return r[which]-r['H0']
                return np.array([(value(i,1)-value(i,-1))*MV/2 for i in range(1,n+1)])
            dry=pairs(0,'H')
            sig=pairs(live,'H')
            dif=sig-dry if live else dry
            after=pairs(live,'H_after')-(pairs(0,'H_after') if live else 0)
            med,lo,hi=stat(dif)
            sign=0
            if live and lo>0 and np.median(sig)>0 and np.median(after)>0:sign=1
            if live and hi<0 and np.median(sig)<0 and np.median(after)<0:sign=-1
            status=('正' if sign>0 else '负' if sign<0 else '未分辨') if live else '仅背景'
            if verbose:print(h,'base/on/net, [3rd,10th], post mV',np.round([np.median(dry),np.median(sig),med,lo,hi,np.median(after)],2),status)
            summary.append([j,h,*np.round([*currents,np.median(dry),np.median(sig),med,lo,hi,np.median(after)],3),status])
    return summary
if __name__=='__main__':
    path=Path(sys.argv[1])
    rows=load_rows(path)
    summary=reduce(rows)
    if any(r['PE7'] for r in rows):
        dest=path.with_name(path.stem+'_分析.csv')
        with dest.open('w',encoding='utf-8-sig',newline='') as f:
            w=csv.writer(f);w.writerow(['J端子','霍尔','正命令测流估计_mA','负命令测流估计_mA','关桥差分_mV','开桥差分_mV','扣背景差分_mV','排序第3_mV','排序第10_mV','关断瞬间扣背景差分_mV','霍尔响应方向'])
            w.writerows(summary)
        print(dest)
