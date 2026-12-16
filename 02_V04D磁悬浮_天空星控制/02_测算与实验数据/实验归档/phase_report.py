"""Offline report for the two completed 2026-12-15 scans; no device access."""
import csv
from pathlib import Path
import numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.font_manager import FontProperties
from phase_reduce import load_rows,validate,MV
ROOT=Path(__file__).resolve().parent/'记录'
names=['按反馈配对_短脉冲实测_20261215_233846_843321.csv','中心霍尔_短脉冲实测_20261215_234114_045488.csv']
groups=[load_rows(ROOT/n) for n in names]
tables=[validate(rows) for rows in groups]
assert all(len(t)==576 for t in tables)
out=ROOT/'实物接线与电流复测_20261215'
pe=['E09','E13','E11','E14'];pd=['D12','D13','D14','D15']
def pairs(tab,j,n):
    def delta(i,s,e):
        v=tab[j,'Z',i,s,e]
        return np.array([v['H'],v['H_after']])-v['H0']
    return np.array([(delta(i,1,1)-delta(i,-1,1)-delta(i,1,0)+delta(i,-1,0))*MV/2 for i in range(1,n+1)])
def current(rows,j,s):
    data=[(v['I']-v['I0'])*MV/1.233 for v in rows if v['PE7'] and v['J']==j and v['sign']==s]
    assert len(data)==36 and min(data)>0
    return data
report=[]; traces=[]
for m in range(4):
    j=m+4
    currents=np.array([[current(rows,j,s) for s in (1,-1)] for rows in groups])
    d=[pairs(t,j,n) for t,n in zip(tables,[12,36])]
    joint=np.vstack(d)
    a=joint.mean(1)
    traces.append(a)
    med=np.median(currents.transpose(1,0,2).reshape(2,-1),axis=1)
    summary=[j,'J20.'+str(1+m*2),pe[m],'J20.'+str(2+m*2),pd[m],'J21.'+str(m+1),'C0'+str(m),*np.round(med,2),*np.round(np.median(d[0],0),3),*np.round(np.median(d[1],0),3),round(np.median(a),3),sum(a<0),sum(a==0),sum(a>0)]
    report.append(summary)
    print(*summary,'sorted 17/32',np.sort(a)[[16,31]].round(3))
with out.with_suffix('.csv').open('w',newline='',encoding='utf-8-sig') as f:
    w=csv.writer(f)
    w.writerow('J端子,IN1脚,IN1引脚,IN2脚,IN2引脚,测流脚,测流引脚,正命令电流幅值中位数_mA,反命令电流幅值中位数_mA,首轮Z导通中位_mV,首轮Z关断中位_mV,复核Z导通中位_mV,复核Z关断中位_mV,两时刻平均差分的中位数_mV,负向对数,零值对数,正向对数'.split(','))
    w.writerows(report)
with (ROOT/'中心霍尔逐对结果_20261215.csv').open('w',newline='',encoding='utf-8-sig') as f:
    w=csv.writer(f);w.writerow(['端子','轮次','对次','导通差分_mV','关断差分_mV','两时刻均值_mV'])
    for m in range(4):
        for k,(t,n) in enumerate(zip(tables,[12,36])):
            for i,(a,b) in enumerate(pairs(t,m+4,n)):
                w.writerow(['J'+str(m+4),k+1,i+1,round(a,4),round(b,4),round((a+b)/2,4)])
reg=FontProperties(fname='C:/Windows/Fonts/msyh.ttc')
bold=FontProperties(fname='C:/Windows/Fonts/msyhbd.ttc')
c='#122D43';dim='#46647A';teal='#007967';blue='#1F57A3'
fig=plt.figure(figsize=(12,6.6),dpi=145,facecolor='white')
def txt(x,y,t,sz=12,col=c,b=False,ha='left'):
    fig.text(x,y,t,fontsize=sz,fontproperties=bold if b else reg,color=col,ha=ha,va='center')
def rect(x,y,w,h,col):
    fig.add_artist(plt.Rectangle((x,y),w,h,facecolor=col,edgecolor='none',transform=fig.transFigure,zorder=-1))
txt(.04,.922,'V04D   四路线圈双向复测',23,c,True)
txt(.96,.92,'2026-12-15    /    空台    /    6.3 V    /    68 µs',12,dim,False,'right')
txt(.04,.842,'实物接线保留原样。程序将 J20 第 3 脚分配给 E13，第 5 脚分配给 E11。',13,blue,True)
rect(.04,.719,.92,.068,c)
xs=[.079,.21,.402,.583,.782,.909]
for x,t in zip(xs,['端子','正向 IN1','反向 IN2','电流反馈','正向 / mA','反向 / mA']):txt(x,.753,t,12,'white',True,'center')
for i,row in enumerate(report):
    y=.674-.082*i
    rect(.04,y-.039,.92,.08,'#F2F6F9' if i%2==0 else '#FAFCFD')
    for k,(x,v) in enumerate(zip(xs,[f'J{i+4}',row[1]+'  →  '+row[2],row[3]+'  →  '+row[4],row[5]+'  →  '+row[6],f'{row[7]:.1f}',f'{row[8]:.1f}'])):
        txt(x,y,v,13,blue if k==1 and i in (1,2) else teal if k>3 else c,True,'center')
txt(.04,.337,'每个方向 72 次有效采样。表中为采样时刻的电流幅值中位数，按板上测流电路标称值估算。',11,dim)
txt(.04,.245,'中心霍尔 Z 的正反向差分',15,c,True)
for i,row in enumerate(report):
    txt(.04+i*.235,.165,f'J{i+4}    {row[13]:+.2f} mV',14,teal,True)
    txt(.04+i*.235,.104,f'48 对中有 {row[14]} 对为负',11,dim)
txt(.04,.035,'每对先扣除关桥背景，再平均导通与关断两个时刻。差分方向描述传感器响应，浮子受力方向仍需另测。',10,dim)
fig.savefig(out.with_suffix('.png'))
plt.close(fig)
