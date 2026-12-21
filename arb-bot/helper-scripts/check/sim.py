import numpy as np, pandas as pd, os, sys, time
from numpy.lib.stride_tricks import sliding_window_view
X=0.03; M=0.005
D=None
DEDUP=bool(int(os.environ.get('DEDUP','0')))

def day_epoch(day):
    return pd.Timestamp(day, tz="UTC").timestamp()

def compute_R(ht,hp,rt,rp,t0):
    secs=t0+np.arange(86400,dtype=np.float64)
    ih=np.searchsorted(ht,secs,'right')-1
    ir=np.searchsorted(rt,secs,'right')-1
    ok=(ih>=0)&(ir>=0)
    ratio=np.full(86400,np.nan)
    ratio[ok]=hp[ih[ok]]/rp[ir[ok]]
    R=np.full(86400,np.nan)
    sw=sliding_window_view(ratio,600)   # sw[j]=ratio[j:j+600] -> R[j+600]
    nwin=sw.shape[0]
    for a in range(0,nwin,4000):
        b=min(nwin,a+4000)
        w=np.sort(sw[a:b],axis=1)
        n=(~np.isnan(w)).sum(1)
        lo=np.maximum((n-1)//2,0); hi=n//2
        hi=np.minimum(hi,599)
        v=(np.take_along_axis(w,lo[:,None],1)[:,0]+np.take_along_axis(w,hi[:,None],1)[:,0])/2
        v[n<300]=np.nan
        k=np.arange(a,b)+600
        keep=k<86400
        R[k[keep]]=v[keep]
    return R

def decide(W):
    valid=np.flatnonzero(~np.isnan(W))
    if len(valid)==0: return np.array([],int),np.array([])
    idxs=[int(valid[0])]; P=W[valid[0]]; prices=[P]
    pos=int(valid[0])+1; n=len(W)
    while pos<n:
        step=256; found=-1; a=pos
        while a<n:
            b=min(n,a+step)
            m=np.abs(W[a:b]/P-1)>M
            if m.any():
                found=a+int(m.argmax()); break
            a=b; step*=2
        if found<0: break
        idxs.append(found); P=W[found]; prices.append(P); pos=found+1
    return np.array(idxs),np.array(prices)

def simulate(day,sym,Dir):
    t0=day_epoch(day)
    hl=np.load(f"{Dir}/hl/{day}_{sym}.npy"); ref=np.load(f"{Dir}/ref/{day}_{sym}.npy")
    flags={}
    if np.any(np.diff(hl[:,0])<0):
        flags['hl_unsorted']=int((np.diff(hl[:,0])<0).sum()); hl=hl[np.argsort(hl[:,0],kind='stable')]
    if np.any(np.diff(ref[:,0])<0):
        flags['ref_unsorted']=int((np.diff(ref[:,0])<0).sum()); ref=ref[np.argsort(ref[:,0],kind='stable')]
    if DEDUP:
        keep=np.ones(len(hl),bool); keep[1:]=np.any(hl[1:]!=hl[:-1],axis=1); hl=hl[keep]
    ht,hp,hsz,hd=hl[:,0],hl[:,1],hl[:,2],hl[:,3]
    rt,rp=ref[:,0],ref[:,1]
    if len(ht)==0 or len(rt)==0: return [],{'empty':1}
    R=compute_R(ht,hp,rt,rp,t0)
    i=np.arange(6000,863950)
    ri=np.searchsorted(rt,t0+(i-1)/10.0,'right')-1
    Rl=R[i//10]
    fair=np.where(ri>=0,rp[np.maximum(ri,0)]*Rl,np.nan)
    S_all=t0+i/10.0+0.5
    E=t0+86395.0; cut=t0+86370.0
    fills=[]
    stats={'nan_R_fill':0,'no_hedge':0,'no_near':0,'rem_used':0,'hedge_after_exit':0}
    for d in (+1,-1):
        W=fair*(1-X) if d==1 else fair*(1+X)
        idx,pr=decide(W)
        if len(idx)==0: continue
        S=S_all[idx]
        k=np.searchsorted(S,ht,'right')-1
        Pf=pr[np.maximum(k,0)]
        m=(hd==-d)&(k>=0)&(ht<cut)&(d*(Pf-hp)>0)
        ct=ht[m]; cp=hp[m]; cs=hsz[m]; cP=Pf[m]
        if len(ct)==0: continue
        own=(hd==-d); ot=ht[own]; op=hp[own]; os_=hsz[own]
        block=-np.inf
        while True:
            a=np.searchsorted(ct,block,'left')
            if a>=len(ct): break
            tf=ct[a]; priceF=cP[a]
            b=np.searchsorted(ct,tf+1.0,'left')
            raw=float((cp[a:b]*cs[a:b]).sum()); usd=min(2000.0,raw)
            first_usd=float(cp[a]*cs[a])
            ih=np.searchsorted(rt,tf+1.0,'left')
            if ih>=len(rt):
                stats['no_hedge']+=1; block=tf+1.0; continue
            hedge_t=rt[ih]; hedge_p=rp[ih]
            Rf=R[int(tf-t0)]
            tnear=None
            if np.isnan(Rf):
                stats['nan_R_fill']+=1
            else:
                i0=np.searchsorted(ot,tf+1.0,'left'); i1=np.searchsorted(ot,E,'right')
                a2=i0
                while a2<i1 and tnear is None:
                    b2=min(i1,a2+4000)
                    rr=np.searchsorted(rt,ot[a2:b2],'right')-1
                    okr=rr>=0
                    cond=np.zeros(b2-a2,bool)
                    cond[okr]=np.abs(op[a2:b2][okr]/(rp[rr[okr]]*Rf)-1)<=0.005
                    if cond.any(): tnear=float(ot[a2+int(cond.argmax())])
                    a2=b2
            if tnear is not None and tnear+1.0>E: tnear=None
            if tnear is None:
                stats['no_near']+=1
                hx=hp[np.searchsorted(ht,E,'right')-1]; rx=rp[np.searchsorted(rt,E,'right')-1]
                times=np.array([E]); dol=np.array([usd]); hpx=np.array([hx]); rpx=np.array([rx])
                npieces=1; remainder=0
            else:
                T1=tnear+1.0; Wend=min(T1+600.0,E)
                j0=np.searchsorted(ot,T1,'left'); j1=np.searchsorted(ot,Wend,'right')
                doll=op[j0:j1]*os_[j0:j1]; cum=np.cumsum(doll)
                kk=int(np.searchsorted(cum,usd,'left')) if len(cum) else 0
                if len(cum) and kk<len(cum):
                    dol=doll[:kk+1].copy(); dol[-1]=usd-(cum[kk-1] if kk>0 else 0.0)
                    times=ot[j0:j0+kk+1]; hpx=op[j0:j0+kk+1]; remainder=0
                else:
                    dol=doll.copy(); times=ot[j0:j1]; hpx=op[j0:j1]
                    rem=usd-(cum[-1] if len(cum) else 0.0)
                    hx=hp[np.searchsorted(ht,Wend,'right')-1]
                    dol=np.append(dol,rem); times=np.append(times,Wend); hpx=np.append(hpx,hx)
                    remainder=1; stats['rem_used']+=1
                rpx=rp[np.searchsorted(rt,times,'right')-1]
                npieces=len(dol)
            wsum=dol.sum()
            hlx=float((hpx*dol).sum()/wsum); rfx=float((rpx*dol).sum()/wsum)
            exit_t=float(times[-1])
            if hedge_t>exit_t: stats['hedge_after_exit']+=1
            res=d*(hlx*(1-d*0.001)/priceF-1)-d*(rfx*(1+d*0.001)/(hedge_p*(1-d*0.001))-1)-0.0017
            fills.append(dict(day=day,coin=sym,side=d,t=float(tf),price=float(priceF),usd=usd,exit_time=exit_t,result=float(res),
                hl_exit=hlx,ref_hedge=float(hedge_p),ref_exit=rfx,t_near=(np.nan if tnear is None else tnear),npieces=npieces,
                remainder=remainder,first_usd=first_usd,raw_usd=raw,ntr=int(b-a),Rfill=float(Rf)))
            block=exit_t+1.0
    return fills,{**stats,**flags}

if __name__=="__main__":
    Dir=sys.argv[1]
    t=time.time(); f,s=simulate(sys.argv[2],sys.argv[3],Dir); print(time.time()-t,len(f),s)
    for x in f[:5]: print(x)
