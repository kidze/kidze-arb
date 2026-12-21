import asyncio, json, itertools, requests, time
from common import *
from tokens import *
ZERO='0x0000000000000000000000000000000000000000'
FEES={'univ3':[100,500,3000,10000],'pancv3':[100,500,2500,10000],'sushiv3':[100,500,3000,10000]}
async def mc(rpc, calls, chunk=250):
    out=[]
    for i in range(0,len(calls),chunk):
        raw,e,h=await rpc.ethcall(MC3, mc_agg(calls[i:i+chunk]))
        if raw is None: raise RuntimeError(e)
        out+=mc_dec(raw)
    return out
async def main():
    allres={}
    for chain in ['base','arbitrum']:
        rpc=Rpc(HOSTS[chain]); await rpc.start()
        tk=TOK[chain]
        # token symbols/decimals
        names=list(tk); calls=[]
        for n in names: calls+= [(tk[n],cd('symbol()')),(tk[n],cd('decimals()'))]
        res=await mc(rpc,calls)
        meta={}
        for i,n in enumerate(names):
            ok1,d1=res[2*i]; ok2,d2=res[2*i+1]
            try: sym=decode(['string'],d1)[0]
            except Exception:
                try: sym=d1.rstrip(b'\0').decode()
                except Exception: sym='?'
            dec=decode(['uint256'],d2)[0] if ok2 else None
            meta[n]=(sym,dec)
        print(chain,{n:meta[n] for n in names})
        # factory code check
        for k,a in FACT[chain].items():
            r,e,h=await rpc.call('eth_getCode',[a,'latest']); print('  factory',k,'code' if r and len(r)>4 else 'NONE')
        pairs=list(itertools.combinations(names,2))
        calls=[];tags=[]
        for a,b in pairs:
            A,B=tk[a],tk[b]
            for k,f in FACT[chain].items():
                if k in FEES:
                    for fee in FEES[k]: calls.append((f,cd('getPool(address,address,uint24)',['address','address','uint24'],[A,B,fee]))); tags.append((a,b,k,fee))
                elif k=='slip': pass
                elif k=='aerov2': calls.append((f,cd('getPool(address,address,bool)',['address','address','bool'],[A,B,False]))); tags.append((a,b,k,'vol'))
                elif k in('univ2','sushiv2','camv2'): calls.append((f,cd('getPair(address,address)',['address','address'],[A,B]))); tags.append((a,b,k,0))
                elif k=='camv3': calls.append((f,cd('poolByPair(address,address)',['address','address'],[A,B]))); tags.append((a,b,k,0))
        if 'slip' in FACT[chain]:
            f=FACT[chain]['slip']
            r=await mc(rpc,[(f,cd('tickSpacings()'))])
            ok,d=r[0]; ts=list(decode(['int24[]'],d)[0]) if ok else [1,50,100,200,2000]
            print('  slipstream tick spacings',ts)
            for a,b in pairs:
                for t in ts:
                    calls.append((f,cd('getPool(address,address,int24)',['address','address','int24'],[tk[a],tk[b],t]))); tags.append((a,b,'slip',t))
        res=await mc(rpc,calls)
        pools={}
        for (a,b,k,fee),(ok,d) in zip(tags,res):
            if not ok or len(d)<32: continue
            addr=decode(['address'],d[-32:])[0]
            if int(addr,16)==0: continue
            pools[addr]=dict(pair=(a,b),kind=k,tier=fee)
        print('  pools found',len(pools))
        # details: token0, token1, balances
        addrs=list(pools); calls=[]
        for p in addrs:
            i=pools[p]; A,B=tk[i['pair'][0]],tk[i['pair'][1]]
            calls+=[(p,cd('token0()')),(p,cd('token1()')),(A,cd('balanceOf(address)',['address'],[p])),(B,cd('balanceOf(address)',['address'],[p]))]
        res=await mc(rpc,calls)
        for j,p in enumerate(addrs):
            r=res[4*j:4*j+4]
            pools[p]['t0']=decode(['address'],r[0][1])[0]; pools[p]['t1']=decode(['address'],r[1][1])[0]
            pools[p]['balA']=decode(['uint256'],r[2][1])[0]; pools[p]['balB']=decode(['uint256'],r[3][1])[0]
        # prices from GeckoTerminal
        addrl=','.join(tk.values())
        pr=requests.get(f'https://api.geckoterminal.com/api/v2/simple/networks/{chain}/token_price/{addrl}',timeout=20).json()['data']['attributes']['token_prices']
        prices={n:float(pr.get(tk[n].lower(),0) or 0) for n in names}
        print('  prices',prices)
        for p,i in pools.items():
            a,b=i['pair']; da,db=meta[a][1],meta[b][1]
            i['tvl']=i['balA']/10**da*prices[a]+i['balB']/10**db*prices[b]
        await rpc.close()
        allres[chain]=dict(pools=pools,meta={n:[tk[n],*meta[n]] for n in names},prices=prices)
        time.sleep(3)
    json.dump(allres,open('pools_all.json','w'),indent=1)
    # pair summary
    for chain,d in allres.items():
        agg={}
        for p,i in d['pools'].items(): agg.setdefault(i['pair'],[]).append((i['tvl'],i['kind'],i['tier'],p))
        print(chain)
        rows=[]
        for pr,l in agg.items():
            big=[x for x in l if x[0]>=50000]
            rows.append((sum(x[0] for x in big),pr,len(big),len(l)))
        for tot,pr,nb,n in sorted(rows,reverse=True)[:25]:
            print(f'  {pr[0]}/{pr[1]} tvl>=50k pools={nb}/{n} total=${tot/1e6:.2f}M')
asyncio.run(main())
