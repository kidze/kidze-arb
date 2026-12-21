import sys,re
from cmatch import *
snap=int(sys.argv[1]); lo=float(sys.argv[2]); thr=float(sys.argv[3])
o=c_flags(snap,thr=thr)
BAD=re.compile(r'spread|exact score|handicap|o/u|total|both teams|halftime|1st half|corners|tie is|draw|first to|margin',re.I)
f=[z for z in o if lo<=z['s']<1.0 and not BAD.search(z['poly_q']) and not BAD.search(z['ktitle'])]
print(len(o),len(f))
for z in sorted(f,key=lambda z:z['s']): print('%.3f sc%.2f %s'%(z['s'],z['sc'],z['typ']),'| P:',z['poly_q'][:70],'[',z['poly_out'],']%.3f'%z['pa'],'|| K:',z['ktitle'][:50],z['side'],'%.2f'%z['ka'],'|',(z['kevt'] or '')[:40],'| size P %.0f'%(z['pa_size']),z['pend'][:10] if z['pend'] else None,z['kexp'][:10] if z['kexp'] else None)
