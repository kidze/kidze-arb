import asyncio
from reader import *
from tokens import *
QS_FEE='quoteExactInputSingle((address,address,uint256,uint24,uint160))'
QS_TS ='quoteExactInputSingle((address,address,uint256,int24,uint160))'
async def quote(rpc,chain,sp,tin,tout,amt,block,host):
    k=sp['kind']
    if k in ('univ3','pancv3','sushiv3'):
        d=cd(QS_FEE,['(address,address,uint256,uint24,uint160)'],[(tin,tout,int(amt),int(round(sp['fee']*1e6)),0)])
    elif k=='slip':
        d=cd(QS_TS,['(address,address,uint256,int24,uint160)'],[(tin,tout,int(amt),sp['ts'],0)])
    elif k=='camv3':
        d=cd('quoteExactInputSingle(address,address,uint256,uint160)',['address','address','uint256','uint160'],[tin,tout,int(amt),0])
    elif k=='aerov2':
        raw,e,h=await rpc.ethcall(sp['addr'],cd('getAmountOut(uint256,address)',['uint256','address'],[int(amt),tin]),block,host)
        return (u256(raw[:32]),None) if raw else (None,e)
    else: return None,'no quoter for kind'
    raw,e,h=await rpc.ethcall(QUOTER[chain][k],d,block,host)
    if raw is None: return None,e
    return u256(raw[:32]),None
