"""Offline plotting for the stopped fixture test only."""
from fixture28_analysis import root,trial,load_rows,csv,np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib import font_manager
font_manager.fontManager.addfont('C:/Windows/Fonts/msyh.ttc')
plt.rcParams.update({'font.family':'Microsoft YaHei','axes.unicode_minus':False,'text.color':'#132e44','axes.labelcolor':'#435969','xtick.color':'#345268','ytick.color':'#345268','font.size':11})
rows=load_rows(trial)
with (root/'28mm_串扰逐对.csv').open(encoding='utf-8-sig') as f:records=list(csv.DictReader(f))
fig=plt.figure(figsize=(12.5,6.8),facecolor='#f6f9fb')
fig.text(.06,.917,'28 mm 限位测试  /  线圈电流反馈与霍尔串扰',fontsize=21,weight='bold')
fig.text(.06,.86,'137 g 浮子固定   ·   6.3 V 电源   ·   68 µs 单脉冲   ·   158 条有效带电记录，79 组完整对照',color='#435969',fontsize=12)
a=fig.add_axes([.072,.25,.4,.48]);b=fig.add_axes([.557,.25,.403,.48])
for ax in [a,b]:
    ax.set_facecolor('#ffffff')
    for sp in ax.spines.values():sp.set_visible(False)
    ax.grid(axis='y',color='#dae5eb',lw=.9);ax.set_axisbelow(True)
a.set_title('J7 正向测流原码',loc='left',pad=15,fontsize=14,weight='bold')
s=[r for r in rows if r['J']==7 and r['sign']==1 and r['PE7']==1]
assert len(s)==20 and s[-1]['code']==16
v=np.array([r['I'] for r in s])
a.plot(np.arange(1,20),v[:-1],color='#166b76',marker='o',ms=4,lw=1.4)
a.scatter(20,v[-1],c='#c44a36',s=60,zorder=3)
a.axhline(185,color='#c44a36',lw=1.2,ls='--')
a.text(1.1,189,'软件停止线 185',color='#a43a28',size=10)
a.text(19.9,170,'第 20 次读到 188，停止',color='#a43a28',ha='right',fontsize=10)
a.text(1,123,'前 19 次为 104～113 码',color='#166b76')
a.set(ylim=(85,205),xlim=(.3,21),xticks=[1,5,10,15,20],xlabel='J7 正向脉冲序号',ylabel='ADC 原码')
b.set_title('各线圈对三路霍尔的影响',loc='left',pad=15,fontsize=14,weight='bold')
b.axhline(0,c='#708799',lw=1)
for i,(h,color) in enumerate(zip('XYZ',['#3266a8','#148276','#a96c00'])):
    for j in range(4,8):
        v=np.array([float(q['脉冲中差分_mV']) for q in records if int(q['端子J'])==j and q['霍尔']==h])
        dx=j+(i-1)*.24
        inside=np.abs(v)<=4.6
        b.scatter(dx+np.linspace(-.066,.066,len(v))[inside],v[inside],s=21,c=color,alpha=.48,edgecolors='none')
        b.hlines(np.median(v),dx-.095,dx+.095,color=color,lw=3.3,label=h if j==4 else None)
        if not inside.all():
            b.annotate('X  +19.34 mV',xy=(dx,4.38),xytext=(dx+.32,3.65),ha='left',fontsize=9,color=color,arrowprops=dict(arrowstyle='->',color=color))
b.legend(ncol=3,loc='upper left',frameon=False,fontsize=9,handlelength=1.4,columnspacing=.9)
b.set(ylim=(-4.6,4.7),xlim=(3.45,7.55),xticks=[4,5,6,7],xticklabels=['J4','J5','J6','J7'],ylabel='扣除关桥背景后的半差 / mV',xlabel='点为单组结果，横线为中位数')
fig.text(.06,.102,'左图保留触发停止的第 319 条记录。右图每个通道有 6～7 组正反向对照，J6 的一个超出纵轴范围的值已标注。',fontsize=10,color='#435969')
fig.text(.06,.055,'霍尔响应代表固定浮子时的测量变化，不能直接换算为浮子受力方向。',fontsize=10,color='#435969')
fig.savefig(root/'28mm_限位脉冲实测.png',dpi=165)
fig.set_size_inches(12.5,6.8)
fig.savefig(root.parent/'fixture28_preview.png',dpi=87)
