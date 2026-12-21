from lib import *
from concurrent.futures import ProcessPoolExecutor
SIZE="size = cfg.lev * E / cfg.k; free"
LIQW="w[a] += q[\"worst_a\"] if path == \"down\" else q[\"best_a\"]; w[b] += q[\"best_b\"] if path == \"down\" else q[\"worst_b\"]"
SLP="s = slip_bps(usd, LIQ[t, i, j] if LIQ[t, i, j] > 0 else 2e5, coef[j]) * cfg.cost / 1e4 * usd"
RT="cfg.cost / 1e4 * (slip_bps(usd, LIQ[t, :, a]"
CL='pa=L[t, q["i"], q["a"]] if q["a"] in bad else None, pb=H[t, q["i"], q["b"]] if q["b"] in bad else None)'
V={
"base":([],{}),
"E_incl_transit":([("        E = cash.sum()\n        if E <= 0","        E = cash.sum() + sum(x for _, x in pend)\n        if E <= 0")],{}),
"liqclose_by_path":([(CL,'pa=L[t, q["i"], q["a"]] if (q["a"], "down") in hit else None, pb=H[t, q["i"], q["b"]] if (q["b"], "up") in hit else None)')],{}),
"liqtest_no_offset":([(LIQW,'w[a] += q["worst_a"] if path == "down" else 0.0; w[b] += 0.0 if path == "down" else q["worst_b"]')],{}),
"liqtest_mixed_all_worst":([(LIQW,'w[a] += q["worst_a"]; w[b] += q["worst_b"]')],{}),
"need_at_worst_price":([('need[a] += cfg.mm * q["n"] * q["ma"]; need[b] += cfg.mm * q["n"] * q["mb"]','need[a] += cfg.mm * (q["n"] * q["ma"] + (q["worst_a"] if path == "down" else q["best_a"])); need[b] += cfg.mm * (q["n"] * q["mb"] - (q["best_b"] if path == "down" else q["worst_b"]))')],{}),
"mm_2pct":([],dict(mm=.02)),
"slip_min1000":([("np.maximum(usd, 250.0)","np.maximum(usd, 1000.0)")],{}),
"ban_after_liq":([("                    close(q, t, \"liquidated\"","                    banned[q[\"i\"]] = t + cfg.cool\n                    close(q, t, \"liquidated\"")],{}),
"slip2":([],dict(cost=2.)),
"slip2_filter_unaware":([(RT,"1.0 / 1e4 * (slip_bps(usd, LIQ[t, :, a]")],dict(cost=2.)),
"late1":([],dict(late=1)),
"late1_trim_late":([('if q["n"] * max(q["ma"], q["mb"]) > cfg.trim * q["usd"]:','if q["n"] * max(q["ma"], q["mb"]) > cfg.trim * q["usd"] and not q.get("tl"): q["tl"] = 1\n                elif q.get("tl") and q["n"] * max(q["ma"], q["mb"]) > q["usd"]:\n                    q["tl"] = 0')],dict(late=1)),
"maxspread_off":([],dict(maxspread=1e9)),
"maxfrac_x5":([],dict(maxfrac=.01)),
"floor_1m":([],dict(floor=1e6)),
"delta_off":([],dict(delta=9.)),
"pastgap_off":([],dict(pastgap=9.)),
"im_off":([],dict(im=0.)),
"mult1":([],dict(mult=1.)),
"mult3":([],dict(mult=3.)),
"hold7":([],dict(hold=7.)),
}
P=None; M={}
def init():
    global P; P=grid.load(); import ctypes; ctypes.windll.kernel32.SetPriorityClass(ctypes.windll.kernel32.GetCurrentProcess(),0x4000)
def job(a):
    v,c=a
    if v not in M: M[v]=variant(*V[v][0])
    m=M[v]; r=m.run(P,m.Cfg(**{**c,**V[v][1]}),coef); tr=r["trades"]
    return {"variant":v,**c,**m.stats(r),"reliq":0}
W_="up = np.zeros(nv)\n            for q in pos: up[q[\"a\"]] += q[\"n\"] * (q[\"ma\"] - q[\"p0\"]); up[q[\"b\"]] -= q[\"n\"] * (q[\"mb\"] - q[\"p1\"])\n            out = np.where(mv < 0, -np.minimum(-mv, np.maximum(cash - np.maximum(up, 0.0), 0.0)), 0.0); cash += out"
V["withdraw_realised_only"]=([("out = np.where(mv < 0, mv, 0.0); cash += out",W_)],{})
V["liqtest_offset_at_close"]=([('q["_m"] = (g1 + f1','q["best_a"], q["best_b"] = min(q["best_a"], max(g1, 0.0)), min(q["best_b"], max(g2, 0.0)); q["_m"] = (g1 + f1')],{})
for _s in (.2,.3,.5): V[f"stop_{_s}"]=([],dict(stop=_s))

ITA="        for q in pos:\n            i, a, b = q[\"i\"], q[\"a\"], q[\"b\"]\n            pa, pb = C[t, i, a], C[t, i, b]\n"
ITB="""        for q in pos:
            i, a, b = q["i"], q["a"], q["b"]
            while cfg.trim < 9:
                x = cfg.trim * q["usd"] / q["n"]
                if not (H[t, i, a] >= x and H[t, i, b] >= x and x > max(q["ma"], q["mb"])): break
                z = q["n"] - q["usd"] / x; ga, gb = z * (x - q["ma"]), -z * (x - q["mb"]); ca, cb = fill_cost(i, a, z * x, t) + XS * z * x, fill_cost(i, b, z * x, t) + XS * z * x
                cash[a] += ga - ca; cash[b] += gb - cb; parts[1] += ga + gb; parts[3] -= 2 * XS * z * x; q["gap"] += ga + gb; q["pnl"] += ga + gb - ca - cb; q["n"] -= z; trims += 1
            pa, pb = C[t, i, a], C[t, i, b]
"""
for _x in (0.0,0.01): V[f"trim_inside_bar_extra{_x}"]=([(ITA,ITB),("YR = 6 * 365.0 ",f"XS = {_x}\nYR = 6 * 365.0 ")],{})
if __name__=="__main__":
    names=sys.argv[1].split(",") if len(sys.argv)>1 and sys.argv[1]!="all" else list(V)
    ax={"old":AX_OLD,"new":AX_NEW}[sys.argv[3]]; ks=list(ax); cs=[{"venues":(2,3,4),**dict(zip(ks,x))} for x in itertools.product(*ax.values())]
    if len(sys.argv)>4: cs=[{**c,"venues":(2,3,4)} for c in json.load(open(sys.argv[4]))]
    t=time.time()
    with ProcessPoolExecutor(3,initializer=init) as ex: g=pd.DataFrame(list(ex.map(job,[(v,c) for v in names for c in cs],chunksize=24)))
    g.to_parquet(sys.argv[2]); print(len(g),round(time.time()-t),"s")
