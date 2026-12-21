import asyncio, json, websockets, time
async def probe(name,url,msgs,n=4,wait=12):
    try:
        async with websockets.connect(url,open_timeout=12,max_size=2**24) as ws:
            for m in msgs: await ws.send(json.dumps(m))
            t=time.time(); k=0
            while k<n and time.time()-t<wait:
                r=await asyncio.wait_for(ws.recv(),wait); k+=1
                print(f'[{name}]',len(r),r[:330] if isinstance(r,str) else r[:80])
    except Exception as e: print(f'[{name}] ERR',repr(e)[:200])
async def main():
    await asyncio.gather(
     probe('HL','wss://api.hyperliquid.xyz/ws',[{"method":"subscribe","subscription":{"type":"bbo","coin":"BTC"}},{"method":"subscribe","subscription":{"type":"bbo","coin":"xyz:NVDA"}}]),
     probe('LTtick','wss://mainnet.zklighter.elliot.ai/stream',[{"type":"subscribe","channel":"ticker/1"}]),
     probe('LTbook','wss://mainnet.zklighter.elliot.ai/stream',[{"type":"subscribe","channel":"order_book/1"}],3),
     probe('AS','wss://fstream.asterdex.com/stream?streams=!bookTicker',[],2),
     probe('BY','wss://stream.bybit.com/v5/public/linear',[{"op":"subscribe","args":["orderbook.1.BTCUSDT","orderbook.1.WIFUSDT"]}],4))
asyncio.run(main())
