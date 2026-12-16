"""Reduce only the user-confirmed stationary data. Offline, no device connection."""
import csv, numpy as np
from height_static import R,measure
def read(name):
    with (R/name).open(encoding='utf-8-sig') as f:return list(csv.DictReader(f))
def select(data,names):
    return np.array([[float(r[k]) for k in names] for r in data])
slow='20261216_003951_736223_v04d.csv'
fast=['静态霍尔与测温1kHz_20261216_004213_432500.csv','静态霍尔与测温1kHz_20261216_004233_761393.csv']
def summarize():
    n,center,sd,avg=measure(slow)
    data=read(slow)
    assert len(data)==335
    print(data[0]['local_time'],data[-1]['local_time'],n,center,sd,avg)
    print('T medians', np.median(select(data,'T1_mV T2_mV T3_mV T4_mV VM_est_V'.split()),axis=0))
    z=read('Z轴_静态标定点.csv')
    def point(h):
        v=[r for r in z if float(r['标称气隙_mm'])==h and r['测点']!='初读']
        return select(v,['Z截尾均值_mV']).mean()
    z1,z2,z3=map(point,(14,28,35))
    print('3 points',z1,z2,z3,'linear estimate at 28',z1+(z3-z1)*14/21,'linear estimate from 28 mm',14+21*(z2-z1)/(z3-z1))
    records=[]
    chunks=[]
    for filename in fast:
        rows=read(filename)
        assert np.all(select(rows,['bad'])==0) and np.all(np.diff(select(rows,['ms'])[:,0])==1)
        assert all(row['stop']=='0' for row in rows[:-1]) and rows[-1]['stop']=='1'
        vs=select(rows,['VMdiv11','VM1','VM2','VM3','VM4'])
        assert (vs[:-1]<=100).all() and (vs[-1]>100).sum()==1
        v=select(rows,['X_sum6','Y_sum6','Z_sum6'])
        onboard=select(rows,['X_med3','Y_med3','Z_med3'])[2:]
        assert np.array_equal(onboard,np.median(np.lib.stride_tricks.sliding_window_view(v,3,axis=0),axis=-1))
        # Drop first two warmup frames and the last trigger frame.
        a=onboard[:-1]*3300/(6*4096)
        chunks.append(a)
        temp=select(rows[2:-1],['T1a','T2a2','T2b2','T3c2','T3d2'])*3300/4096
        tmed=np.median(temp,axis=0)
        print(filename,len(a),'xyz',a.mean(0).round(4),a.std(0).round(4),'temps',tmed.round(2),'vm',vs[-1])
        records.append([filename,len(a),*a.mean(0),*a.std(0),*tmed,*vs[-1]])
    with (R/'28mm_板端静态复测.csv').open('w',encoding='utf-8-sig',newline='') as f:
        w=csv.writer(f)
        w.writerow('原始记录,有效帧数,X均值_mV,Y均值_mV,Z均值_mV,X标准差_mV,Y标准差_mV,Z标准差_mV,T1中位_mV,T2接T1后末读中位_mV,T2接I2后末读中位_mV,T3接T1后末读中位_mV,T3接I2后末读中位_mV,触发VM第1码,触发VM第2码,触发VM第3码,触发VM第4码,触发VM第5码'.split(','))
        for row in records:w.writerow(row[:2]+[round(x,5) for x in row[2:]])
    a=np.vstack(chunks)
    print('pooled',len(a),a.mean(0),a.std(0),'abs delta',abs(chunks[0].mean(0)-chunks[1].mean(0)))
    print('abs p95',np.quantile(abs(a-np.median(a,axis=0)),.95,axis=0,method='higher'))
if __name__=='__main__':summarize()
