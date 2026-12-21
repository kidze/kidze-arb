import asyncio, json, sys, collections, statistics, time
from common import *
from eth_utils import keccak
from engine import PRICES
CHAIN=sys.argv[1]; OUT='raw_'+CHAIN
specs=json.load(open(f'{OUT}/specs.json'))['specs']
rows=json.load(open(f'{OUT}/analysis_rows.json')); bl=rows['blocks']; b_lo,b_hi=bl[0],bl[-1]
WIN_S=62.0*60
T_V3=['0x'+keccak(text=s).hex() for s in ['Swap(address,address,int256,int256,uint160,uint128,int24)','Swap(address,address,int256,int256,uint160,uint128,int24,uint128,uint128)']]
T_V2='0x'+keccak(text='Swap(address,uint256,uint256,uint256,uint256,address)').hex()
bypool={sp['addr'].lower():k for k,sp in enumerate(specs)}
tokinfo={}
for sp in specs:
    tokinfo[sp['t0'].lower()]=(sp['n0'],sp['dec0']); tokinfo[sp['t1'].lower()]=(sp['n1'],sp['dec1'])
def s256(x): return x-2**256 if x>=2**255 else x
async def get_logs(rpc,lo,hi):
    addrs=list(bypool); out=[]
    groups=[addrs[k:k+10] for k in range(0,len(addrs),10)] if CHAIN=='base' else [addrs]
    for g in groups:
        got=None; last=None
        for h in (HOSTS[CHAIN][::-1] if CHAIN=='base' else HOSTS[CHAIN]):
            r,e,_=await rpc.call('eth_getLogs',[{'fromBlock':hex(lo),'toBlock':hex(hi),'address':g,'topics':[T_V3+[T_V2]]}],h)
            if r is not None: got=r; break
            last=e
        if got is None: return ('ERR',last)
        out+=got
    return out
async def main():
    rpc=Rpc(HOSTS[CHAIN],min_gap=0.8); await rpc.start()
    logs=[]; lo=b_lo; step=2000
    while lo<=b_hi:
        hi=min(b_hi,lo+step-1)
        r=await get_logs(rpc,lo,hi)
        if isinstance(r,tuple):
            print('getLogs err',lo,hi,str(r[1])[:150],file=sys.stderr)
            if step>100: step//=2; continue
            else: break
        logs+=r; lo=hi+1
    json.dump(logs,open(f'{OUT}/swap_logs.json','w'))
    print(CHAIN,'swap logs',len(logs),'requests',rpc.n,file=sys.stderr)
    tx=collections.defaultdict(list)
    for lg in logs:
        k=bypool[lg['address'].lower()]; d=bytes.fromhex(lg['data'][2:]); t0=lg['topics'][0]
        if t0==T_V2:
            i0,i1,o0,o1=[int.from_bytes(d[j*32:j*32+32],'big') for j in range(4)]; a0=i0-o0; a1=i1-o1
        else:
            a0=s256(int.from_bytes(d[0:32],'big')); a1=s256(int.from_bytes(d[32:64],'big'))
        tx[lg['transactionHash']].append((k,a0,a1,int(lg['blockNumber'],16),int(lg['transactionIndex'],16)))
    arbs=[]
    for h,sw in tx.items():
        pools={s[0] for s in sw}
        if len(sw)<2 or len(pools)<2: continue
        flow=collections.defaultdict(float); vol=collections.defaultdict(float)
        for k,a0,a1,b,ti in sw:
            sp=specs[k]; t0=sp['t0'].lower(); t1=sp['t1'].lower()
            flow[t0]-=a0; flow[t1]-=a1; vol[t0]+=abs(a0); vol[t1]+=abs(a1)
        fusd={}; vusd={}
        for t,f in flow.items():
            n,dec=tokinfo[t]; fusd[t]=f/10**dec*PRICES[CHAIN][n]; vusd[t]=vol[t]/10**dec*PRICES[CHAIN][n]
        gv=sum(vusd.values())/2
        if gv<=0: continue
        tot=sum(fusd.values()); mn=min(fusd.values())
        if tot>0 and mn>=-0.002*gv:
            pairs={specs[k]['pair'] for k in pools}
            arbs.append(dict(tx=h,block=sw[0][3],pos=sw[0][4],gross=tot,volume=gv,pairs=sorted(pairs),npools=len(pools),nsw=len(sw)))
    print(CHAIN,'txs with swaps',len(tx),'multi-pool',sum(1 for s in tx.values() if len({x[0] for x in s})>=2),'cyclic-arb-like',len(arbs),file=sys.stderr)
    # receipts for all arb-like txs (cap 700 by gross)
    arbs.sort(key=lambda a:-a['gross']); sel=arbs[:700]
    bcache={}
    for a in sel:
        rc=None
        for h in HOSTS[CHAIN]:
            rc,_,_=await rpc.call('eth_getTransactionReceipt',[a['tx']],h)
            if rc: break
        if not rc: a['err']='no receipt'; continue
        a['to']=(rc['to'] or '').lower(); a['frm']=rc['from'].lower(); gu=int(rc['gasUsed'],16); egp=int(rc['effectiveGasPrice'],16)
        a['gas_used']=gu; l1=int(rc.get('l1Fee','0x0'),16) if CHAIN=='base' else 0
        a['gas_usd']=(gu*egp+l1)/1e18*PRICES[CHAIN]['WETH']; a['status']=rc['status']
        bn=a['block']
        if bn not in bcache:
            b=None
            for h in HOSTS[CHAIN]:
                b,_,_=await rpc.call('eth_getBlockByNumber',[hex(bn),False],h)
                if b: break
            bcache[bn]=(int(b['baseFeePerGas'],16),len(b['transactions'])) if b else (egp,None)
        bf,nt=bcache[bn]; a['tip_gwei']=(egp-bf)/1e9; a['tip_usd']=(egp-bf)*gu/1e18*PRICES[CHAIN]['WETH']; a['ntx']=nt
        a['net']=a['gross']-a['gas_usd']
    json.dump(dict(arbs=arbs,sel=len(sel),n_logs=len(logs),n_tx=len(tx),window=[b_lo,b_hi]),open(f'{OUT}/realized.json','w'))
    print(CHAIN,'done requests',rpc.n,'429',rpc.n429,file=sys.stderr)
    await rpc.close()
asyncio.run(main())
