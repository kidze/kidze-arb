import sys,re,datetime,json,gzip,os
from cmatch import *
BAD=re.compile(r'spread|exact score|handicap|o/u|total|both teams|halftime|1st half|corners|tie is|draw|first to|margin|set \d|map \d|game \d',re.I)
def D(s):
    if not s: return None
    d=datetime.datetime.fromisoformat(s.replace('Z','+00:00'))
    return d if d.tzinfo else d.replace(tzinfo=datetime.timezone.utc)
def okd(z,dd=3):
    a,b=D(z['pend']),D(z['kexp'])
    return bool(a and b and abs((a-b).total_seconds())/86400<=dd)
for snap in map(int,sys.argv[1:]):
    fn='cflags%02d.json'%snap
    if os.path.exists(fn): continue
    o=c_flags(snap,thr=0.7)
    f=[z for z in o if z['s']<1.0 and z['s']>=0.9 and not BAD.search(z['poly_q']) and not BAD.search(z['ktitle']) and okd(z)]
    json.dump({'n_eval':len(o),'flags':f},open(fn,'w'))
    print(snap,len(o),len(f),flush=True)
