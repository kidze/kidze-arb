import asyncio, json, sys, collections
from common import *
from eth_utils import keccak
from engine import PRICES
CHAIN=sys.argv[1]; N=int(sys.argv[2]) if len(sys.argv)>2 else 30
OUT='raw_'+CHAIN
SWAP_T={ '0x'+keccak(text=s).hex() for s in [
 'Swap(address,address,int256,int256,uint160,uint128,int24)',
 'Swap(address,address,int256,int256,uint160,uint128,int24,uint128,uint128)',
 'Swap(address,uint256,uint256,uint256,uint256,address)']}
async def main():
    specs=json.load(open(f'{OUT}/specs.json'))['specs']
    rows=json.load(open(f'{OUT}/analysis_rows.json')); bl=rows['blocks']
    eps=json.load(open(f'{OUT}/top_episodes.json'))[:N]
    rpc=Rpc(HOSTS[CHAIN],min_gap=0.5); await rpc.start()
    eth=PRICES[CHAIN]['WETH']; out=[]
    for e in eps:
        a=specs[e['A']]['addr']; b=specs[e['B']]['addr']
        nxt=[x for x in bl if x>e['b1']]
        if not nxt: continue
        lo=e['b1']+1; hi=nxt[0]
        r,err,_=await rpc.call('eth_getLogs',[{'fromBlock':hex(lo),'toBlock':hex(hi),'address':[a,b]}],HOSTS[CHAIN][0] if CHAIN=='arbitrum' else HOSTS[CHAIN][1])
        if r is None: out.append(dict(ep=e,err=str(err)[:200])); continue
        tx=collections.defaultdict(lambda:{a:0,b:0,'blk':None,'idx':None})
        for lg in r:
            if lg['topics'] and lg['topics'][0] in SWAP_T:
                d=tx[lg['transactionHash']]; d[lg['address'].lower()]+=1; d['blk']=int(lg['blockNumber'],16)
        both=[h for h,d in tx.items() if d[a.lower()] and d[b.lower()]]
        pick=both[0] if both else None
        rec=dict(pair=e['pair'],ep_start=e['b0'],ep_end=e['b1'],range=[lo,hi],profit_max=e['max'],pools=[f"{specs[e['A']]['kind']}:{specs[e['A']]['tier']}",f"{specs[e['B']]['kind']}:{specs[e['B']]['tier']}"],
                 n_swap_txs=len(tx),n_both_pool_txs=len(both))
        if pick is None and tx:
            rec['note']='no single tx touched both pools; single-pool swaps: '+str(len(tx))
            pick=max(tx,key=lambda h:sum(1 for _ in [0]))  # first
        if pick:
            rc=None
            for _ in range(4):
                rc,_,_=await rpc.call('eth_getTransactionReceipt',[pick])
                if rc: break
            if not rc: rec['err']='receipt missing'; out.append(rec); continue
            blk=None
            for _ in range(4):
                blk,_,_=await rpc.call('eth_getBlockByNumber',[rc['blockNumber'],False])
                if blk: break
            tr=None
            for _ in range(4):
                tr,_,_=await rpc.call('eth_getTransactionByHash',[pick])
                if tr: break
            tr=tr or {}
            egp=int(rc['effectiveGasPrice'],16); bf=int(blk['baseFeePerGas'],16) if blk else egp; gu=int(rc['gasUsed'],16)
            rec.update(tx=pick,block=int(rc['blockNumber'],16),pos=int(rc['transactionIndex'],16),ntx=len(blk['transactions']) if blk else None,frm=rc['from'],to=rc['to'],gas_used=gu,
                       eff_gas_gwei=egp/1e9,base_fee_gwei=bf/1e9,tip_gwei=(egp-bf)/1e9,tip_usd=(egp-bf)*gu/1e18*eth,gas_usd=egp*gu/1e18*eth,
                       max_prio=int(tr.get('maxPriorityFeePerGas','0x0'),16)/1e9 if tr else None, tx_type=tr.get('type') if tr else None)
        out.append(rec); print(json.dumps(rec)[:500])
    json.dump(out,open(f'{OUT}/winners.json','w'),indent=1)
    c=collections.Counter(r.get('to') for r in out if r.get('to')); print('to-address counts',c.most_common(10))
    c=collections.Counter(r.get('frm') for r in out if r.get('frm')); print('from-address counts',c.most_common(10))
    await rpc.close()
asyncio.run(main())
