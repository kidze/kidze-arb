import asyncio, json, sys
from reader import *
from engine import *
from eth_abi import decode
async def main():
    chain='arbitrum'; host=HOSTS[chain][0]
    rpc=Rpc(HOSTS[chain]); await rpc.start()
    r,_,_=await rpc.call('eth_blockNumber',[],host); blk=int(r,16)-3; bh=hex(blk)
    specs=await build_specs(rpc,chain)
    sp=[s for s in specs if s['kind']=='univ3' and s['pair']=='WETH/USDC' and s['tier']==100][0]
    st=parse(sp,[(1,x) for x in [None]]) if False else None
    calls=calls_for(sp); res=await mcs(rpc,calls,250,bh,host); st=parse(sp,res)
    tm=await tick_snapshot(rpc,[sp],{sp['addr']:st[1]},1000,bh)
    P=make_pool(sp,st,tm[sp['addr']])
    print('tick',st[1],'L',st[2],'sqrtp',P.s,'fee',P.fee)
    print('ticks near:',[(t,n) for t,n,g in tm[sp['addr']] if abs(t-st[1])<60])
    tl=tm[sp['addr']]; cur=st[1]; L=st[2]
    below=[x for x in tl if x[0]<=cur][::-1]
    print('below',len(below),below[:20])
    LL=L
    for t,n,g in below[:20]:
        LL-=n; print('  cross',t,'net',n,'L after',LL)
    above=[x for x in tl if x[0]>cur]
    print('above n',len(above),above[:10])
    return
    for usdv in [10,100,500,2000,10000]:
        for tin,tout,nm,dec in [(sp['t0'],sp['t1'],sp['n0'],sp['dec0']),(sp['t1'],sp['t0'],sp['n1'],sp['dec1'])]:
            amt=usdv/PRICES[chain][nm]*10**dec
            d=cd(QS,['(address,address,uint256,uint24,uint160)'],[(tin,tout,int(amt),100,0)])
            raw,e,h=await rpc.ethcall(QUOTER[chain]['univ3'],d,bh,host)
            q=decode(['uint256','uint160','uint32','uint256'],raw)
            info={}
            w=P.swap(tin.lower(),amt,info); ir=P.swap_inrange(tin.lower(),amt)
            print(f'${usdv} in {nm}: quoter {q[0]} crossed {q[2]} sqrtAfter_tick? | walk {w:.0f} ({(w/q[0]-1)*100:+.3f}%) inrange {ir:.0f} ({(ir/q[0]-1)*100:+.3f}%) crossed_sim {info}')
    await rpc.close()
QS='quoteExactInputSingle((address,address,uint256,uint24,uint160))'
asyncio.run(main())
