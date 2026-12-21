import asyncio, json, sys
from reader import *
async def main():
    chain=sys.argv[1]
    rpc=Rpc(HOSTS[chain]); await rpc.start()
    specs=await build_specs(rpc,chain); print(len(specs))
    calls=[];idx=[]
    for sp in specs:
        c=calls_for(sp); idx.append((len(calls),len(c))); calls+=c
    res=await mcs(rpc,calls)
    st={}
    for sp,(i,n) in zip(specs,idx):
        s=parse(sp,res[i:i+n]); 
        if s: st[sp['addr']]=s[1]
    tm=await tick_snapshot(rpc,specs,st)
    for sp in specs:
        a=sp['addr']
        if a in tm:
            l=tm[a]; zero=sum(1 for t in l if t[2]==0)
            print(sp['kind'],sp['pair'],sp['tier'],'ts',sp['ts'],'cur',st[a],'n_ticks',len(l),'zero_gross',zero, 'range',(l[0][0],l[-1][0]) if l else None)
    print('requests',rpc.n,'429s',rpc.n429)
    await rpc.close()
asyncio.run(main())
