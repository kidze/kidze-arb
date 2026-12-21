import sys,os,json; sys.dont_write_bytecode=True
sys.path.insert(0,sys.argv[1]); import wide_ticks as W, pandas as pd, numpy as np
from concurrent.futures import ProcessPoolExecutor
WT=sys.argv[2]
V={'base':{}, **{f'move{m}':dict(move=m) for m in (.2,.3,.75,1.,1.5,2.,3.)}, 'move1_slip20':dict(move=1.,slip=20e-4),'move1_hedge3_slip20':dict(move=1.,hedge=3.,slip=20e-4),
 'slip20':dict(slip=20e-4),'slip30':dict(slip=30e-4),'see.5':dict(see=.5),'hedge2':dict(hedge=2.),'hedge3':dict(hedge=3.)}
if __name__=='__main__':
    out=[]
    with ProcessPoolExecutor(6,initializer=W.low) as ex:
        for year in ('2025','2026'):
            W.META=pd.read_parquet(f'{WT}/meta_{year}.parquet'); c=W.META[(W.META.far>=.015)&(W.META.past>=2e5)&~W.META.sym.str.contains(':')]
            names=[n for n in (c.day+'_'+c.sym) if os.path.exists(f'{WT}/ref/{n}.npy') and os.path.exists(f'{WT}/hl/{n}.npy')]
            todo=[(WT,n,.03,.005,{**W.BASE,**v}) for v in V.values() for n in names]; r=list(ex.map(W.one,todo,chunksize=16))
            for i,k in enumerate(V):
                f=pd.DataFrame([y for z in r[i*len(names):(i+1)*len(names)] for y in z]); g,d,cost,net=W.book(f,year,.005); g=g.assign(u=g.pnl*g.usd); g['var']=k; g['year']=year; out.append(g)
                print(year,f'{k:20s} fills {len(g):3d} won {np.mean(g.pnl>0):.0%} net {net.sum():7.0f} cost {cost.sum():4.0f} worst$ {g.u.min():6.0f} days up {(net>0).sum()} w/o best coin {net.sum()-g.groupby("coin").u.sum().max():6.0f}',flush=True)
    pd.concat(out).to_parquet(os.path.join(os.path.dirname(os.path.abspath(__file__)),'sweep.parquet'))
