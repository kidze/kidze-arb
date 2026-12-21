import base as Z,os,shutil,glob,pickle,numpy as np
X=Z.X; W=os.path.join(os.environ["TEMP"],"claude-scratch","arb","review2"); s,M,TT=pickle.load(open(W+"/load.pkl","rb"))
d=W+"/half"; os.makedirs(d,exist_ok=True); shutil.copy(Z.D+"/symbols.parquet",d)
for f in sorted(glob.glob(Z.D+"/e*.npy"))[:10]: shutil.copy(f,d)
s2,N,T2=X.load(d); C=T2[1]-5; k=dict(Z.CFG["ex noref"]); win=k.pop("win"); n=bad=nl=bl=0; shift=[]
for c,i,j,f in Z.pairs(s):
    (Q,T),(H,_)=M[i],M[j]
    if len(Q)<50 or len(H)<50: continue
    cut=lambda a:a[a[:,0]<=C]; g=lambda z:[o for o in z["log"] if o[0]<C-.4]; a=dict(t0=TT[0],t1=TT[0]+1500,win=win,**k)
    u=g(X.run(H,Q,T,**a)); v=g(X.run(cut(H),cut(Q),cut(T),**a)); n+=len(u); bad+=u!=v                       # run(): future removed
    (Q2,U2),(H2,_)=N[i],N[j]; w=g(X.run(H2,Q2,U2,**a)); nl+=len(w); bl+=[(round(o[0],3),o[1]) for o in u]!=[(round(o[0],3),o[1]) for o in w]   # load(): future removed
    m=min(len(Q),len(Q2)); m=np.searchsorted(Q2[:,0],C-30); shift.append(np.abs(Q[:m,0]-Q2[:m,0]).max()*1e3 if m else 0)
print("run(): fills",n,"coins that change without the future",bad,"| load(): fills",nl,"coins that change",bl,"biggest time change ms",round(max(shift),1))
b=X.unqueue
import pandas as pd
x=np.concatenate([np.load(f) for f in sorted(glob.glob(Z.D+"/e*.npy"))]); o=x[:,0].copy(); print("base lag",{v:np.unique(q).round(0).tolist() for v,q in pd.Series(b(x,s)).groupby(s.venue)})
v=s.venue.values[x[:,1].astype(int)]
for q in ("HL","LT","AS","BY"): print(q,"quotes moved earlier by ms, pct 5 50 80 95 99 max",np.percentile((o-x[:,0])[(v==q)]*1e3,[5,50,80,95,99,100]).round(0))
# lead-lag of middle prices on raw arrival times
raw=np.concatenate([np.load(f) for f in sorted(glob.glob(Z.D+"/e*.npy"))]); G=np.arange(raw[0,0]+10,raw[-1,0]-10,.02)
for coin in ("BTC","ETH","SOL","HYPE"):
    R={}
    for vv in ("HL","LT","BY"):
        ii=s.index[(s.coin==coin)&(s.venue==vv)]
        if len(ii): z=raw[(raw[:,1]==ii[0])&(raw[:,2]==0)]; p=np.log((z[:,3]+z[:,4])/2)[np.maximum(np.searchsorted(z[:,0],G,"right")-1,0)]; R[vv]=p
    for a_,b_ in (("BY","LT"),("BY","HL"),("LT","HL")):
        if a_ in R and b_ in R:
            e=[(np.corrcoef((R[a_][5:]-R[a_][:-5])[60:-60],np.roll(R[b_][5:]-R[b_][:-5],-l)[60:-60])[0,1],l*20) for l in range(-40,41)]; print(coin,b_,"comes after",a_,"by ms",max(e)[1],"corr",round(max(e)[0],2))
