"""V04D 浮子三平移自由度仿真。SI 制，输出的列单位见 CSV。输入均为模型条件。"""
import numpy as np
import math,csv,json
from pathlib import Path
from collections import deque
from key_logic import height_series
root=Path(__file__).resolve().parent
T=.001;g=9.80665;F10=1.2*g
# 以空载平衡气隙和 10 mm 处净托力确定长度偏置
def offset(he=.028,n=4):
    return (he-.010)/((1.2/.137)**(1/n)-1)-.010
A0=offset()
def h0(m,n=4,he=.028):
    a0=offset(he,n)
    return (.010+a0)*(1.2/m)**(1/n)-a0
def lift(h):return F10*((.010+A0)/(h+A0))**4
S=np.array([[-1,1,1,-1],[1,1,-1,-1],[1,1,1,1.]])
H=np.array([[8.,.6,.4],[-.4,7.5,.6],[.5,-.5,-19.]])
D=np.array([[.012],[.012],[.008]])*S
init=[[.45,-.2,.15],[-.35,.4,-.1],[.25,.3,.2]]
def run(m=.3,j=0,duration=60.,mode='PD',F=1.,G=1.,C=1.,delay=0,drift=1.,goal=0.,Q=1.,Dhat=1.,L=1.,load=True):
    hi=h0(m);kz=4*m*g/(hi+A0);ku=.4*kz
    b=np.array([.26,.26,.22]) if m>.2 else np.array([.16,.16,.13])
    kp=ku+324*m;kd=28.8*m
    K=np.array([kp,kp,140*m]);Kv=np.array([kd,kd,28.8*m])
    if mode=='P':Kv*=0
    if mode=='off':K*=0;Kv*=0
    q=np.array(init[j])*1e-3;v=np.zeros(3);vel=v.copy();pre=None
    i=np.zeros(4);u=i.copy();inv=np.linalg.inv(H);M=S.T/(4*b);B=S*b[:,None]
    mem=deque([i.copy() for _ in range(delay+1)])
    rng=np.random.default_rng(407+j+int(m*1000))
    rngnoise=rng.normal(size=(round(duration/T),3))*.00035*Q
    a=1-math.exp(-T/(.0015*L));beta=T/(.015+T)
    arr=np.zeros((len(rngnoise),14))
    key_rows=height_series(1 if goal>0 else -1) if abs(goal)==.30 else None
    for k,noise in enumerate(rngnoise):
        t=k*T
        z=1.65+H@q*G+D@i+noise
        if Q:z=np.round(z*4096/3.3).clip(0,4095)*3.3/4096
        y=inv@(z-1.65-Dhat*D@i)
        if pre is not None:vel+=beta*((y-pre)/T-vel)
        pre=y
        r=key_rows[k][4]*.001 if key_rows is not None and k<4000 else (goal*.001 if .5<=t<2.5 else 0.)
        f=-K*y-Kv*vel
        f[2]+=K[2]*r+(m*g-lift(hi+r))
        u=M@f
        scale=max(1.,np.max(np.abs(u))/(.2*C))
        u/=scale
        arr[k]=[t,*q,*i,scale,r,*y,hi+q[2]]
        mem.append(u);i+=a*(mem.popleft()-i)
        force=F*(B@i)
        force[:2]+=ku*drift*q[:2]
        force[2]+=lift(hi+q[2])-m*g-1.2*v[2]
        if load:
            if 15<=t<15.08:force[0]+=.045
            if 35<=t<35.08:force[1]-=.045
            if 48<=t<48.08:force[2]-=.045
        v+=force*T/m;q+=T*v
        if np.max(np.abs(q[:2]))>.0025 or abs(q[2])>.0015:
            return arr[:k+1],False
    return arr,True
def metrics(a,good):
    q=a[:,1:4]*1e3;t=a[:,0];i=a[:,4:8];rad=np.linalg.norm(q[:,:2],axis=1)
    def sett(U,t0=0,t1=1):
        x=t[(t>=t0)&(t<t1)&(U>.1)]
        return round(x[-1]-t0+T,4) if len(x) else 0.
    w=(t>=2)&(t<14)
    out=dict(h0_mm=(a[0,13]-a[0,3])*1000,ok=bool(good),dur=round(t[-1]+T,4),peak=rad.max(),zpk=abs(q[:,2]).max(),ipk=np.max(abs(i)),sat=np.mean(a[:,8]>1)*100,ts=sett(rad),end=rad[-1])
    if t[-1]>50:
        out.update(xpk=abs(q[15000:16000,0]).max(),ypk=abs(q[35000:36000,1]).max(),zp=abs(q[48000:49000,2]).max(),tx=sett(rad,15.08,16),rms=np.sqrt(np.mean(rad[w]**2)),p=4.2*np.sum(i**2,axis=1).mean(),ir=np.sqrt((i**2).mean(0)).max())
    return out
def save(name,a):
    np.savetxt(root/(name+'.csv'),a,delimiter=',',fmt='%.9g',header='t_s,x_m,y_m,z_m,i1_A,i2_A,i3_A,i4_A,limit_factor,z_ref_m,xhat_m,yhat_m,zhat_m,gap_m',comments='')
if __name__=='__main__':
    res={}
    for m in [.137,.3]:
        print('m, h0, kz',m,h0(m),4*m*g/(h0(m)+A0))
        for j in range(3):
            name='m%d_%s'%(m*1000,j+1);A,ok=run(m,j)
            res[name]=metrics(A,ok)
            save(name,A)
    for name,opts in [('off',dict(mode='off')),('P',dict(mode='P')),('PD',{}),('F070',dict(F=.7)),('F050',dict(F=.5)),('F040',dict(F=.4)),('d5',dict(delay=5)),('d15',dict(delay=15)),('d30',dict(delay=30)),('H075',dict(G=.75)),('noD',dict(Dhat=0.)),('tau2',dict(L=2.)),('cap',dict(C=.5)),('h137p',dict(m=.137,goal=.30)),('h137n',dict(m=.137,goal=-.30)),('h300p',dict(m=.3,goal=.30)),('h300n',dict(m=.3,goal=-.30)),('stress',dict(m=.3,goal=1.0))]:
        A,ok=run(duration=4,**opts);res[name]=metrics(A,ok)
        if name.startswith('h') or name=='stress':
            res[name]['ref_mm']=opts['goal']
            if ok:
                segment=A[(A[:,0]>=1.6)&(A[:,0]<2.4)]
                res[name]['meanZ']=float(np.mean(segment[:,3])*1000)
                res[name]['meanH']=float(np.mean(segment[:,-1])*1000)
                res[name]['backZ']=float(np.mean(A[(A[:,0]>=3.2)&(A[:,0]<4.0),3])*1000)
                res[name]['meanI']=float(np.mean(segment[:,4:8]))
                res[name]['sat_on']=float(100*np.mean(segment[:,8]>1))
        save(name,A)
    for k,d in res.items():print(k,','.join(f'{key}={v:.5g}' for key,v in d.items()))
    (root/'summary.json').write_text(json.dumps(res,indent=2),encoding='utf8')
