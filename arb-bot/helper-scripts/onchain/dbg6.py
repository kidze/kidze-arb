import asyncio, json
from reader import *
from engine import *
from verify_lib import quote
async def main():
    chain='base'; host=HOSTS[chain][0]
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
    a=[s for s in specs if s['kind']=='pancv3' and s['pair']=='USDC/cbBTC' and s['tier']==100][0]
    b=[s for s in specs if s['kind']=='slip' and s['pair']=='USDC/cbBTC' and s['tier']==2000][0]
    P=make_pool(a,st[a['addr']],tm.get(a['addr']),None,st[a['addr']][1]); Q=make_pool(b,st[b['addr']],tm.get(b['addr']),None,st[b['addr']][1])
    S=a['t1'].lower(); Sp=a['t0'].lower(); print('S',a['n1'],'Sp',a['n0'])
    sz=1000/PRICES[chain]['cbBTC']*10**8
    q1,_=await quote(rpc,chain,a,S,Sp,sz,bh,host); f1=P.swap(S,sz); print('leg1 quoter',q1,'sim',f1)
    q2,_=await quote(rpc,chain,b,Sp,S,q1,bh,host); f2=Q.swap(Sp,q1,{}); print('leg2 quoter',q2,'sim',f2,'inrange',Q.swap_inrange(Sp,q1))
    print('Q state',st[b['addr']],'ticks',tm.get(b['addr']),'Q.tick',Q.tick,'L',Q.L)
    await rpc.close()
asyncio.run(main())
