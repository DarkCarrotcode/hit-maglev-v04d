"""Fit the lateral Hall-voltage response at fixed nominal 35 mm. Offline only."""
import csv,sys
from pathlib import Path
import numpy as np
root=Path(__file__).resolve().parent/'记录'
def readlog(fn):
    p=root/fn
    with p.open(encoding='utf-8-sig') as f:
        raw=[r for r in csv.DictReader(f) if r['VM_est_V']]
    with p.with_suffix('.marks').open(encoding='utf-8') as f:
        markers=[s.split() for s in f if s.strip()]
    t=np.array([int(r['ms']) for r in raw])
    a=np.array([[int(r[x])*float(r['Vref_mV'])/4096 for x in 'XYZ'] for r in raw])
    valid=np.array([r['PE7']=='0' and r['IN_high']=='0' and r['error']=='0' and r['fault_lines']=='15' and float(r['VM_est_V'])<.55 for r in raw])
    points={}
    for name,i,j in markers:
        b=(int(i)<=t)&(t<=int(j))
        assert b.sum()==36 and (np.diff(t[b])==96).all() and valid[b].all()
        points[name]=(t[b].mean(),np.sort(a[b],axis=0)[5:-5].mean(0),np.std(a[b],0),int(i),int(j))
    return t,a,points
def fit(points,x=3.,y=3.):
    ref=[p for p in points if p.startswith('O')]
    ref.sort(key=lambda k:points[k][0])
    rt=[points[p][0] for p in ref]
    vref=np.stack([points[p][1] for p in ref])
    def diff(k):
        a,b=points[k][:2]
        return b-np.array([np.interp(a,rt,r) for r in vref.T])
    mat=[]
    for plus,minus,step in [('XP','XM',x),('YP','YM',y)]:
        u=diff(plus);v=diff(minus)
        mat.append((u-v)/(2*step))
        print(plus,minus,'vs interpolated center',u.round(3),v.round(3),'asymmetry',((u+v)/2).round(3))
    M=np.array(mat).T
    print('Hxy (mV/mm)',M.round(4),'cond',np.linalg.cond(M),'singular values',np.linalg.svd(M,compute_uv=False))
    print('center span(mV)',np.ptp(vref,axis=0).round(3))
    return M,diff

def describe(points,M,diff):
    pos={'O1':(0,0),'XP':(3,0),'XM':(-3,0),'O2':(0,0),'YP':(0,3),'YM':(0,-3),'O3':(0,0)}
    print('H2 inverse (mm/mV)',np.linalg.pinv(M).round(4))
    for k in points:
        print(k,'V',points[k][1].round(2),'sd',points[k][2].round(2),'XY_backcalc',np.round(np.linalg.pinv(M)@diff(k),2))
    out=root/'35mm_平移标定汇总.csv'
    with out.open('w',encoding='utf-8-sig',newline='') as f:
        w=csv.writer(f)
        w.writerow(['代号','相对右移_mm','相对远移_mm','芯片起点_ms','芯片终点_ms','HX_mV','HY_mV','HZ_mV','HX标准差_mV','HY标准差_mV','HZ标准差_mV','减回中基线HX_mV','减回中基线HY_mV','减回中基线HZ_mV'])
        for k,(ts,u,sd,l,h) in points.items():
            w.writerow([k,*pos.get(k,('','')),l,h,*np.round(u,4),*np.round(sd,4),*np.round(diff(k),4)])
    with (root/'35mm_横向霍尔矩阵.csv').open('w',encoding='utf-8-sig',newline='') as f:
        w=csv.writer(f);w.writerow(['霍尔通道','右移_mV每mm','远移_mV每mm'])
        for k,d in enumerate(M):w.writerow([['J30 (PA1)','J31 (PA2)','J32 (PA3)'][k],*np.round(d,5)])
    print(out)
if __name__=='__main__':
    t,a,points=readlog(sys.argv[1])
    M,diff=fit(points)
    describe(points,M,diff)
