"""Run the settings grid on 2025 only. 2026 can be read only by final.py with a frozen setting."""
import itertools, json, os, sys, time
from concurrent.futures import ProcessPoolExecutor
import numpy as np, pandas as pd
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import sim
D = sim.DATA
DEV0, DEV1 = (int(pd.Timestamp(x).timestamp() * 1000) for x in ("2025-01-01", "2026-01-01"))
P = None


def load(dev_only=True):
    z = np.load(D / "panel.npz", allow_pickle=False); p = {k: z[k] for k in z.files}
    if dev_only:
        n = int(np.searchsorted(p["T"], DEV1, "right"))
        for k in ("T", "C", "H", "L", "F", "VOL", "LIQ"): p[k] = p[k][:n]          # 2026 is not even in memory
    p["MG"] = {90: sim.past_gaps(p["C"], 90)}
    return p


def init():
    global P; P = load()
    if os.name == "nt":
        import ctypes; ctypes.windll.kernel32.SetPriorityClass(ctypes.windll.kernel32.GetCurrentProcess(), 0x4000)    # below normal


def job(c):
    coef = {int(k): v for k, v in json.load(open(D / "cost.json")).items()}
    r = sim.run(P, sim.Cfg(**c), coef); return {**c, **sim.stats(r)}


def grid(**axes):
    ks = list(axes); cs = [dict(zip(ks, v)) for v in itertools.product(*axes.values())]
    with ProcessPoolExecutor(int(os.environ.get("ARB_WORKERS", 6)), initializer=init) as ex: return pd.DataFrame(list(ex.map(job, cs, chunksize=2)))


AXES = dict(look=[6, 12, 18], enter=[0.2, 0.4], exit=[0.0], hold=[3.0, 5.0], k=[4, 6, 8], lev=[1.0, 1.5, 2.0], trim=[1.25, 1.5, 9e9], im=[0.25, 0.4, 0.5])      # the final grid of SPEC.md
SHOW = ["venues", "look", "enter", "exit", "hold", "k", "lev", "trim", "im", "delta", "cagr", "dd", "calmar", "sharpe", "trades", "win", "days", "fund", "gap", "fees", "slip", "liq", "trims", "slots", "gross"]

def choose(g, axes):
    """The rule of SPEC.md: never liquidated together with all one-step neighbours, then the best neighbourhood median."""
    axes = {k: sorted(v) for k, v in axes.items()}; ks = list(axes); key = lambda r: (r["venues"],) + tuple(axes[k].index(r[k]) for k in ks)
    rec = {key(r): r for r in g.to_dict("records")}; out = []
    for q, r in rec.items():
        near = [rec[n] for i in range(len(ks)) for d in (-1, 1) if (n := q[:i + 1] + (q[i + 1] + d,) + q[i + 2:]) in rec]
        if r["liq"] == 0 and all(n["liq"] == 0 for n in near):
            out.append({**r, "near_median": float(np.median([r["cagr"]] + [n["cagr"] for n in near])), "near_worst": min([r["cagr"]] + [n["cagr"] for n in near]), "near_n": len(near)})
    return pd.DataFrame(out).sort_values("near_median", ascending=False) if out else pd.DataFrame()


if __name__ == "__main__":
    # usage: grid.py "[(2,3,4),(2,4)]" "dict(k=[4])" [split column ...]
    t = time.time(); venues = eval(sys.argv[1]) if len(sys.argv) > 1 else [(0, 1, 2, 3, 4)]
    axes = {**AXES, **(eval(sys.argv[2]) if len(sys.argv) > 2 else {})}; g = grid(venues=venues, **axes); g["delta"] = g.get("delta", 0.6); best = choose(g, axes)
    g.to_parquet(D / f"grid_{len(venues)}_{int(t)}.parquet"); pd.set_option("display.width", 280)
    name = lambda v: "+".join(sim.VEN[i] for i in v)
    for v, h in g.groupby("venues"):
        z = h[h.liq == 0]
        print(name(v), "| settings", len(h), "| profitable", int((h.cagr > 0).sum()), "| %/yr worst/median/best", *(round(x, 1) for x in (h.cagr.min(), h.cagr.median(), h.cagr.max())), "| worst drop median/worst", round(h.dd.median(), 1), round(h.dd.min(), 1),
              "| never liquidated", len(z), "of", len(h), "-> their %/yr median/best", *((round(z.cagr.median(), 1), round(z.cagr.max(), 1)) if len(z) else ("-", "-")))
    for col in sys.argv[3:]:
        for (v, m), h in g.groupby(["venues", col]):
            z = h[h.liq == 0]; print(f"    {name(v)} {col}={m if not isinstance(m, float) or m < 9 else 'none'} | %/yr median {h.cagr.median():.1f} | worst drop median {h.dd.median():.1f} worst {h.dd.min():.1f} | liquidated in {int((h.liq > 0).sum())} of {len(h)} | never liquidated: median {z.cagr.median():.1f} best {z.cagr.max():.1f}")
    print(len(g), "settings in", round(time.time() - t), "s")
    SHOW = [c for c in SHOW if c in g] + [c for c in axes if c not in SHOW]
    print("highest results among the never liquidated (not how the setting is chosen):"); print(g[g.liq == 0].sort_values("cagr", ascending=False)[SHOW].round(2).head(6).to_string())
    print("\nCHOSEN BY THE RULE IN SPEC.md, per venue set (safe together with all neighbours):", len(best), "candidates")
    if len(best): print(best.groupby("venues", sort=False).head(3)[["near_median", "near_worst", "near_n"] + SHOW].round(2).to_string())
