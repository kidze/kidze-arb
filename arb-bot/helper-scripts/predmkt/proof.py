import sys,json,time,datetime
from lib import *
def book(t):
    r=get(CLOB+'/book',{'token_id':t}); t_loc=time.time()
    b=r.json()
    asks=sorted((float(x['price']),float(x['size'])) for x in b['asks'])
    return {'asks':asks,'ts':int(b['timestamp']),'loc':t_loc}
def kbook(tick):
    r=get(KAL+'/markets/%s/orderbook'%tick); t_loc=time.time()
    return r.json(),t_loc
def kmarket(tick):
    r=get(KAL+'/markets/'+tick); return r.json()['market']
