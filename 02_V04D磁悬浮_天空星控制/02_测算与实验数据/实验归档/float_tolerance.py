"""Offline sensitivity check. Same 137 g, 1 kHz nominal model and IC as loop_results.py.
No serial, SWD, GPIO or power commands. Directional tests change one physical axis at a time."""
import numpy as np
from itertools import product
import csv
from pathlib import Path
folder=Path(__file__).resolve().parent/'记录'/'天空星闭环计算'
H=np.array([[8,.6,.4],[-.4,7.5,.6],[.5,-.5,-19.]])
A=np.array([[-.16,.16,.16,-.16],[.16,.16,-.16,-.16],[.13,.13,.13,.13]])
allocator=np.linalg.pinv(A)
m=.137;kz=4*m*9.80665/(.018+.018/((1.2/m)**.25-1))
kp=np.array([.4*kz+324*m,.4*kz+324*m,140*m]);kd=28.8*m
grid=list(product([.9,1.,1.1],repeat=6));nom=grid.index((1.,)*6)
extra=np.ones((4,6));extra[np.arange(4),[0,1,3,4]]=-1
name=['幅值组合']*len(grid)+['X位置斜率反向','Y位置斜率反向','X力方向反向','Y力方向反向']
name[nom]='标称'
g=np.vstack((grid,extra));n=len(g)
# Columns of H scale with displacement sensitivity; rows of A scale by force direction.
pos=np.tile([.45,-.2,.15],(n,1));vel=np.zeros_like(pos);dv=vel.copy()
i=np.zeros((n,4));prev=i.copy()
leave=np.zeros(n,dtype=int);clipped=leave.copy()
peak=np.zeros(n);last=np.zeros(n);settled=leave.copy()
trace=[]
for k in range(2000):
    obs=pos*g[:,:3] # inv(H) H diag(g) pos, correct bias, no tilt or noise
    if k:dv=(dv*15/16+(obs-old)/.016)
    old=obs
    req=(-kp*obs-kd*dv)@allocator.T
    amp=np.max(np.abs(req),axis=1)
    active=leave==0
    peak[active]=np.maximum(peak[active],amp[active])
    clipped+=active&(amp>=200)
    u=req/np.maximum(1,amp[:,None]/200)
    if k%10==0:trace.append([*pos[nom],*u[nom]])
    i+=(1-np.exp(-1/1.5))*(prev-i);prev=u
    force=(i@A.T)*g[:,3:]+np.array([.4*kz,.4*kz,-kz])*pos
    force[:,2]-=1.2*vel[:,2]
    vel[active]+=force[active]*.001/m
    pos[active]+=vel[active]*.001
    leave[active&np.any(abs(pos)>[2.5,2.5,1.5],axis=1)]=k+1
    outside=np.max(abs(pos),axis=1)>.1
    settled[outside]=k+1
    if k>=1800:last=np.maximum(last,np.max(abs(pos),axis=1))
with (folder/'模型轨迹.csv').open(encoding='utf-8-sig') as f:
    baseline=np.array([[float(u) for u in row[2:]] for row in csv.reader(f) if row[0]=='模型方向一致'])
err=np.max(np.abs(np.array(trace)-baseline),axis=0)
print('nominal differences at original 10 ms log points',err)
assert leave[nom]==0 and max(err[:3])<.001 and max(err[3:])<.3
passed=(leave==0)&(last<.1)
fn=folder/'137g_幅值与方向误差对照.csv'
with fn.open('w',encoding='utf-8-sig',newline='') as f:
    w=csv.writer(f);w.writerow(['模型工况','X测量比例','Y测量比例','Z测量比例','X力比例','Y力比例','Z力比例','越出模型范围_ms','未限幅最大需求_mA','触限帧数','末200ms各轴偏差小于0.1mm','最后超出0.1mm时刻_ms'])
    for j in range(n):
        w.writerow([name[j],*g[j],leave[j] or '',round(peak[j],3),clipped[j],int(passed[j]),settled[j] if passed[j] else ''])
print('729 cases passing, cases clipping, max requested mA, last excursion ms',sum(passed[:-4]),sum(clipped[:-4]>0),peak[:-4].max(),settled[:-4].max())
print('single-axis sign cases exit ms',leave[-4:],'nominal last excursion ms',settled[nom])
print(fn)
