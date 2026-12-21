import asyncio, json, sys, collections, statistics, time, random
from common import *
from eth_utils import keccak
from engine import PRICES
CHAIN=sys.argv[1]; HOURS=float(sys.argv[2]); OUT='raw_'+CHAIN
BPS={'base':5.0,'arbitrum':3.65}[CHAIN]
specs=json.load(open(f'{OUT}/specs.json'))['specs']
T_V3=['0x'+keccak(text=s).hex() for s in ['Swap(address,address,int256,int256,uint160,uint128,int24)','Swap(address,address,int256,int256,uint160,uint128,int24,uint128,uint128)']]
T_V2='0x'+keccak(text='Swap(address,uint256,uint256,uint256,uint256,address)').hex()
bypool={sp['addr'].lower():k for k,sp in enumerate(specs)}
tokinfo={}
for sp in specs: tokinfo[sp['t0'].lower()]=(sp['n0'],sp['dec0']); tokinfo[sp['t1'].lower()]=(sp['n1'],sp['dec1'])
def s256(x): return x-2**256 if x>=2**255 else x
logf=open(f'{OUT}/realized72.log','a',buffering=1)
def L(*a): logf.write(time.strftime('%H:%M:%S ')+' '.join(str(x) for x in a)+'\n')
async def get_logs(rpc,lo,hi,groups):
    out=[]
    for g in groups:
        got=None
        for h in (HOSTS[CHAIN][::-1] if CHAIN=='base' else HOSTS[CHAIN]):
            r,e,_=await rpc.call('eth_getLogs',[{'fromBlock':hex(lo),'toBlock':hex(hi),'address':g,'topics':[T_V3+[T_V2]]}],h)
            if r is not None: got=r; break
            last=e
        if got is None: return ('ERR',last)
        out+=got
    return out
async def main():
    rpc=Rpc(HOSTS[CHAIN],min_gap=0.7); await rpc.start()
    r,_,_=await rpc.call('eth_blockNumber',[],HOSTS[CHAIN][0]); head=int(r,16)
    b_hi=head-200; b_lo=int(b_hi-HOURS*3600*BPS)
    addrs=list(bypool)
    groups=[addrs[k:k+10] for k in range(0,len(addrs),10)] if CHAIN=='base' else [addrs]
    logs=[]; lo=b_lo; step=10000 if CHAIN=='base' else 20000
    while lo<=b_hi:
        hi=min(b_hi,lo+step-1)
        r=await get_logs(rpc,lo,hi,groups)
        if isinstance(r,tuple):
            L('getLogs err',lo,hi,str(r[1])[:150],'step',step)
            if step>200: step//=2; continue
            else: break
        for lg in r:
            d=bytes.fromhex(lg['data'][2:]); k=bypool[lg['address'].lower()]
            if lg['topics'][0]==T_V2:
                i0,i1,o0,o1=[int.from_bytes(d[j*32:j*32+32],'big') for j in range(4)]; a0=i0-o0; a1=i1-o1; sp_=0
            else: a0=s256(int.from_bytes(d[0:32],'big')); a1=s256(int.from_bytes(d[32:64],'big')); sp_=int.from_bytes(d[64:96],'big')
            logs.append((lg['transactionHash'],k,a0,a1,int(lg['blockNumber'],16),int(lg['transactionIndex'],16),sp_))
        lo=hi+1
        if len(r)<2500 and step<(10000 if CHAIN=='base' else 20000): step*=2
        L('progress',lo-b_lo,'/',b_hi-b_lo,'logs',len(logs),'req',rpc.n,'429',rpc.n429)
    # block timestamps for window
    t=[]
    for b in (b_lo,b_hi):
        for h in HOSTS[CHAIN]:
            rr,_,_=await rpc.call('eth_getBlockByNumber',[hex(b),False],h)
            if rr: t.append(int(rr['timestamp'],16)); break
    win_s=t[1]-t[0]; L('window seconds',win_s,'blocks',b_hi-b_lo)
    tx=collections.defaultdict(list)
    for (h_,k,a0,a1,b_,ti,_sp) in logs: tx[h_].append((k,a0,a1,b_,ti))
    arbs=[]; ncat=collections.Counter()
    for h,sw in tx.items():
        pools={s[0] for s in sw}
        if len(sw)<2 or len(pools)<2: continue
        ncat['multi']+=1
        flow=collections.defaultdict(float); vol=collections.defaultdict(float)
        for k,a0,a1,b,ti in sw:
            sp=specs[k]; t0=sp['t0'].lower(); t1=sp['t1'].lower()
            flow[t0]-=a0; flow[t1]-=a1; vol[t0]+=abs(a0); vol[t1]+=abs(a1)
        fusd={};vusd={}
        for tk,f in flow.items():
            n,dec=tokinfo[tk]; fusd[tk]=f/10**dec*PRICES[CHAIN][n]; vusd[tk]=vol[tk]/10**dec*PRICES[CHAIN][n]
        gv=sum(vusd.values())/2
        if gv<=0: continue
        tot=sum(fusd.values()); mn=min(fusd.values())
        if tot>0 and mn>=-0.002*gv:
            arbs.append(dict(tx=h,block=sw[0][3],pos=sw[0][4],gross=tot,volume=gv,pairs=sorted({specs[k]['pair'] for k in pools}),npools=len(pools),nsw=len(sw)))
    L('swap logs',len(logs),'txs',len(tx),'multi-pool',ncat['multi'],'arb-like',len(arbs))
    # receipts: top 250 by gross + 150 random others
    arbs.sort(key=lambda a:-a['gross']); top=arbs[:250]; rest=arbs[250:]; random.Random(1).shuffle(rest); sel=top+rest[:150]
    bcache={}
    for n,a in enumerate(sel):
        rc=None
        for h in (HOSTS[CHAIN][::-1] if CHAIN=='base' else HOSTS[CHAIN]):
            rc,_,_=await rpc.call('eth_getTransactionReceipt',[a['tx']],h)
            if rc: break
        if not rc: a['err']='no receipt'; continue
        a['to']=(rc['to'] or '').lower(); a['frm']=rc['from'].lower(); gu=int(rc['gasUsed'],16); egp=int(rc['effectiveGasPrice'],16)
        a['gas_used']=gu; l1=int(rc.get('l1Fee','0x0'),16) if CHAIN=='base' else 0
        a['gas_usd']=(gu*egp+l1)/1e18*PRICES[CHAIN]['WETH']; a['status']=rc['status']; bn=a['block']
        if bn not in bcache:
            b=None
            for h in (HOSTS[CHAIN][::-1] if CHAIN=='base' else HOSTS[CHAIN]):
                b,_,_=await rpc.call('eth_getBlockByNumber',[hex(bn),False],h)
                if b: break
            bcache[bn]=(int(b['baseFeePerGas'],16),len(b['transactions'])) if b else (egp,None)
        bf,nt=bcache[bn]; a['tip_gwei']=(egp-bf)/1e9; a['tip_usd']=(egp-bf)*gu/1e18*PRICES[CHAIN]['WETH']; a['ntx']=nt; a['net']=a['gross']-a['gas_usd']
        if n%50==0: L('receipts',n,'/',len(sel))
    # hourly buckets of arb gross and ETH range (from main WETH/USDC pool swap events)
    json.dump(dict(arbs=arbs,sel=len(sel),n_logs=len(logs),n_tx=len(tx),window=[b_lo,b_hi],win_s=win_s,n_multi=ncat['multi']),open(f'{OUT}/realized72.json','w'))
    L('DONE requests',rpc.n,'429',rpc.n429)
    await rpc.close()
asyncio.run(main())
