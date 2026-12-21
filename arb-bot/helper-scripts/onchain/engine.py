import json, itertools
from arbmath import *
from reader import V3K
PRICES={c:v['prices'] for c,v in json.load(open('pools_all.json')).items()}
GAS_UNITS=350000
def make_pool(sp, st, ticks=None, pre=None, tick0=None):
    k=sp['kind']; t0=sp['t0'].lower(); t1=sp['t1'].lower()
    W=max(1000,3*sp.get('ts',1)); edges=(tick0-W,tick0+W) if tick0 is not None else None
    if k in V3K:
        fee=sp['fee'] if k!='slip' else (st[3] if st[3] is not None else 0.003)
        return V3(t0,t1,st[0],st[1],st[2],fee,[(t,n) for t,n,g in (ticks or [])] if pre is None else None,pre,edges)
    if k=='camv3': return V3(t0,t1,st[0],st[1],st[2],st[3],[(t,n) for t,n,g in (ticks or [])] if pre is None else None,pre,edges)
    if k=='camv2': return V2(t0,t1,st[0],st[1],st[2]/1e5,st[3]/1e5)
    return V2(t0,t1,st[0],st[1],sp['fee'])
def usd(chain,name,dec,raw): return raw/10**dec*PRICES[chain][name]
def best_for_pair(chain, pair_specs, pools, tokinfo, ticks_on=True):
    """pair_specs: list of specs (same pair); pools: list of pool objects aligned. returns list of candidate dicts (ratio>1 only)"""
    out=[]
    n=len(pools)
    if n<2: return out
    sp0=pair_specs[0]
    toks=[(sp0['n0'] if False else None)]
    names={sp0['t0'].lower():sp0['n0'],sp0['t1'].lower():sp0['n1']}
    decs={sp0['t0'].lower():sp0['dec0'],sp0['t1'].lower():sp0['dec1']}
    ta,tb=sp0['t0'].lower(),sp0['t1'].lower()
    for i in range(n):
        for j in range(n):
            if i==j: continue
            P,Q=pools[i],pools[j]
            if not (P.depth_ok() and Q.depth_ok()): continue
            for S,Sp in ((ta,tb),(tb,ta)):
                r=prefilter(P,Q,S,Sp)
                if r<=1.0: continue
                info={}
                P.extrap=False; Q.extrap=False
                t,pr=optimise(P,Q,S,Sp,info)
                hi=None
                if info.get('end'):
                    P.extrap=True; Q.extrap=True
                    t2,pr2=optimise(P,Q,S,Sp,{})
                    P.extrap=False; Q.extrap=False
                    hi=usd(chain,names[S],decs[S],max(pr2,pr))
                if pr<=0 and not (hi and hi>0): continue
                tcf,pcf=closed_form(P,Q,S,Sp)
                out.append(dict(i=i,j=j,S=names[S],Sp=names[Sp],ratio=r,t_raw=t,gross_usd=usd(chain,names[S],decs[S],pr),gross_hi_usd=hi,
                                size_usd=usd(chain,names[S],decs[S],t),crossed=info.get('crossed',0),mapend=info.get('end',False),
                                cf_usd=usd(chain,names[S],decs[S],pcf),cf_size_usd=usd(chain,names[S],decs[S],tcf)))
    return out
def gas_usd(chain,gas_price_wei,l1_wei):
    return (GAS_UNITS*gas_price_wei+l1_wei)/1e18*PRICES[chain]['WETH']
