import asyncio, json
from reader import *
async def main():
    for chain in ['base','arbitrum']:
        rpc=Rpc(HOSTS[chain]); await rpc.start()
        specs=select(chain); print(chain,len(specs))
        calls=[];idx=[]
        for sp in specs:
            c=calls_for(sp); idx.append((len(calls),len(c))); calls+=c
        raw,e,h=await rpc.ethcall(MC3,mc_agg(calls)); res=mc_dec(raw)
        bad=0
        for sp,(i,n) in zip(specs,idx):
            st=parse(sp,res[i:i+n])
            if st is None: bad+=1; print('BAD',sp['kind'],sp['pair'],sp['addr'],[ (r[0],r[1][:8].hex()) for r in res[i:i+n]])
            else: sp['st']=st
        print('  bad',bad)
        # extra statics
        for sp in specs:
            if sp['kind']=='slip':
                r,e,h=await rpc.ethcall(sp['addr'],cd('fee()')); sp['fee_pool']=int.from_bytes(r,'big') if r else None
                r,e,h=await rpc.ethcall(sp['addr'],cd('tickSpacing()')); sp['ts_chk']=s256(r) if r else None
                print('  slip',sp['pair'],sp['tier'],'getSwapFee',sp['st'][3],'pool.fee',sp['fee_pool'],'ts',sp['ts_chk'])
            if sp['kind']=='camv3':
                r,e,h=await rpc.ethcall(sp['addr'],cd('tickSpacing()')); print('  camv3',sp['pair'],'fee',sp['st'][3],'ts',s256(r) if r else None)
            if sp['kind']=='aerov2':
                r,e,h=await rpc.ethcall(FACT[chain]['aerov2'],cd('getFee(address,bool)',['address','bool'],[sp['addr'],False])); print('  aerov2 fee',sp['pair'],int.from_bytes(r,'big') if r else e)
            if sp['kind']=='camv2':
                r,e,h=await rpc.ethcall(sp['addr'],cd('stableSwap()')); print('  camv2',sp['pair'],'stable',r.hex()[-2:] if r else e, sp['st'])
        await rpc.close()
asyncio.run(main())
