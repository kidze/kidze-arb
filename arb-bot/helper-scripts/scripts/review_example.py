import sys, os
sys.path.insert(0, os.path.join(os.getcwd(), "arb-bot", "research"))
import xemm2_choose as C
if __name__ == "__main__":
    for q in (0.0, 0.18, 0.25):
        for e, t, w in ((4e-4, 5e-4, 12e-4), (2e-4, 2e-4, None)):
            r = C.many(sys.argv[1], ["HL > LT free"], parts=1, edges=[e], tols=[t], warns=[w], workers=12, extra=dict(qlat=q)); print(f"order delay {0.2 + q:.2f} s, edge {e*1e4:.0f} bp, {'Bybit warning' if w else 'no warning':13s}: closed at market ${r.pnl.sum():7.2f} | at middle prices ${r.mid.sum():7.2f} | fills {r.fills.sum():5.1f} | traded ${r.usd.sum():7,.0f} | open at the end ${r.left.sum():6,.0f}", flush=True)
