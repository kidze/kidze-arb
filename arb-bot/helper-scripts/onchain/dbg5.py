import asyncio, json
from reader import *
from engine import *
from verify_lib import quote
async def main():
    chain='base'; host=HOSTS[chain][0]
    rpc=Rpc(HOSTS[chain]); await rpc.start()
    r,_,_=await rpc.call('eth_blockNumber',[],host); blk=int(r,16)-3; bh=hex(blk)
    specs=await build_specs(rpc,chain)
    sp=[s for s in specs if s['kind']=='slip' and s['pair']=='USDC/cbBTC' and s['tier']==2000][0]
    res=await mcs(rpc,calls_for(sp),250,bh,host); st=parse(sp,res)
    tm=await tick_snapshot(rpc,[sp],{sp['addr']:st[1]},1000,bh)
    print('state',st,'ticks',tm[sp['addr']],'t0',sp['n0'],'t1',sp['n1'],'tvl',sp['tvl'])
    P=make_pool(sp,st,tm[sp['addr']],None,st[1]); print('L',P.L,'edges',P.elo,P.ehi,'cur sqrt',P.s)
    for usdv in (10,100,1000,10000):
        for tin,tout,nm,dec in [(sp['t0'],sp['t1'],sp['n0'],sp['dec0']),(sp['t1'],sp['t0'],sp['n1'],sp['dec1'])]:
            amt=usdv/PRICES[chain][nm]*10**dec
            q,e=await quote(rpc,chain,sp,tin,tout,amt,bh,host)
            info={}; w=P.swap(tin.lower(),amt,info)
            print(f'${usdv} in {nm}: quoter {q} sim {w:.0f} ratio {w/q if q else None} info {info}')
    await rpc.close()
asyncio.run(main())
