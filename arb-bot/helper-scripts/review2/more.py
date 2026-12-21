from mine3 import *
TT0=raw("none")[2][0] if __name__=="__main__" else 0
if __name__=="__main__":
    J=[]
    for c in CFG:
        J+=[("as written",c,{},{}),("trades only",c,{},dict(noq=1)),("one part, no reset",c,{},dict(parts=1)),("one part, real ticks",c,{},dict(parts=1,rnd=1,queue=1,share=1))]+[(f"start +{p:.2f}s",c,{},dict(ph=p)) for p in (.03,.06,.09,.5,1.,5.,10.)]
        J+=[(f"start +{p:.2f}s tick",c,{},dict(ph=p,rnd=1,queue=1,share=1)) for p in (.03,.06,.5,1.,5.,10.)]
    r=sweep(J); show(r); pickle.dump(r,open(W+"/more.pkl","wb")); z=r[(r.name=="as written")]
    for c in CFG:
        L=pd.DataFrame([dict(coin=a.coin,part=a.part,**f) for a in z[z.cfg==c].itertuples() for f in a.log]); L["wait"]=(L.t+.31-L.ht).round(2); print(c,"fills by kind (0 trade,1 ask crossed,2 bid crossed)",L.groupby("kind").usd.agg(["size","sum"]).round(0).to_dict(),"paid deep:",(L.over>0).sum(),"oldest hedge quote s",L.wait.max(), "arrived before fill:",(L.arr<=L.t).all(),"decided+.2==arr:",np.allclose(L.arr-L.dec,.2))
        if c=="ex+by": print(L[["coin","part","t","d","kind","p","ev","evsz","q","hp","hs","wait","usd","cash","pos"]].assign(t=lambda q:q.t-TT0).round(5).to_string())
