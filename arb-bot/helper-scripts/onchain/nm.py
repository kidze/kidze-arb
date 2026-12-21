import json, sys, os, collections, statistics
import numpy as np
from engine import *
CHAIN=sys.argv[1]; OUT='raw_'+CHAIN
specs=json.load(open(f'{OUT}/specs.json'))['specs']
tm=json.load(open(f'{OUT}/tickmap_start.json')); pre={a:([t for t,n,g in v],[n for t,n,g in v]) for a,v in tm.items()}
blocks={}; nh=0
while os.path.exists(f'{OUT}/states_h{nh}.jsonl'): nh+=1
for h in range(nh):
    cur=[None]*len(specs)
    for line in open(f'{OUT}/states_h{h}.jsonl'):
        r=json.loads(line)
        for k,v in r['d'].items(): cur[int(k)]=v
        if r['b'] not in blocks: blocks[r['b']]=list(cur)
bypair=collections.defaultdict(list)
for k,sp in enumerate(specs): bypair[sp['pair']].append(k)
gaps=collections.defaultdict(list)  # pair -> list of (best ratio-1 in bps) per block
spread=collections.defaultdict(list)
for b in sorted(blocks):
    sts=blocks[b]
    pools=[make_pool(sp,s,None,pre.get(sp['addr'])) if s else None for sp,s in zip(specs,sts)]
    for pr,ks in bypair.items():
        ps=[pools[k] for k in ks]
        if len(ps)<2 or any(p is None or not p.depth_ok() for p in ps): continue
        t0=specs[ks[0]]['t0'].lower(); t1=specs[ks[0]]['t1'].lower()
        best=-1; mids=[]
        for i,P in enumerate(ps):
            mids.append(P.spot(t0))
            for j,Q in enumerate(ps):
                if i==j: continue
                for S,Sp in ((t0,t1),(t1,t0)):
                    r=prefilter(P,Q,S,Sp)
                    if r-1>best: best=r-1
        gaps[pr].append(best*1e4)
        # mid-price spread among the pools (max/min) in bps
        spread[pr].append((max(mids)/min(mids)-1)*1e4)
print(f'== {CHAIN}: per pair, best-route (marginal, after both fees) edge in bps over sampled blocks: p50 / p90 / p99 / max ; fraction of blocks with edge>0 ; mid-price max spread p50')
tot=0;pos=0
for pr in gaps:
    a=np.array(gaps[pr]); s=np.array(spread[pr]); tot+=len(a); pos+=(a>0).sum()
    print(f'{pr:14s} n={len(a):5d} edge bps p50 {np.percentile(a,50):7.2f} p90 {np.percentile(a,90):7.2f} p99 {np.percentile(a,99):7.2f} max {a.max():7.2f}  frac>0 {100*(a>0).mean():.3f}%  | mid spread p50 {np.percentile(s,50):.2f} bps')
print('total (block,pair) cells',tot,'with marginal edge>0:',pos)
