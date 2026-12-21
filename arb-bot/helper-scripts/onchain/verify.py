import asyncio, json, sys, time
from reader import *
from engine import *
QS_FEE='quoteExactInputSingle((address,address,uint256,uint24,uint160))'
QS_TS ='quoteExactInputSingle((address,address,uint256,int24,uint160))'
async def quote(rpc,chain,sp,tin,tout,amt,block,host):
    k=sp['kind']
    if k in ('univ3','pancv3','sushiv3'):
        d=cd(QS_FEE,['(address,address,uint256,uint24,uint160)'],[(tin,tout,int(amt),int(round(sp['fee']*1e6)),0)])
    elif k=='slip':
        d=cd(QS_TS,['(address,address,uint256,int24,uint160)'],[(tin,tout,int(amt),sp['ts'],0)])
    elif k=='camv3':
        d=cd('quoteExactInputSingle(address,address,uint256,uint160)',['address','address','uint256','uint160'],[tin,tout,int(amt),0])
    elif k=='aerov2':
        raw,e,h=await rpc.ethcall(sp['addr'],cd('getAmountOut(uint256,address)',['uint256','address'],[int(amt),tin]),block,host)
        return (u256(raw[:32]),None) if raw else (None,e)
    else: return None,'no quoter for kind'
    raw,e,h=await rpc.ethcall(QUOTER[chain][k],d,block,host)
    if raw is None: return None,e
    return u256(raw[:32]),None
async def main():
    out=[]
    for chain in ['base','arbitrum']:
        host=HOSTS[chain][0]
        rpc=Rpc(HOSTS[chain]); await rpc.start()
        r,_,_=await rpc.call('eth_blockNumber',[],host); blk=int(r,16)-3; bh=hex(blk)
        specs=await build_specs(rpc,chain)
        calls=[];idx=[]
        for sp in specs:
            c=calls_for(sp); idx.append((len(calls),len(c))); calls+=c
        res=await mcs(rpc,calls,250,bh,host)
        st={};ok=[]
        for sp,(i,n) in zip(specs,idx):
            s=parse(sp,res[i:i+n])
            if s: st[sp['addr']]=s; ok.append(sp)
        specs=ok
        tm=await tick_snapshot(rpc,specs,{a:s[1] for a,s in st.items()},1000,bh)
        pools={sp['addr']:make_pool(sp,st[sp['addr']],tm.get(sp['addr']),None,st[sp['addr']][1] if sp['kind'] in V3K+('camv3',) else None) for sp in specs}
        print(f'== {chain} pinned block {blk}; pools {len(specs)}')
        # candidate pairs: rank by prefilter ratio (including <1 = near miss), all pool pairs w/ quoters
        cands=[]
        bypair={}
        for sp in specs: bypair.setdefault(sp['pair'],[]).append(sp)
        for pr,l in bypair.items():
            for a in l:
                for b in l:
                    if a is b: continue
                    P,Q=pools[a['addr']],pools[b['addr']]
                    if not(P.depth_ok() and Q.depth_ok()): continue
                    for S,Sp in ((a['t0'].lower(),a['t1'].lower()),(a['t1'].lower(),a['t0'].lower())):
                        cands.append((prefilter(P,Q,S,Sp),pr,a,b,S,Sp))
        cands.sort(key=lambda x:-x[0])
        # choose: top near-misses/opportunities with distinct (kind pairs), require quoter-capable kinds
        chosen=[];seen=set()
        def ok_c(c): 
            ra,pr,a,b,S,Sp=c
            return a['kind'] not in('univ2','sushiv2','camv2') and b['kind'] not in('univ2','sushiv2','camv2') and a['tvl']>=150000 and b['tvl']>=150000
        liq=[c for c in cands if ok_c(c)]
        for c in liq[:3]: chosen.append(c)
        for kind in ['univ3','pancv3','sushiv3','slip','camv3']:
            for c in liq:
                if kind in (c[2]['kind'],c[3]['kind']) and c not in chosen: chosen.append(c); break
        for c in liq:
            if c[1] in('WETH/USDC','WETH/WBTC') and c[2]['kind']=='univ3' and c[3]['kind']!='univ3' and c not in chosen: chosen.append(c); break
        for ra,pr,a,b,S,Sp in chosen:
            P,Q=pools[a['addr']],pools[b['addr']]
            nameS=a['n0'] if a['t0'].lower()==S else a['n1']; decS=a['dec0'] if a['t0'].lower()==S else a['dec1']
            info={}
            t,prof=optimise(P,Q,S,Sp,info) if ra>1 else (0,0)
            sizes=[]
            if t>0: sizes.append(('opt',t))
            ref=1000/PRICES[chain][nameS]*10**decS
            sizes.append(('$1k',ref)); sizes.append(('$20k',20*ref)); sizes.append(('$200k',200*ref))
            for lab,sz in sizes:
                # leg1 on a, leg2 on b
                f1_ir=P.swap_inrange(S,sz); f1_tw=P.swap(S,sz)
                q1,e1=await quote(rpc,chain,a,S,Sp,sz,bh,host)
                if q1 is None or q1==0: print('  quote fail',a['kind'],e1); continue
                f2_ir=Q.swap_inrange(Sp,q1); f2_tw=Q.swap(Sp,q1)
                q2,e2=await quote(rpc,chain,b,Sp,S,q1,bh,host)
                if q2 is None: print('  quote2 fail',b['kind'],e2); continue
                d=lambda f,q:(f/q-1)*100 if q else float('nan')
                rec=dict(chain=chain,block=blk,pair=pr,A=f"{a['kind']}:{a['tier']}",B=f"{b['kind']}:{b['tier']}",start=nameS,size_label=lab,size_usd=usd(chain,nameS,decS,sz),
                         ratio=ra,leg1_q=q1,leg1_inrange_diff=d(f1_ir,q1),leg1_tickwalk_diff=d(f1_tw,q1),
                         leg2_q=q2,leg2_inrange_diff=d(f2_ir,q2),leg2_tickwalk_diff=d(f2_tw,q2),
                         quoter_profit_usd=usd(chain,nameS,decS,q2-sz),formula_profit_usd=usd(chain,nameS,decS,f2_tw-sz) )
                out.append(rec)
                print(f"  {pr:12s} {rec['A']:>12s}->{rec['B']:<12s} start {nameS:5s} ${rec['size_usd']:>10,.0f} [{lab}] leg1: inrange {rec['leg1_inrange_diff']:+.3f}% walk {rec['leg1_tickwalk_diff']:+.3f}% | leg2: inrange {rec['leg2_inrange_diff']:+.3f}% walk {rec['leg2_tickwalk_diff']:+.3f}% | profit quoter ${rec['quoter_profit_usd']:.3f} formula ${rec['formula_profit_usd']:.3f}")
        # v2 (aerodrome) check via pool.getAmountOut
        for sp in specs:
            if sp['kind']=='aerov2' and sp['pair'] in('WETH/USDC','USDC/AERO','WETH/AERO'):
                P=pools[sp['addr']]; S=sp['t0'].lower(); sz=1000/PRICES[chain][sp['n0']]*10**sp['dec0']
                q,e=await quote(rpc,chain,sp,S,sp['t1'].lower(),sz,bh,host)
                f=P.swap(S,sz); print(f"  aerov2 {sp['pair']} formula vs getAmountOut: {(f/q-1)*100:+.4f}%"); out.append(dict(chain=chain,pair=sp['pair'],kind='aerov2',diff=(f/q-1)*100))
        print('requests',rpc.n,'429',rpc.n429)
        await rpc.close()
    json.dump(out,open('verify_results.json','w'),indent=1)
asyncio.run(main())
