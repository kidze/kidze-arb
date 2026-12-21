"""Independent event-by-event rebuild from raw rows. Shares no code with xemm2."""
import numpy as np,pandas as pd,glob,os,bisect,math,sys,ctypes,pickle
from concurrent.futures import ProcessPoolExecutor
B=os.path.join(os.environ["TEMP"],"claude-scratch","arb"); D=B+"/data/tr1"; W=B+"/review2"
def raw(fix="same"):
    """fix: same = line wait removed the way the docstring says; none = raw arrival; causal = only trades already seen; thr = waits under 30 ms ignored"""
    s=pd.read_parquet(D+"/symbols.parquet"); x=np.concatenate([np.load(f) for f in sorted(glob.glob(D+"/e*.npy"))])
    per={"HL":10**9,"AS":60,"BY":80,"LT":40}; cnt={}; con=[]
    for v in s.venue: k=cnt.get(v,0); cnt[v]=k+1; con.append((v,k//per[v]))
    t=x[:,0].copy(); lagb={}
    if fix!="none":
        for c in sorted(set(con)):
            mk=[i for i,q in enumerate(con) if q==c]; r=np.flatnonzero(np.isin(x[:,1],mk)); z=x[r]
            p=[(a,z[a,0]*1e3-z[a,6]) for a in range(len(z)) if z[a,2]==1 and z[a,0]>x[0,0]+5]
            if len(p)<50: continue
            med=np.median([q[1] for q in p]); p=[q for q in p if abs(q[1]-med)<15000]; l=np.array([q[1] for q in p]); b=np.percentile(l,20); lagb[c]=b; l=l-b; n=len(l)
            sm=np.array([np.median(l[max(0,a-8):a+1] if fix=="causal" else l[max(0,a-4):a+5]) for a in range(n)]); sm[sm<0]=0
            ex=np.interp(np.arange(len(z)),[q[0] for q in p],sm)
            if fix=="thr": ex[ex<30]=0
            u=z[:,0]-ex/1e3; hi=-1e18
            for a in range(len(u)): hi=max(hi,u[a]); u[a]=hi
            t[r]=u
    o=np.argsort(t,kind="stable"); x=x[o]; t=t[o]; M={}
    for i in range(len(s)):
        k=x[:,1]==i; z=x[k]; tt=t[k]; b=lagb.get(con[i],-1000.)
        q=z[:,2]==0; tr=(z[:,2]==1)&(np.abs(tt*1e3-z[:,6]-b)<2000); pos=np.flatnonzero(k)
        M[i]=dict(q=np.column_stack([tt[q],z[q][:,3:7]]),tr=np.column_stack([tt[tr],z[tr][:,3:7]]))
    return s,M,(t.min(),t.max())
def asof(T,t): return bisect.bisect_right(T,t)-1
def tick(q):
    p=np.unique(np.round(q[np.isfinite(q[:,1]),1:3].ravel(),9)); d=np.diff(p); return float(d[d>1e-9].min())
def sim(Hq,Qq,Tr,F,t0,t1,c,o):
    """o: options  rnd (round to tick), queue (track place in line), share (hedges share shown size), small (no $10 floor), mfee.."""
    Ht=Hq[:,0].tolist(); Qt=Qq[:,0].tolist(); H=Hq.tolist(); Q=Qq.tolist(); Ft=F[:,0].tolist() if F is not None else None; Fl=F.tolist() if F is not None else None
    win=600; w=6000; cost=c["mfee"]+c["hfee"]+c["edge"]; tk=o.get("tick",0); hl=c["hlat"]; ql=c["qlat"]
    class Med:
        def __init__(s): s.b=[]; s.q=[]
        def get(s): 
            n=len(s.b)
            return None if n<w//2 else (s.b[n//2] if n%2 else (s.b[n//2-1]+s.b[n//2])/2)
        def add(s,v):
            s.q.append(v)
            if v==v: bisect.insort(s.b,v)
            if len(s.q)>w:
                old=s.q[-w-1]
                if old==old: s.b.pop(bisect.bisect_left(s.b,old))
    R=Med(); RF=Med(); O={1:[],-1:[]}; cur={1:None,-1:None}; nxt={1:-1e18,-1:-1e18}; GR=np.arange(t0,t1,.1).tolist(); n=len(GR); lastm=None
    for k in range(n):
        g=GR[k]; a=asof(Ht,g); b=asof(Qt,g); h=H[a] if a>=0 and H[a][1]==H[a][1] else None; m=Q[b] if b>=0 and Q[b][1]==Q[b][1] else None
        r=R.get(); want={1:None,-1:None}; f=None
        if F is not None: j=asof(Ft,g); f=Fl[j] if j>=0 and Fl[j][1]==Fl[j][1] else None; rf=RF.get()
        if h and m and r:
            B_=h[1]*r*(1-cost); S_=h[2]*r*(1+cost); ok=True
            if F is not None:
                if f and rf: fa=(f[1]+f[2])/2*rf; B_=min(B_,fa*(1-c["refedge"])); S_=max(S_,fa*(1+c["refedge"]))
                else: ok=False
            if ok:
                if tk: B_=min(math.floor(B_/tk+1e-6)*tk,m[2]-tk); S_=max(math.ceil(S_/tk-1e-6)*tk,m[1]+tk)
                else: B_=min(B_,m[2]*(1-1e-5)); S_=max(S_,m[1]*(1+1e-5))
                want={1:B_,-1:S_}
        for d in (1,-1):
            x=want[d]; y=cur[d]
            if g>=nxt[d] and ((x is None)!=(y is None) or (x is not None and abs(x/y-1)>c["tol"])):
                O[d].append([g+ql,x,(h[3] if d>0 else h[4]) if h else 0,g]); cur[d]=x; nxt[d]=g+c["gap"]
        if h and m: lastm=((m[1]+m[2])/2,(h[1]+h[2])/2,m,h)
        R.add((m[1]+m[2])/(h[1]+h[2]) if h and m else float("nan"))
        if F is not None: RF.add((m[1]+m[2])/(f[1]+f[2]) if f and m else float("nan"))
    moves=len(O[1])+len(O[-1]); At={d:[z[0] for z in O[d]] for d in O}
    for d in O:
        for z in O[d]:
            j=asof(Qt,z[0]); z.append(None)
            if z[1] is not None and j>=0 and ((d>0 and z[1]>=Q[j][2]-1e-12) or (d<0 and z[1]<=Q[j][1]+1e-12)): z[1]=None
            if z[1] is not None and j>=0:
                top=Q[j][1] if d>0 else Q[j][2]; sz=Q[j][3] if d>0 else Q[j][4]
                z[4]=0. if (z[1]-top)*d>tk*.1 else (sz if abs(z[1]-top)<=tk*.1 else math.inf)   # size ahead of us
    ev=[(t,0,p,s,sd) for t,p,s,sd,_ in Tr.tolist()]+[(q[0],1,q[2],q[4],-1) for q in Q]+[(q[0],2,q[1],q[3],1) for q in Q]
    ev=sorted([e for e in ev if t0<=e[0]<t1-hl-1],key=lambda e:(e[0],e[1])); pos=cash=0.; used={}; out=[]; hu={}; acc={}
    for t,kind,p,sz,sd in ev:
        d=-sd; i=asof(At[d],t)
        if i<0 or O[d][i][1] is None or p!=p: continue
        ours=O[d][i][1]; better=(ours-p)*d; eps=tk*.1
        if kind==0 and o.get("queue"):
            if better>eps: av=sz
            elif abs(better)<=eps:
                a=O[d][i][4]
                if a==math.inf: continue
                take=min(a,sz); O[d][i][4]=a-take; av=sz-take
                if av<=0: continue
            else: continue
        else:
            if kind and o.get('noq'): continue
            j=asof(Qt,t-1e-6); top=(Q[j][1] if d>0 else Q[j][2]) if j>=0 else float("nan")
            if not (better>eps or (kind==0 and better>=-eps and (ours-top)*d>eps)): continue
            av=sz
        j=asof(Ht,t+hl); hq=H[j]
        hp,hs=(hq[1],hq[3]) if d>0 else (hq[2],hq[4])
        if hp!=hp: continue
        key=(d,i); cap=c["cap"]/ours; lim=min(cap,c["fit"]*O[d][i][2])-used.get(key,0.); q=min(av,cap-d*pos,lim)
        if q*ours<(1e-9 if o.get("small") else 10): continue
        used[key]=used.get(key,0.)+q; pos+=d*q; u=hu.get((j,d),0.) if o.get("share") else 0.; over=max(0.,q-max(0,hs-u)); hu[(j,d)]=u+q
        cash+=-d*q*ours-c["mfee"]*q*ours+d*q*hp-over*hp*5e-4-c["hfee"]*q*hp
        out.append(dict(t=t,d=d,kind=kind,p=ours,ev=p,evsz=sz,q=q,hp=hp,hs=hs,ht=H[j][0],dec=O[d][i][3],arr=O[d][i][0],cash=cash,pos=pos,usd=q*ours,over=over))
    if lastm is None: return dict(pnl=0.,left=0.,fills=0,usd=0.,moves=moves,close=0.,log=out)
    mm,hm,m,h=lastm; close=abs(pos)*((mm*4.5e-4)+(m[2]-m[1])/2+(h[2]-h[1])/2)
    return dict(pnl=cash+pos*(mm-hm),left=abs(pos)*mm,fills=len(out),usd=sum(z["usd"] for z in out),moves=moves,close=close,log=out)
A=dict(mfee=1.5e-4,hfee=0.,qlat=.2,hlat=.31,edge=4e-4,tol=5e-4,gap=.2,fit=.5,cap=1000.)
CFG={"ex+by":dict(A,refedge=12e-4),"ex noref":dict(A),"tight":dict(A,edge=2e-4,tol=2e-4)}
def ini(fix):
    global S,M,TT; ctypes.windll.kernel32.SetPriorityClass(ctypes.windll.kernel32.GetCurrentProcess(),0x4000); S,M,TT=raw(fix)
def job(a):
    coin,jobs,ltshift=a; g=S[S.coin==coin]; ix={v:g.index[g.venue==v] for v in ("HL","LT","BY")}; i,j=ix["HL"][0],ix["LT"][0]; Q,T=M[i]["q"],M[i]["tr"]; H=M[j]["q"].copy(); H[:,0]+=ltshift; res=[]
    if len(Q)<50 or len(H)<50: return res
    for name,cn,ov,o in jobs:
        c=dict(CFG[cn],**ov); F=None; o=dict(o)
        if "refedge" in c:
            if not len(ix["BY"]) or len(M[ix["BY"][0]]["q"])<50: continue
            F=M[ix["BY"][0]]["q"]
        if o.get("rnd"): o["tick"]=tick(Q)
        P=o.get('parts',2); cut=np.linspace(TT[0]+300+o.get('ph',0),TT[1],P+1)
        for p in range(P): res.append(dict(name=name,cfg=cn,coin=coin,part=p,**sim(H,Q,T,F,cut[p]-300,cut[p+1],c,o)))
    return res
def sweep(jobs,fix="same",ltshift=0.,workers=6):
    s=pd.read_parquet(D+"/symbols.parquet"); co=sorted(set(s[s.venue=="HL"].coin)&set(s[s.venue=="LT"].coin))
    with ProcessPoolExecutor(workers,initializer=ini,initargs=(fix,)) as ex: return pd.DataFrame([z for y in ex.map(job,[(c,jobs,ltshift) for c in co]) for z in y])
def show(r,tag=""):
    for (n,c),z in r.groupby(["name","cfg"],sort=False):
        g=z.groupby("part")[["pnl","fills","usd","moves","left","close"]].sum(); net=g.pnl-.0005*(g.moves-g.usd).clip(lower=0)
        print(f"{tag:8s}{n:22s}{c:9s} net {net.round(2).tolist()} sum {net.sum():7.2f} | fills {g.fills.sum():4d} usd {g.usd.sum():7.0f} moves {g.moves.sum():5d} left {g.left.sum():6.0f} closecost {g.close.sum():5.2f} -> {net.sum()-g.close.sum():7.2f}",flush=True)
if __name__=="__main__":
    J=[("as written",c,{},{}) for c in CFG]; r=sweep(J); show(r); pickle.dump(r,open(W+"/mine2_base.pkl","wb"))
    b=pickle.load(open(W+"/base.pkl","rb")); n=same=0; worst=0
    for c in CFG:
        x=b[c].set_index(["coin","part"]); y=r[r.cfg==c].set_index(["coin","part"])
        for k in y.index:
            lx,ly=x.loc[k,"log"],y.loc[k,"log"]; n+=len(ly); worst=max(worst,abs(x.loc[k,"pnl"]-y.loc[k,"pnl"]))
            m=sum(abs(a[0]-q["t"])<1e-4 and a[1]==q["d"] and abs(a[2]-q["usd"])<.01 and abs(a[3]-q["cash"])<.005 for a,q in zip(lx,ly)); same+=m
            if m<max(len(lx),len(ly)): print("differs",c,k,len(lx),len(ly),m,"pnl",round(x.loc[k,"pnl"],4),round(y.loc[k,"pnl"],4),"moves",x.loc[k,"moves"],y.loc[k,"moves"])
    print("fills mine",n,"matched",same,"worst pnl difference per coin-part",worst)
