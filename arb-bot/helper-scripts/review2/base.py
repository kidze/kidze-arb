import sys,os,ctypes; sys.dont_write_bytecode=True; sys.path.insert(0,"<repo>/arb-bot/research")
ctypes.windll.kernel32.SetPriorityClass(ctypes.windll.kernel32.GetCurrentProcess(),0x4000)
import numpy as np,pandas as pd,xemm2 as X,pickle
D=os.path.join(os.environ["TEMP"],"claude-scratch","arb","data","tr1")
A=dict(mfee=1.5e-4,hfee=0.0,qlat=.2,hlat=.31,edge=4e-4,tol=5e-4,gap=.2,fit=.5,cap=1000.,step=.1,win=600.)
CFG={"ex+by":dict(A,refedge=12e-4),"ex noref":dict(A),"tight":dict(A,edge=2e-4,tol=2e-4)}
def pairs(s,v="HL",h="LT",f="BY"):
    for c,g in s.groupby("coin"):
        a,b,r=(g.index[g.venue==q] for q in (v,h,f))
        if len(a) and len(b): yield c,a[0],b[0],(r[0] if len(r) else None)
def allrun(s,M,TT,cfg,parts=2,**over):
    k=dict(cfg,**over); re=k.pop("refedge",None); win=k["win"]; cut=np.linspace(TT[0]+win/2,TT[1],parts+1); out=[]
    for c,i,j,f in pairs(s):
        (Q,T),(H,_)=M[i],M[j]
        if len(Q)<50 or len(H)<50 or (re and (f is None or len(M[f][0])<50)): continue
        for p in range(parts):
            z=X.run(H,Q,T,t0=cut[p]-win/2,t1=cut[p+1],ref=M[f][0] if re else None,refedge=re,**k); out.append(dict(coin=c,part=p,**z))
    return pd.DataFrame(out)
def show(n,r):
    g=r.groupby("part")[["pnl","left","fills","usd","moves"]].sum(); net=g.pnl-.0005*(g.moves-g.usd).clip(lower=0)
    print(f"{n:28s} gross {g.pnl.round(2).tolist()} net {net.round(2).tolist()} sum {net.sum():7.2f} fills {g.fills.sum()} usd {g.usd.sum():.0f} moves {g.moves.sum()} left {g.left.round(0).tolist()}",flush=True); return net.sum()
if __name__=="__main__":
    s,M,TT=X.load(D); pickle.dump((s,M,TT),open(os.path.join(os.environ["TEMP"],"claude-scratch","arb","review2","load.pkl"),"wb")); R={}
    for n,c in CFG.items(): R[n]=allrun(s,M,TT,c); show(n,R[n])
    pickle.dump(R,open(os.path.join(os.environ["TEMP"],"claude-scratch","arb","review2","base.pkl"),"wb"))
    r=R["ex+by"]; print(r.groupby("coin")[["pnl","fills","usd","moves","left"]].sum().sort_values("pnl").to_string())
    k=pd.read_parquet(D+"/choose1.parquet"); print(k[(k.dir=="HL > LT free")&(((k.edge==4e-4)&(k.tol==5e-4))|((k.edge==2e-4)&(k.tol==2e-4)))].to_string())
