"""Offline only. No serial access or controller output. Keep pulse and placement conditions separate."""
from pathlib import Path
import csv
import numpy as np
from phase_reduce import load_rows, validate

root = Path(__file__).resolve().parent/'记录'
def read(fname):
    with (root/fname).open(encoding='utf-8-sig') as f:
        return list(csv.DictReader(f))
def save(fname,head,data):
    with (root/fname).open('w',encoding='utf-8-sig',newline='') as f:
        wr=csv.writer(f)
        wr.writerow(head)
        wr.writerows(data)
def numeric(rows,names):
    return np.array([[float(r[key]) for key in names.split()] for r in rows])
def pulse_table(path):
    records=load_rows(root/path)
    valid=[r for r in records if r['code']==0]
    table=validate(valid)
    return records,valid,table

empty,_,etab=pulse_table('按反馈配对_短脉冲实测_20261215_233846_843321.csv')
fixed,accepted,ftab=pulse_table('28mm_限位串扰实测_20261216_010106_723149.csv')
assert len(empty)==576 and len(accepted)==318 and len(fixed)==319 and fixed[-1]['code']==16 and fixed[-1]['I']==188
summary=[]
for j in range(4,8):
    for s in (1,-1):
        ok=[r for r in accepted if r['J']==j and r['sign']==s and r['PE7']==1]
        codes,base,vm=numeric(ok,'I I0 VM1').T
        bus=vm*36.3/4096
        # Approximate scaling at fixed time for unchanged R,L and sense gain, before chopping.
        y=base+(codes-base)*12/bus
        summary.append([j,s,len(ok),round(np.median(bus),3),np.median(codes),np.median(base),*np.round(np.percentile(y,[0,50,100]),2),int((y>185).sum())])
assert sum(i[2] for i in summary)==158
save('A_12V同脉宽估算_非通电结果.csv',['端子J','方向','有效脉冲数','实测脉冲前VM中位数_V','实测采样中位数_码','基线中位数_码','按12V折算最小_码','按12V折算中位数_码','按12V折算最大_码','折算超过185的条数'],summary)
# Apply the sign patterns to independent single-channel measurements, never treat the sum as observed motion.
def delta(table,j,h,n):
    def change(sign,en):
        r=table[j,h,n,sign,en]
        return r['H']-r['H0']
    return (change(1,1)-change(-1,1)-change(1,0)+change(-1,0))*3300/8192
detailed=[]
for tag,tab,count in [('空台',etab,12),('28mm锁定',ftab,6)]:
    for h in 'XY':
        channels=np.array([[delta(tab,j,h,n) for j in range(4,8)] for n in range(1,count+1)])
        for lab,sign in [('右偏',[-1,1,1,-1]),('远偏',[1,1,-1,-1])]:
            values=channels@sign
            print(tag,lab,h,'median (mV)',round(np.median(values),4),'positive',sum(values>0),'of',len(values))
            for n,d in enumerate(channels):
                detailed.append([tag,lab,h,n+1,*np.round(d,6),round(values[n],6)])
save('A_历史单路霍尔串扰合成_非实测位移.csv',['既有工况','A纠偏假设','传感器轴','轮次','J4半差mV','J5半差mV','J6半差mV','J7半差mV','带符号线性和mV'],detailed)
# Recheck measured 35 mm axis signs without sending any commands.
check=[]
for row in read('35mm_平移标定汇总.csv'):
    if row['代号'] not in ('XP','XM','YP','YM'):continue
    dx,dy=float(row['减回中基线HX_mV']),float(row['减回中基线HY_mV'])
    axis='X' if abs(dx)>abs(dy) else 'Y'
    loc=axis+('P' if (dx if axis=='X' else dy)<0 else 'M')
    check.append([row['代号'],dx,dy,loc,('一致' if loc==row['代号'] else '不一致')])
save('A_35mm历史位移符号核对.csv',['位置标签','HX变化_mV','HY变化_mV','按最大绝对变化及负斜率回读','标签复核'],check)
print('direction check',check)
for fname in ['20261216_012622_693718_v04d.csv','20261216_012855_858850_v04d.csv','20261216_012938_668048_v04d.csv']:
    lines=read(fname)
    d=numeric(lines,'ms VM_est_V X_mV Y_mV Z_mV error PE7 IN_high fault_lines')
    print(fname,len(d),'duration',(d[-1,0]-d[0,0])/1000,'breaks',sum(np.diff(d[:,0])!=96),'VM, XYZ medians',np.median(d[:,1:5],axis=0),'VM max',d[:,1].max(),'status',np.unique(d[:,5:],axis=0))
