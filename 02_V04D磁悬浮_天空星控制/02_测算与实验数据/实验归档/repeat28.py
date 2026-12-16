"""Compare independent placements from read-only COM7 logs, no I/O to target."""
from pathlib import Path
import csv, numpy as np,sys
from height_static import R
def read(fn,lo=0,hi=None):
    with (R/fn).open(encoding='utf-8-sig') as f:raw=list(csv.DictReader(f))[lo:hi]
    t=np.array([int(r['ms']) for r in raw])
    assert len(raw)>=32 and (np.diff(t)==96).all()
    assert all(r['error']==r['PE7']==r['IN_high']=='0' and r['fault_lines']=='15' and float(r['VM_est_V'])<.5 for r in raw)
    a=np.array([[float(r['Vref_mV'])*int(r[k])/4096 for k in ('X','Y','Z','T2')] for r in raw])
    trim=len(a)*5//36
    mean=np.sort(a,axis=0)[trim:-trim].mean(0)
    parts=[np.median(v,axis=0) for v in np.array_split(a,4)]
    return [fn,raw[0]['local_time'],raw[-1]['local_time'],len(a),*mean,*a.std(0),*np.ptp(parts,0)],mean
def compare(cases):
    result=[];values={}
    for tag,args in cases:
        row,values[tag]=read(*args)
        print(tag,row[1:4],np.round(row[4:8],3),'sd',np.round(row[8:12],3),'block median range',np.round(row[12:],3))
        result.append([tag,*row])
    with (R/'28mm_重复放置与零点.csv').open('w',encoding='utf-8-sig',newline='') as f:
        w=csv.writer(f)
        w.writerow(['阶段','文件','起点','终点','帧数']+[k+q+'_mV' for q in ['截尾均值','标准差','四段中位数极差'] for k in ['X','Y','Z','T2']])
        for r in result:w.writerow(r[:5]+[round(x,5) for x in r[5:]])
    b1,p1,b2=[values[t][:3] for t in ('空台1','限位1','空台2')]
    print('empty change',b2-b1,'first relative',p1-b1)
    if '限位2' in values:
        p2=values['限位2'][:3];diff=p2-b2-(p1-b1)
        print('second relative',p2-b2,'raw difference',p2-p1,'normalized difference',diff)
if __name__=='__main__':
    cases=[('空台1',('20261216_001946_336491_v04d.csv',)),('限位1',('20261216_003951_736223_v04d.csv',)),('移开复核',('20261216_004408_414425_v04d.csv',)),('空台2',('20261216_004448_653361_v04d.csv',))]
    cases.append(('限位2',(sys.argv[1] if len(sys.argv)>1 else '20261216_004850_597649_v04d.csv',int(sys.argv[2]) if len(sys.argv)>2 else 0,int(sys.argv[3]) if len(sys.argv)>3 else None)))
    compare(cases)
