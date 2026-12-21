import sys,re,datetime
from cmatch import *
snap=int(sys.argv[1]); lo=float(sys.argv[2]); thr=float(sys.argv[3]); dd=float(sys.argv[4])
o=c_flags(snap,thr=thr)
BAD=re.compile(r'spread|exact score|handicap|o/u|total|both teams|halftime|1st half|corners|tie is|draw|first to|margin|set \d|map \d|game \d',re.I)
def D(s):
    return datetime.datetime.fromisoformat(s.replace('Z','+00:00')) if s else None
def ok(z):
    a,b=D(z['pend']),D(z['kexp'])
    if not a or not b: return False
    if a.tzinfo is None: a=a.replace(tzinfo=datetime.timezone.utc)
    return abs((a-b).total_seconds())/86400<=dd
f=[z for z in o if lo<=z['s']<1.0 and not BAD.search(z['poly_q']) and not BAD.search(z['ktitle']) and ok(z)]
print(len(o),len(f))
for z in sorted(f,key=lambda z:z['s']): print('%.3f sc%.2f %s'%(z['s'],z['sc'],z['typ']),'| P:',z['poly_q'][:70],'[',z['poly_out'],']%.3f'%z['pa'],'|| K:',z['ktitle'][:50],z['side'],'%.2f'%z['ka'],'|',(z['kevt'] or '')[:40],'| size P %.0f'%(z['pa_size']),z['pend'][:16] if z['pend'] else None,z['kexp'][:16] if z['kexp'] else None)
