import json, sys, os, bisect, math, time, statistics, collections
from reader import V3K
from engine import *
CHAIN=sys.argv[1]; OUT='raw_'+CHAIN
TH=[0.01,0.10,1.0,10.0]
CAP_USD=5000.0
specs=json.load(open(f'{OUT}/specs.json'))['specs']
tm=json.load(open(f'{OUT}/tickmap_start.json'))
pre={a:([t for t,n,g in v],[n for t,n,g in v]) for a,v in tm.items()}
# ---- reconstruct per-host timelines, merge by block
tick0={}
blocks={}   # block -> (ts, wall, states)
nh=0
while os.path.exists(f'{OUT}/states_h{nh}.jsonl'): nh+=1
for h in range(nh):
    cur=[None]*len(specs)
    for line in open(f'{OUT}/states_h{h}.jsonl'):
        try: r=json.loads(line)
        except Exception: continue
        for k,v in r['d'].items():
            cur[int(k)]=v
            if h==0 and int(k) not in tick0 and v: tick0[int(k)]=v[1]
        b=r['b']
        if b not in blocks or r['w']<blocks[b][1]: blocks[b]=(r['ts'],r['w'],list(cur))
bl=sorted(blocks)
gas=[json.loads(l) for l in open(f'{OUT}/gas.jsonl')]; gas=[g for g in gas if 'gp' in g and g['gp']]
gw=[g['w'] for g in gas]
med_gp=statistics.median(g['gp'] for g in gas); med_l1=statistics.median(g['l1'] for g in gas if g['l1'])
def gas_at(w):
    i=max(0,bisect.bisect_right(gw,w)-1); g=gas[i]; return g['gp'],(g['l1'] or med_l1)
bypair=collections.defaultdict(list)
for k,sp in enumerate(specs): bypair[sp['pair']].append(k)
t_start=time.time()
rows=[]   # per (block,pair) best candidate
allpos=[] # all profitable candidates for pool-pair level reference
for n,b in enumerate(bl):
    ts,w,sts=blocks[b]
    gp,l1=gas_at(w); gcost=gas_usd(CHAIN,gp,l1)
    pools=[make_pool(sp,s,None,pre.get(sp['addr']),tick0.get(k)) if s else None for k,(sp,s) in enumerate(zip(specs,sts))]
    for pr,ks in bypair.items():
        ps=[pools[k] for k in ks]
        if any(p is None for p in ps) or len(ps)<2: continue
        cs=best_for_pair(CHAIN,[specs[k] for k in ks],ps,None)
        if not cs: continue
        c=max(cs,key=lambda c:max(c['gross_usd'],c.get('gross_hi_usd') or -1e9))
        lo=c['gross_usd']; hi=c.get('gross_hi_usd')
        # capped at $5k capital
        P,Q=ps[c['i']],ps[c['j']]; sp0=specs[ks[0]]
        nm={sp0['n0']:sp0['t0'].lower(),sp0['n1']:sp0['t1'].lower()}
        S=nm[c['S']]; Sp=nm[c['Sp']]; dec=sp0['dec0'] if sp0['n0']==c['S'] else sp0['dec1']
        tcap=min(c['t_raw'],CAP_USD/PRICES[CHAIN][c['S']]*10**dec)
        P.extrap=False;Q.extrap=False
        pc=exact_profit(P,Q,S,Sp,tcap); capusd=pc/10**dec*PRICES[CHAIN][c['S']]
        rows.append(dict(b=b,ts=ts,pair=pr,A=ks[c['i']],B=ks[c['j']],S=c['S'],size=c['size_usd'],gross=lo,gross_hi=hi,gas=gcost,net=lo-gcost,net_hi=(hi-gcost) if hi is not None else None,
                         net_cap=capusd-gcost,crossed=c['crossed'],mapend=c['mapend'],ratio=c['ratio'],cf=c['cf_usd']))
    if n%500==0: print('processed',n,'/',len(bl),f'{time.time()-t_start:.0f}s',file=sys.stderr)
json.dump(dict(rows=rows,blocks=bl),open(f'{OUT}/analysis_rows.json','w'))
# ---- stats
dur_s=blocks[bl[-1]][0]-blocks[bl[0]][0]
nblk=len(bl); span=bl[-1]-bl[0]+1
print(f'=== {CHAIN}: sampled unique blocks {nblk} of {span} in span ({100*nblk/span:.0f}% coverage), span {dur_s/60:.1f} min, pools {len(specs)}, pairs {len(bypair)}')
print(f'gas: median gas price {med_gp/1e9:.4f} gwei; median L1 part {med_l1/1e18*PRICES[CHAIN]["WETH"]:.4f} USD; typical total tx cost ${statistics.median(r["gas"] for r in rows) if rows else gas_usd(CHAIN,med_gp,med_l1):.4f}')
byb=collections.defaultdict(list)
for r in rows: byb[r['b']].append(r)
sidx={b:i for i,b in enumerate(bl)}
def episodes(th,key='net',filt=None):
    """episodes per pair: consecutive sampled blocks with net>th"""
    eps=[]; open_={}
    pairs=set(r['pair'] for r in rows)
    bp=collections.defaultdict(dict)
    for r in rows: bp[r['pair']][r['b']]=r
    for pr in pairs:
        cur=None
        for b in bl:
            r=bp[pr].get(b)
            ok=r is not None and r[key] is not None and r[key]>th
            if ok:
                if cur is not None and sidx[b]==cur['last_i']+1:
                    cur['last_i']=sidx[b]; cur['b1']=b; cur['rows'].append(r)
                else:
                    if cur: eps.append(cur)
                    cur=dict(pair=pr,b0=b,b1=b,last_i=sidx[b],rows=[r])
            else:
                if cur: eps.append(cur); cur=None
        if cur: eps.append(cur)
    for e in eps:
        e['max']=max(r[key] for r in e['rows']); e['first']=e['rows'][0][key]; e['nblk']=len(e['rows']); e['dur_blocks']=e['b1']-e['b0']+1
    return eps
perday=86400/dur_s
res={}
for key,label in (('net','LOWER-BOUND net (no liquidity beyond mapped ticks)'),('net_hi','UPPER-BOUND net (const liquidity beyond map)'),('net_cap','net with size capped at $5k')):
    print(f'\n-- {label}, after gas')
    print('threshold | blocks>th | episodes | median dur blocks | max dur | $/day sum(max per episode) | $/day sum(first-seen)')
    for th in TH:
        if key=='net_hi':
            # use hi where exists else net
            for r in rows:
                if r['net_hi'] is None: r['_k']=r['net']
                else: r['_k']=max(r['net_hi'],r['net'])
            kk='_k'
        else: kk=key
        eps=episodes(th,kk)
        nb=len(set(r['b'] for r in rows if r[kk] is not None and r[kk]>th))
        durs=[e['dur_blocks'] for e in eps]
        print(f'{th:>8} | {nb:>9} | {len(eps):>8} | {statistics.median(durs) if durs else 0:>6} | {max(durs) if durs else 0:>6} | ${sum(e["max"] for e in eps)*perday:>10.2f} | ${sum(e["first"] for e in eps)*perday:>10.2f}')
        res[(key,th)]=eps
# by pair (lower bound)
print('\n-- by pair (lower bound, th=$0.01 and $0.10): episodes, $/day(max)')
eps01=res[('net',0.01)]; eps10=res[('net',0.10)]
c1=collections.defaultdict(lambda:[0,0.0]); c2=collections.defaultdict(lambda:[0,0.0])
for e in eps01: c1[e['pair']][0]+=1; c1[e['pair']][1]+=e['max']*perday
for e in eps10: c2[e['pair']][0]+=1; c2[e['pair']][1]+=e['max']*perday
for pr in sorted(set(r['pair'] for r in rows),key=lambda p:-c1[p][1]):
    print(f'{pr:14s} >0.01: {c1[pr][0]:4d} ep ${c1[pr][1]:9.2f}/day | >0.10: {c2[pr][0]:4d} ep ${c2[pr][1]:9.2f}/day')
# largest episodes
eps=sorted(res[('net',0.01)],key=lambda e:-e['max'])[:30]
print('\n-- 30 largest episodes (lower bound)')
for e in eps:
    r=max(e['rows'],key=lambda r:r['net'])
    print(f"{e['pair']:12s} blocks {e['b0']}..{e['b1']} ({e['dur_blocks']} blk) max net ${e['max']:.3f} size ${r['size']:.0f} pools {specs[r['A']]['kind']}:{specs[r['A']]['tier']}->{specs[r['B']]['kind']}:{specs[r['B']]['tier']} crossed {r['crossed']} mapend {r['mapend']} hi {r['net_hi']}")
json.dump([dict(pair=e['pair'],b0=e['b0'],b1=e['b1'],max=e['max'],A=max(e['rows'],key=lambda r:r['net'])['A'],B=max(e['rows'],key=lambda r:r['net'])['B'],bmax=max(e['rows'],key=lambda r:r['net'])['b'],
                 S=e['rows'][0]['S'],size=max(e['rows'],key=lambda r:r['net'])['size']) for e in sorted(res[('net',0.01)],key=lambda e:-e['max'])[:60]],open(f'{OUT}/top_episodes.json','w'),indent=1)
print('stage timing',time.time()-t_start)
