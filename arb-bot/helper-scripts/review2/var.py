from mine2 import *
import mine2
if __name__=="__main__":
    J=[]
    for c in CFG:
        for n,ov,o in [("as written",{},{}),("tick rounding",{},dict(rnd=1)),("tick+queue",{},dict(rnd=1,queue=1)),("share hedge size",{},dict(share=1)),("no $10 floor",{},dict(small=1)),("qlat+.1",dict(qlat=.3),{}),("hlat+.1",dict(hlat=.41),{}),("both+.1",dict(qlat=.3,hlat=.41),{}),("both+.3",dict(qlat=.5,hlat=.61),{}),("tick+queue+share+small",{},dict(rnd=1,queue=1,share=1,small=1)),("tick+queue+share",{},dict(rnd=1,queue=1,share=1))]: J.append((n,c,ov,o))
    J.sort(key=lambda z:z[1]); r=sweep(J); show(r); pickle.dump(r,open(W+"/var.pkl","wb")); Z=[z for z in J if z[0] in ("as written","tick+queue+share")]
    for f in ("none","thr","causal"): q=sweep(Z,fix=f); show(q,f)
    for l in (-.1,.1): q=sweep(Z,ltshift=l); show(q,f"LT{l:+.1f}s")
