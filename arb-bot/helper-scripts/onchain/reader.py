import json
from common import *
from tokens import *
PAIRS={'base':[('WETH','USDC'),('WETH','cbBTC'),('USDC','cbBTC'),('WETH','VVV'),('USDC','AERO'),('WETH','AERO'),('WETH','BRETT'),
               ('USDC','USDT'),('WETH','VIRTUAL'),('USDC','VIRTUAL'),('WETH','wstETH'),('WETH','cbETH')],
       'arbitrum':[('WETH','USDC'),('WETH','WBTC'),('USDC','WBTC'),('WETH','USDT'),('WETH','ARB'),('WETH','USDCe'),('WBTC','cbBTC'),
                   ('WETH','LINK'),('USDC','USDT'),('WETH','wstETH'),('WETH','PENDLE'),('USDC','ARB')]}
TS_BY_FEE={100:1,500:10,2500:50,3000:60,10000:200}
V3K=('univ3','pancv3','sushiv3','slip'); V2K=('univ2','sushiv2','aerov2','camv2')
def select(chain,min_tvl=20000):
    d=json.load(open('pools_all.json'))[chain]; meta=d['meta']; out=[]
    for p,i in d['pools'].items():
        if tuple(i['pair']) in [tuple(x) for x in PAIRS[chain]] and i['tvl']>=min_tvl:
            a,b=i['pair']
            sp=dict(chain=chain,addr=p,kind=i['kind'],tier=i['tier'],pair=f'{a}/{b}',t0=i['t0'],t1=i['t1'],tvl=i['tvl'],
                    sym0=[k for k,v in meta.items() if v[0].lower()==i['t0'].lower()][0] if False else None)
            # symbol names by address
            inv={v[0].lower():k for k,v in meta.items()}
            sp['n0']=inv[i['t0'].lower()]; sp['n1']=inv[i['t1'].lower()]
            sp['dec0']=meta[sp['n0']][2]; sp['dec1']=meta[sp['n1']][2]
            if i['kind'] in ('univ3','pancv3','sushiv3'): sp['ts']=TS_BY_FEE[i['tier']]; sp['fee']=i['tier']/1e6
            elif i['kind']=='slip': sp['ts']=i['tier']
            out.append(sp)
    return out
def calls_for(sp):
    a=sp['addr']; k=sp['kind']
    if k in ('univ3','pancv3','sushiv3'): return [(a,cd('slot0()')),(a,cd('liquidity()'))]
    if k=='slip': return [(a,cd('slot0()')),(a,cd('liquidity()')),(FACT[sp['chain']]['slip'],cd('getSwapFee(address)',['address'],[a]))]
    if k=='camv3': return [(a,cd('globalState()')),(a,cd('liquidity()'))]
    return [(a,cd('getReserves()'))]
def s256(b): return int.from_bytes(b,'big',signed=True)
def u256(b): return int.from_bytes(b,'big')
def parse(sp,res):
    """res: list of (ok,bytes) matching calls_for. returns list state or None"""
    k=sp['kind']
    if not all(r[0] and len(r[1])>=32 for r in res[:2 if k in V3K+('camv3',) else 1]): return None
    if k in V3K:
        d=res[0][1]; sqrtp=u256(d[0:32]); tick=s256(d[32:64]); L=u256(res[1][1][0:32])
        fee=None
        if k=='slip':
            fee=u256(res[2][1][0:32])/1e6 if res[2][0] and len(res[2][1])>=32 else None
        return [sqrtp,tick,L,fee]
    if k=='camv3':
        d=res[0][1]; return [u256(d[0:32]),s256(d[32:64]),u256(res[1][1][0:32]),u256(d[64:96])/1e6]
    d=res[0][1]; r=[u256(d[0:32]),u256(d[32:64])]
    if k=='camv2' and len(d)>=128: r+= [u256(d[64:96]),u256(d[96:128])]
    return r

async def mcs(rpc, calls, chunk=250, block='latest', host=None):
    out=[]
    for i in range(0,len(calls),chunk):
        raw,e,h=await rpc.ethcall(MC3, mc_agg(calls[i:i+chunk]), block, host)
        if raw is None: raise RuntimeError(f'multicall failed {e}')
        out+=mc_dec(raw)
    return out

async def build_specs(rpc, chain):
    specs=select(chain); ch=chain
    # statics
    calls=[]
    for sp in specs:
        k=sp['kind']
        if k=='aerov2': calls.append((FACT[ch]['aerov2'],cd('getFee(address,bool)',['address','bool'],[sp['addr'],False])))
        elif k=='camv3': calls.append((sp['addr'],cd('tickSpacing()')))
        elif k=='camv2': calls.append((sp['addr'],cd('stableSwap()')))
        else: calls.append((sp['addr'],cd('token0()')))
    res=await mcs(rpc,calls)
    keep=[]
    for sp,(ok,d) in zip(specs,res):
        k=sp['kind']
        if k=='aerov2': sp['fee']=u256(d[:32])/10000
        elif k=='camv3': sp['ts']=s256(d[:32])
        elif k=='camv2':
            if u256(d[:32])==1: continue   # stable curve -> skipped
        elif k in ('univ2','sushiv2'): sp['fee']=0.003
        keep.append(sp)
    return keep

def word_of(tick,ts): return (tick//ts)>>8
async def tick_snapshot(rpc, specs, state, window=1000, block='latest'):
    WIN=lambda sp: max(window,3*sp['ts'])
    """state: addr -> current tick. returns addr -> [(tick,net,gross)]"""
    v3=[sp for sp in specs if sp['kind'] in V3K+('camv3',) and sp['addr'] in state]
    calls=[];meta=[]
    for sp in v3:
        t=state[sp['addr']]; ts=1 if sp['kind']=='camv3' else sp['ts']
        W=WIN(sp)
        for w in range(word_of(t-W,ts),word_of(t+W,ts)+1):
            fn='tickTable(int16)' if sp['kind']=='camv3' else 'tickBitmap(int16)'
            calls.append((sp['addr'],cd(fn,['int16'],[w]))); meta.append((sp,w))
    res=await mcs(rpc,calls,200,block)
    found={sp['addr']:[] for sp in v3}
    for (sp,w),(ok,d) in zip(meta,res):
        if not ok or len(d)<32: continue
        v=u256(d[:32]); ts=1 if sp['kind']=='camv3' else sp['ts']; t=state[sp['addr']]
        for b in range(256):
            if v>>b&1:
                tick=((w<<8)+b)*ts
                if t-WIN(sp)<=tick<=t+WIN(sp): found[sp['addr']].append(tick)
    calls=[];meta=[]
    for a,l in found.items():
        for tick in l: calls.append((a,cd('ticks(int24)',['int24'],[tick]))); meta.append((a,tick))
    res=await mcs(rpc,calls,200,block)
    out={a:[] for a in found}
    for (a,tick),(ok,d) in zip(meta,res):
        if ok and len(d)>=64: out[a].append((tick,s256(d[32:64]),u256(d[:32])))
    for a in out: out[a].sort()
    return out
