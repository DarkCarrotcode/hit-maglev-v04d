"""Compare two restrained placements with no nominal shift assumed. No device I/O."""
from repeat28 import read, R, csv, np
from point28 import read as raw_rows,select
def slow(filename):
    read(filename)
    rows=raw_rows(filename)
    return select(rows,list('XYZ'))*select(rows,['Vref_mV'])/4096
def fast(filename):
    rows=raw_rows(filename)
    assert np.all(select(rows,['bad'])==0)
    assert np.all(select(rows[:-1],['stop'])==0)
    stop=int(rows[-1]['stop'])
    assert np.all(np.diff(select(rows,['ms'])[:,0])==1)
    raw=select(rows,['X_sum6','Y_sum6','Z_sum6'])
    board=select(rows,['X_med3','Y_med3','Z_med3'])[2:]
    assert np.array_equal(board,np.median(np.lib.stride_tricks.sliding_window_view(raw,3,axis=0),axis=-1))
    if stop:board=board[:-1]
    return board*3300/(6*4096)
def trim(a):
    k=len(a)*5//36
    return np.sort(a,axis=0)[k:len(a)-k].mean(0)
def main():
    rows={r['阶段']:r for r in raw_rows('28mm_重复放置与零点.csv')}
    b1,p1,b2,p2=[slow(rows[key]['文件']) for key in ['空台1','限位1','空台2','限位2']]
    db=trim(b2)-trim(b1)
    delta=trim(p2)-trim(p1)-db
    print('raw, trimmed, median, all baseline-corrected')
    for stat in (lambda v:np.mean(v,axis=0),trim,lambda v:np.median(v,axis=0)):
        print((stat(p2)-stat(b2)-stat(p1)+stat(b1)).round(4))
    q1=np.array([trim(a) for a in np.array_split(p1,4)])-trim(b1)
    q2=np.array([trim(a) for a in np.array_split(p2,4)])-trim(b2)
    print('X smallest/greatest gap mV, all 4x4 pairings',q2[:,0].min()-q1[:,0].max(),q2[:,0].max()-q1[:,0].min())
    with (R/'28mm_两次放置分段差值.csv').open('w',encoding='utf-8-sig',newline='') as f:
        w=csv.writer(f)
        w.writerow(['分段']+[i+j+'_mV' for i in ['第一次扣空台','第二次扣空台','第二次减第一次'] for j in 'XYZ'])
        for i,(a,b) in enumerate(zip(q1,q2)):
            w.writerow([i+1,*np.round(np.r_[a,b,b-a],5)])
            print(i+1,a.round(4),b.round(4),(b-a).round(4))
        w.writerow(['全段',*np.round(np.r_[trim(p1)-trim(b1),trim(p2)-trim(b2),delta],5)])
    M=select(raw_rows('35mm_横向霍尔矩阵.csv'),['右移_mV每mm','远移_mV每mm'])
    print('35mm matrix equivalent only',np.linalg.solve(M[:2],delta[:2]))
    f1=np.vstack([fast('静态霍尔与测温1kHz_20261216_'+end+'.csv') for end in ['004213_432500','004233_761393']])
    f2=fast('静态霍尔与测温1kHz_20261216_004932_315068.csv')
    assert (len(f1),len(f2))==(922,1022)
    for f in (f1,f2):print('n mean std abs_p95',len(f),f.mean(0),f.std(0),np.quantile(np.abs(f-np.median(f,axis=0)),.95,axis=0,method='higher'))
    print('1kHz unadjusted difference',f2.mean(0)-f1.mean(0))
if __name__=='__main__': main()
