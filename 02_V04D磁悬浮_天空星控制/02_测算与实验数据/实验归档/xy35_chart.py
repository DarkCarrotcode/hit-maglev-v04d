"""Render from the marked raw samples. No hardware access."""
from xy35 import *
import matplotlib as mpl
mpl.use('Agg')
from matplotlib import pyplot as plt,font_manager
from matplotlib.patches import Rectangle
mpl.rcParams.update({'font.family':font_manager.FontProperties(fname='C:/Windows/Fonts/msyh.ttc').get_name(),'axes.unicode_minus':False,'font.size':11})
t,a,points=readlog(sys.argv[1]);M,diff=fit(points)
ink='#163047';blue='#1057A0';green='#007865';amber='#BD5112';dim='#476174'
fig=plt.figure(figsize=(12.4,7.6),dpi=155,facecolor='white')
def text(x,y,val,sz=12,color=ink,bold=False,align='left'):
    fig.text(x,y,val,ha=align,va='center',fontsize=sz,color=color,weight='bold' if bold else 'normal')
text(.045,.934,'浮子平移与三路霍尔响应',22,ink,True)
text(.96,.934,'V04D    /    J1 断电    /    标称气隙 35 mm',12,dim,False,'right')
text(.045,.868,'从操作者视角看，向右为 +X，远离操作者为 +Y。位移以磁环中心为基准，每个标定点取 36 帧。',12,dim)
labels=['J30  X','J31  Y','J32  Z'];colors=[blue,green,amber]
for j,(neg,pos,xt) in enumerate([('XM','XP',['左 3','中心','右 3']),('YM','YP',['近 3','中心','远 3'])]):
    ax=fig.add_axes([.075+j*.32,.412,.262,.338])
    ax.grid(True,axis='y',color='#DCE6EC',linewidth=.8)
    ax.set_axisbelow(True)
    ax.spines[['top','right','left']].set_visible(False)
    ax.spines['bottom'].set_color('#ABBAC7')
    ax.tick_params(colors=dim,length=0,pad=5)
    ax.axhline(0,color='#99B1BE',lw=1)
    for i in range(3):
        y=np.array([diff(neg)[i],0,diff(pos)[i]])
        ax.plot([-3,0,3],y,marker=['o','s','^'][i],ms=6.6,lw=2.2,color=colors[i],label=labels[i])
    ax.set_xticks([-3,0,3],xt)
    ax.set_xlim(-3.65,3.65)
    bound=max(np.max(abs(diff(k))) for k in ('XP','XM','YP','YM'))
    ax.set_ylim(-bound*1.20,bound*1.20)
    ax.set_title(['左右平移  /  mm','前后平移  /  mm'][j],color=ink,fontweight='bold',pad=13)
    if not j:ax.set_ylabel('相对回中基线的电压变化  /  mV',color=dim,labelpad=8)
text(.825,.780,'横向灵敏度估计  /  mV/mm',12,ink,True,'center')
for i,h in enumerate(['测点','向右','向远']):
    text([.728,.826,.913][i],.705,h,11,dim,True,'center')
for i,row in enumerate(M):
    y=.638-i*.070
    text(.728,y,labels[i],12,colors[i],True,'center')
    for j,w in enumerate(row):text([.826,.913][j],y,f'{w:+.2f}',13,ink,True,'center')
text(.826,.405,'已按各次回中的时间插值扣零',10,dim,False,'center')
centers=np.stack([u[1] for k,u in points.items() if k.startswith('O')])
rect=Rectangle((.044,.06),.916,.233,facecolor='#F0F6F8',edgecolor='none',transform=fig.transFigure,zorder=-1)
fig.add_artist(rect)
text(.068,.244,'回中与定位误差',13,ink,True)
text(.068,.189,'三次回中均值的极差（X / Y / Z）为  '+'  /  '.join('%.1f'%d for d in np.ptp(centers,0))+'  mV。',11,dim)
text(.068,.143,'若两端实际相距 4～8 mm，且只考虑间距误差，斜率幅值约为表中数值的 0.75～1.50 倍。',11,dim)
text(.068,.098,'曲线连接三个标定点。该结果只描述当前高度附近的位置检测，未测量线圈对浮子的作用力。',11,dim)
fig.savefig(root/'35mm_平移标定.png');plt.close(fig)
