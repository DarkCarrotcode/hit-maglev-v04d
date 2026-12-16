"""Read static height observations, with measured ranges only; no motor or UART access."""
from pathlib import Path
import csv,numpy as np,sys
R=Path(__file__).resolve().parent/'记录'
def measure(fn):
    with (R/fn).open(encoding='utf-8-sig') as f:
        rows=list(csv.DictReader(f))
    assert all(r['error']==r['PE7']==r['IN_high']=='0' and r['fault_lines']=='15' and float(r['VM_est_V'])<.5 for r in rows)
    assert len(rows)>=20 and all(np.diff([int(r['ms']) for r in rows])==96)
    a=np.array([[int(r[n])*float(r['Vref_mV'])/4096 for n in 'XYZ'] for r in rows])
    trim=len(a)*5//36
    return len(a),np.sort(a,axis=0)[trim:-trim].mean(0),a.std(0),a.mean(0)
def records():
    points=[]
    for d,mark,fn in OBS:
        n,u,sd,mu=measure(fn)
        print(d,mark,n,'mean',mu.round(3),'trim',u.round(3),'sd',sd.round(3))
        points.append([d,mark,n,*u,*sd,*mu,fn])
    with (R/'35mm_平移标定汇总.csv').open(encoding='utf-8-sig') as f:
        c=[r for r in csv.DictReader(f) if r['代号'].startswith('O')]
    av=np.array([[float(r[k]) for k in ['HX_mV','HY_mV','HZ_mV']] for r in c])
    assert len(c)==3
    for r,v in zip(c,av):
        points.append([35,r['代号'],36,*v,*[float(r[k]) for k in ['HX标准差_mV','HY标准差_mV','HZ标准差_mV']],'','','','20261215_235842_345342_v04d.csv'])
    with (R/'Z轴_静态标定点.csv').open('w',encoding='utf-8-sig',newline='') as f:
        w=csv.writer(f);w.writerow(['标称气隙_mm','测点','帧数','X截尾均值_mV','Y截尾均值_mV','Z截尾均值_mV','X标准差_mV','Y标准差_mV','Z标准差_mV','X原均值_mV','Y原均值_mV','Z原均值_mV','原始文件'])
        for row in points:w.writerow([round(q,4) if isinstance(q,(np.floating,float)) else q for q in row])
    valid=[p for p in points if p[1]!='初读']
    gaps=sorted({p[0] for p in valid})
    v=np.stack([np.mean([p[3:6] for p in valid if p[0]==d],axis=0) for d in gaps])
    pairs=[(i,i+1) for i in range(len(gaps)-1)]
    if len(gaps)>2:pairs.append((0,len(gaps)-1))
    with (R/'Z轴_分段灵敏度.csv').open('w',encoding='utf-8-sig',newline='') as f:
        w=csv.writer(f);w.writerow(['下端_mm','上端_mm','X变化_mV','Y变化_mV','Z变化_mV','X平均斜率_mV每mm','Y平均斜率_mV每mm','Z平均斜率_mV每mm'])
        for i,j in pairs:
            delta=v[j]-v[i];s=delta/(gaps[j]-gaps[i]);print(gaps[i],gaps[j],delta.round(3),'slopes',s.round(4));w.writerow([gaps[i],gaps[j],*delta.round(4),*s.round(4)])
    return gaps,v

OBS=[[14,"初读","20261216_001412_010507_v04d.csv"],[14,"支架承力","20261216_001511_697485_v04d.csv"],[28,"独立限位_调整后","20261216_003951_736223_v04d.csv"]]
if __name__=="__main__":records()
