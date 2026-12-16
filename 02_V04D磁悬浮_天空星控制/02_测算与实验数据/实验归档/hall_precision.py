"""Observed spread in V04D logs. No device access, actuation or model trajectories."""
from pathlib import Path
import csv
import numpy as np
root=Path(__file__).resolve().parent/'记录'
def rows(name):
    with (root/name).open(encoding='utf-8-sig') as f:
        return list(csv.DictReader(f))
def mat(raw,cols):
    return np.asarray([[float(r[k]) for k in cols] for r in raw])
def rawdiagnostic(name):
    data=rows(name)
    assert all(r['error']==r['PE7']==r['IN_high']=='0' and r['fault_lines']=='15' and float(r['VM_est_V'])<.55 for r in data)
    assert np.all(np.diff([int(r['ms']) for r in data])==96)
    return mat(data,'XYZ')*mat(data,['Vref_mV'])/4096
def main():
    m=mat(rows('35mm_横向霍尔矩阵.csv'),['右移_mV每mm','远移_mV每mm'])[:2]
    h=mat(rows('Z轴_分段灵敏度.csv'),['下端_mm','上端_mm','Z平均斜率_mV每mm'])
    z=h[(h[:,0]==14)&(h[:,1]==35),2].item()
    slopes=np.array([m[0,0],m[1,1],z])
    def eq(a):return np.asarray(a)/slopes
    def xy(a):return np.asarray(a)[...,:2]@np.linalg.inv(m).T
    raw=rows('霍尔1kHz_板端滤波_20261216_002508_799662.csv')
    assert len(raw)==2048 and all(r['stop']==r['bad']=='0' for r in raw)
    assert np.array_equal(mat(raw,['ms'])[:,0],np.arange(2048))
    f=mat(raw[2:], [c+'_med3' for c in 'XYZ'])*3300/(4096*6)
    assert np.allclose(f,mat(raw[2:],[c+'_filt_mV' for c in 'XYZ']),rtol=0,atol=.00001)
    diff=f-np.median(f,axis=0)
    points=rows('35mm_平移标定汇总.csv')
    center=mat([r for r in points if r['代号'].startswith('O')],['HX_mV','HY_mV','HZ_mV'])
    assert len(center)==3
    last=rawdiagnostic('20261216_001946_336491_v04d.csv')
    orig=rawdiagnostic('20261215_235708_941737_v04d.csv')
    shift=last.mean(0)-orig.mean(0)
    print('main slopes',slopes,'p95 xy with cross',np.quantile(abs(xy(diff)),.95,axis=0,method='higher'))
    print('center span xy with cross',np.ptp(xy(center),axis=0),'empty shift with cross',xy(shift))
    out=[
      ('空台2046帧·标准差',f.std(0)),
      ('空台2046帧·相对中位数绝对偏差P95',np.quantile(abs(diff),.95,axis=0,method='higher')),
      ('空台2046帧·相对中位数绝对偏差最大值',abs(diff).max(0)),
      ('35mm三次回中·各通道均值极差',np.ptp(center,axis=0)),
      ('两次空台·两段均值差绝对值',abs(shift))]
    print('actual shift mV',shift)
    with (root/'实测波动与零点差_20261216.csv').open('w',encoding='utf-8-sig',newline='') as f:
        w=csv.writer(f)
        w.writerow(['统计项','X_mV','Y_mV','Z_mV','X主斜率等效_mm','Y主斜率等效_mm','Z跨段斜率等效_mm'])
        for label,v in out:
            print(label,v.round(5),abs(eq(v)).round(5))
            w.writerow([label,*v.round(5),*abs(eq(v)).round(5)])
    print('center spread w.r.t. average in mm',eq(center-center.mean(0)))
    print('main axis 3mm signal magnitudes',abs(slopes[:2])*3)
    print('cross A effect on B per 3mm',m[1,0]*3/m[1,1],m[0,1]*3/m[0,0])
if __name__=='__main__':main()
