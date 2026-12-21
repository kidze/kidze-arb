import bisect, math
Q96=2**96
def sq(tick): return 1.0001**(tick/2.0)

class V2:
    kind='v2'
    def __init__(s,t0,t1,r0,r1,fee0,fee1=None):
        s.t0,s.t1=t0,t1; s.r0=float(r0); s.r1=float(r1); s.f0=fee0; s.f1=fee0 if fee1 is None else fee1
    def fee_in(s,tok): return s.f0 if tok==s.t0 else s.f1
    def swap(s,tok_in,amt):
        if amt<=0: return 0.0
        if tok_in==s.t0: rin,rout,f=s.r0,s.r1,s.f0
        else: rin,rout,f=s.r1,s.r0,s.f1
        a=amt*(1-f); return a*rout/(rin+a)
    def swap_inrange(s,tok_in,amt): return s.swap(tok_in,amt)
    def spot(s,tok_in):  # marginal out per in, before fee
        return (s.r1/s.r0) if tok_in==s.t0 else (s.r0/s.r1)
    def virt(s): return s.r0,s.r1   # in-range virtual reserves
    def depth_ok(s): return s.r0>0 and s.r1>0

class V3:
    kind='v3'
    def __init__(s,t0,t1,sqrtp_x96,tick,L,fee,ticks=None,pre=None,edges=None):
        s.elo=sq(edges[0]) if edges else None; s.ehi=sq(edges[1]) if edges else None
        s.t0,s.t1=t0,t1; s.s=sqrtp_x96/Q96; s.tick=tick; s.L=float(L); s.fee=fee
        if pre is not None: s.tk,s.net=pre
        else:
            s.ticks=ticks or []
            s.tk=[t for t,_ in s.ticks]; s.net=[n for _,n in s.ticks]
        s.cross_flag=False; s.end_flag=False; s.extrap=False
    def fee_in(s,tok): return s.fee
    def spot(s,tok_in): return s.s**2 if tok_in==s.t0 else 1.0/(s.s**2)
    def virt(s): return s.L/s.s, s.L*s.s
    def depth_ok(s): return s.L>0
    def swap(s,tok_in,amt,info=None):
        if amt<=0: return 0.0
        rem=amt*(1-s.fee); out=0.0; L=s.L; p=s.s; cur=s.tick; crossed=0; end=False
        if tok_in==s.t0:
            j=bisect.bisect_right(s.tk,cur)-1
            while rem>1e-9:
                if j<0:
                    end=True
                    if L>0:
                        if s.elo is not None and s.elo<p:
                            need=L*(1/s.elo-1/p)
                            if rem<=need: pn=L*p/(L+rem*p); out+=L*(p-pn); rem=0; break
                            out+=L*(p-s.elo); rem-=need; p=s.elo
                        if s.extrap and rem>0: pn=L*p/(L+rem*p); out+=L*(p-pn)
                    rem=0; break
                tk=s.tk[j]; pb=sq(tk)
                if L>0:
                    need=L*(1/pb-1/p)
                    if rem<=need:
                        pn=L*p/(L+rem*p); out+=L*(p-pn); rem=0; break
                    out+=L*(p-pb); rem-=need
                p=pb; L-=s.net[j]; j-=1; crossed+=1
        else:
            j=bisect.bisect_right(s.tk,cur)
            while rem>1e-9:
                if j>=len(s.tk):
                    end=True
                    if L>0:
                        if s.ehi is not None and s.ehi>p:
                            need=L*(s.ehi-p)
                            if rem<=need: pn=p+rem/L; out+=L*(1/p-1/pn); rem=0; break
                            out+=L*(1/p-1/s.ehi); rem-=need; p=s.ehi
                        if s.extrap and rem>0: pn=p+rem/L; out+=L*(1/p-1/pn)
                    rem=0; break
                tk=s.tk[j]; pb=sq(tk)
                if L>0:
                    need=L*(pb-p)
                    if rem<=need:
                        pn=p+rem/L; out+=L*(1/p-1/pn); rem=0; break
                    out+=L*(1/p-1/pb); rem-=need
                p=pb; L+=s.net[j]; j+=1; crossed+=1
        if info is not None: info['crossed']=max(info.get('crossed',0),crossed); info['end']=info.get('end',False) or end
        return out
    def swap_inrange(s,tok_in,amt):
        """closed-form single-range swap (virtual reserves), fee on input"""
        x,y=s.virt(); a=amt*(1-s.fee)
        return a*y/(x+a) if tok_in==s.t0 else a*x/(y+a)

def prefilter(P,Q,S,Sp):
    """marginal round trip: S->Sp in P, Sp->S in Q. >1 means profitable at tiny size"""
    return P.spot(S)*(1-P.fee_in(S))*Q.spot(Sp)*(1-Q.fee_in(Sp))

def closed_form(P,Q,S,Sp):
    """in-range closed form optimum using virtual reserves. returns (t*, profit) raw units of S"""
    def rs(pool,tin):
        x,y=pool.virt()
        return (x,y) if tin==pool.t0 else (y,x)   # (reserve_in, reserve_out)
    yA,xA=rs(P,S); xB,yB=rs(Q,Sp)      # A: in S (y), out Sp (x); B: in Sp (x), out S (y)
    gA=1-P.fee_in(S); gB=1-Q.fee_in(Sp)
    K1=gA*gB*xA*yB; K2=xB*yA; K3=gA*(xB+gB*xA)
    if K1<=K2: return 0.0,0.0
    t=(math.sqrt(K1*K2)-K2)/K3
    return t, K1*t/(K2+K3*t)-t

def exact_profit(P,Q,S,Sp,t,info=None):
    o1=P.swap(S,t,info) if P.kind=='v3' else P.swap(S,t)
    o2=Q.swap(Sp,o1,info) if Q.kind=='v3' else Q.swap(Sp,o1)
    return o2-t

def optimise(P,Q,S,Sp,info=None):
    """concave in t: golden section from the in-range closed form guide"""
    t0,_=closed_form(P,Q,S,Sp)
    if t0<=0:
        # closed-form says no profit in-range, but marginal check passed -> tiny; search small
        x,y=P.virt(); t0=(y if S==P.t0 else x)*1e-6
    lo,hi=0.0,t0*60
    g=(math.sqrt(5)-1)/2
    a,b=lo,hi; c=b-g*(b-a); d=a+g*(b-a)
    fc=exact_profit(P,Q,S,Sp,c); fd=exact_profit(P,Q,S,Sp,d)
    for _ in range(70):
        if fc<fd: a=c; c=d; fc=fd; d=a+g*(b-a); fd=exact_profit(P,Q,S,Sp,d)
        else: b=d; d=c; fd=fc; c=b-g*(b-a); fc=exact_profit(P,Q,S,Sp,c)
    t=(a+b)/2; info2={} 
    pr=exact_profit(P,Q,S,Sp,t,info2)
    if info is not None: info.update(info2)
    return t,pr
