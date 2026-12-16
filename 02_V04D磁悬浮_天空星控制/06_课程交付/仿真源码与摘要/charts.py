from simulate import *
import matplotlib as mpl
mpl.use('Agg')
import matplotlib.pyplot as p
from matplotlib.patches import Circle,Rectangle
from matplotlib import font_manager as fm
f=Path('C:/Windows/Fonts/msyh.ttc')
if f.exists():fm.fontManager.addfont(str(f))
mpl.rcParams.update({'font.family':['Microsoft YaHei','DejaVu Sans'],'font.size':11,'axes.spines.right':False,'axes.spines.top':False,'axes.unicode_minus':False,'lines.linewidth':1.55,'axes.grid':True,'axes.axisbelow':True,'grid.color':'#dce3e6','grid.linewidth':.65,'axes.edgecolor':'#708795','legend.frameon':False,'legend.fontsize':10,'xtick.labelsize':10,'ytick.labelsize':10})
c=['#005789','#c15519','#008476','#7c528e'];p.rcParams['axes.prop_cycle']=mpl.cycler(color=c)
def data(s):return np.loadtxt(root/(s+'.csv'),delimiter=',',skiprows=1)
def ax(h=3.8,n=1,cols=1):return p.subplots(n,cols,figsize=(7.35,h),layout='constrained')
def done(i):p.savefig(root/(i+'.png'),dpi=245,bbox_inches='tight',pad_inches=.07);p.close()
def lab(a,x,y,leg=True):
 a.set(xlabel=x,ylabel=y)
 if leg:a.legend()
fig,a=ax(3.55);z=np.linspace(9.4,34,350)
def support(he):
 off=offset(he)*1000
 return 1200*((10+off)/(z+off))**4
a.fill_between(z,support(.027),support(.029),color='#b5d8ed',alpha=.76,label='空载气隙 27～29 mm 对应的曲线范围')
a.plot(z,support(.028),label='空载气隙 28 mm',color=c[0],lw=2)
for m in [.137,.300]:
 h=h0(m)*1000;a.axhline(m*1e3,color='#415868',lw=.9,ls=':');a.scatter(h,m*1e3,c=c[1],zorder=5)
 a.annotate('%d g，%.2f mm'%(m*1000,h),xy=(h,m*1000),xytext=(h-1.7 if m<.2 else h+.45,m*1000+(290 if m>.2 else 248)),fontsize=10.3,arrowprops=dict(arrowstyle='-',lw=.9,color='#334d5c'),bbox=dict(fc='white',ec='none',alpha=.96,pad=.3))
a.scatter(10,1200,color='k',s=24,zorder=10);a.text(10.6,1188,'10 mm，1200 g',size=10)
a.set_ylim(0,1360);a.set_xlim(9,34.5);a.set_xticks([10,13,16,19,22,25,28,31,34]);lab(a,'气隙 h / mm','等效托力读数 / g',False);a.legend(loc='upper right',fontsize=9.5);done('static')
fig,a=ax(3.6);t=np.linspace(0,.006,380)
for u in [.5,1,1.5]:a.plot(t*1e3,u/4.2*(1-np.exp(-t*4.2/.0041)),label='等效电压 %.1f V'%u)
a.axhline(.243,color='#5f4540',ls='--',lw=1.2);a.text(2.43,.25,'0.243 A 典型斩波门限',size=10)
a.axvline(.976,ls=':',color='gray');a.legend(loc='lower right',ncol=1,fontsize=9);a.set_xlim(0,6);a.set_ylim(0,.38);lab(a,'时间 / ms','线性 RL 模型电流 / A',False);done('RL')
fig,a=ax(3.60,2)
from key_logic import move
labels=['起始','单击','双击','双击','单击']
levels=[0]
for step in (1,-1,-1,1):levels.append(move(levels[-1],step))
for j,m in enumerate([.137,.3]):
 b=a[j];h=h0(m)*1000;u=np.arange(6)
 val=h+.30*np.array(levels+[0])
 b.step(u,val,where='post',color=c[j],lw=2.0)
 b.scatter(u[:-1]+.5,val[:-1],s=24,color=c[j],zorder=6)
 b.set_xlim(0,5);b.set_ylim(h-.48,h+.52)
 b.set_xticks(u[:-1]+.5,labels if j else ['']*5)
 b.set_yticks(h+np.linspace(-.30,.30,3));b.yaxis.set_major_formatter(mpl.ticker.FormatStrFormatter('%.2f'))
 b.set_ylabel('目标气隙 / mm')
 b.text(.02,.83,['空载 137 g','满载 300 g'][j],transform=b.transAxes,color=c[j],weight='bold',fontsize=10.5)
 b.grid(axis='x',visible=False)
 b.tick_params(axis='x',length=0)
a[1].set_xlabel('KEY 操作顺序')
done('reference')
fig,a=ax(4.25,2)
for i,(s,txt) in enumerate([('off','无反馈'),('P','仅比例'),('PD','比例与滤波微分')]):
 A=data(s);a[0].plot(A[:,0],A[:,1]*1000,label=txt,c=c[i]);a[0].set_xlim(0,1.5)
lab(a[0],'时间 / s','X 位移 / mm');a[0].legend(ncol=3,loc='upper left',fontsize=9);a[0].set_ylim(-2.85,3.9)
for i,m in enumerate(['m137_1','m300_1']):
 A=data(m)[:480];a[1].plot(A[:,0],np.linalg.norm(A[:,1:3],axis=1)*1000,label=m[1:4]+' g')
a[1].axhline(.1,c='0.3',ls='--',lw=.9);a[1].set_xlim(0,.45);lab(a[1],'释放后时间 / s','径向偏差 / mm');done('ctrl')
fig,a=ax(4.3,2)
A=data('m300_1');x=A[:,0]
for j,tag in enumerate(['X','Y','Z']):a[0].plot(x[::5],A[::5,j+1]*1000,lw=.52,label=tag)
a[0].set_xlim(0,60);a[0].legend(ncol=3,loc='upper right');a[0].set_ylabel('位置偏差 / mm');a[0].set_ylim(-.46,.6)
a[1].plot(x[::5],np.max(abs(A[::5,4:8]),axis=1),lw=.48);a[1].axhline(.2,c=c[1],ls='--');a[1].set_xlim(0,60);a[1].set_ylim(0,.23);lab(a[1],'时间 / s','最大支路电流幅值 / A',False)
for z in [15,35,48]:
 for sub in a:sub.axvline(z,ls=':',lw=.9,c='0.3')
done('long')
fig,a=ax(4.2,2)
for m in ['m137_1','m300_1']:
 A=data(m)[14950:15600];a[0].plot(A[:,0]-15,A[:,1]*1000,label=m[1:4]+' g',lw=1.5)
a[0].axvspan(0,.08,color='#aaaaaa',alpha=.25);lab(a[0],'相对施力时刻 / s','X 位移 / mm')
for j in range(4):a[1].plot(A[:,0]-15,A[:,4+j],label='J'+str(4+j),lw=.85)
a[1].set_ylim(-.235,.235);lab(a[1],'相对施力时刻 / s','300 g 支路电流 / A');a[1].legend(ncol=4,loc='upper right',fontsize=9);done('dist')
fig,a=ax(4.35,2)
for j,key in enumerate(['137','300']):
 b=a[j]
 for t,tag in enumerate(['p','n']):
  A=data('h'+key+tag)
  b.plot(A[:,0],A[:,3]*1000,c=c[t],label=['上调','下调'][t],lw=1.55)
  b.plot(A[:,0],A[:,9]*1000,ls='--',c='#555555',lw=1.15,label='给定' if not t else None)
 b.set_xlim(0,4);b.set_ylim(-.45,.61);b.set_yticks([-.3,0,.3])
 b.text(.017,.88,key+' g',fontsize=10.5,weight='bold',transform=b.transAxes)
 b.legend(ncol=3,loc='upper right',fontsize=9.5,borderaxespad=.15)
 lab(b,'时间 / s' if j else '','相对位移 / mm',False)
done('height')
fig,a=ax(4.2,2)
for j,ser in enumerate([[('PD','标称值'),('F070','力系数 70%'),('F050','力系数 50%')],[('d5','附加 5 ms'),('d15','附加 15 ms'),('d30','附加 30 ms')]]):
 for i,(key,label) in enumerate(ser):
  A=data(key);a[j].plot(A[:,0],A[:,1]*1000,label=label)
 a[j].set_xlim(0,.65);lab(a[j],'时间 / s','X 位移 / mm');a[j].legend(ncol=3,loc='upper right',fontsize=9);a[j].set_ylim(-2.85,3.9)
done('sens')
fig,a=ax(3.35,1,2)
for j in range(2):
 b=a[j];b.set_aspect('equal');b.axis('off');b.set(xlim=(-57,57),ylim=(-56,58))
 b.add_patch(Circle((0,0),40,fill=False,edgecolor='#e0e6e9',lw=30))
 for k,(xx,yy) in enumerate(zip(S[0],S[1])):
  x,y=13.5*xx,13.5*yy;sgn=-S[j,k];cl=c[0] if sgn>0 else c[1];b.add_patch(Circle((x,y),9.5,color=cl));b.text(x,y,'J'+str(4+k)+('+' if sgn>0 else '−'),va='center',ha='center',color='white',weight='bold')
 b.annotate('',xy=(-40 if j==0 else 0,-40 if j else 0),xytext=(0,0),arrowprops=dict(arrowstyle='->',lw=2.2,color='#102e48'))
 b.text(0,53,['向左纠偏（−X）','向下方纠偏（−Y）'][j],ha='center',size=12)
 b.text(0,-54,['正、负、负、正','负、负、正、正'][j],ha='center',size=10)
done('signs')
print('Generated 9 charts')
