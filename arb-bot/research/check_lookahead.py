"""Rebuild every input with the raw data cut at past moments. Any value before the cut that changes was reading the future."""
import json, os, sys
import numpy as np, pandas as pd
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import panel, sim
full = panel.build(); coef = {int(k): v for k, v in json.load(open(sim.DATA / "cost.json")).items()}; bad = 0
for cut in ("2025-04-10 08:00", "2025-10-11 00:00", "2025-12-20 16:00"):
    e = int(pd.Timestamp(cut).timestamp() * 1000); c = panel.build(end=e); n = len(c["T"]); ia = {x: i for i, x in enumerate(full["coins"])}
    same = [(i, ia[x], j) for i, x in enumerate(c["coins"]) if x in ia for j in range(len(panel.VEN)) if np.isfinite(c["C"][:, i, j]).any() and np.isfinite(full["C"][:, ia[x], j]).any()]
    # the unit a coin is quoted in (1 or 1000 coins) may differ between the builds. Allowed only as ONE power of ten for the whole coin.
    unit = {}
    for i, f, j in same:
        r = full["C"][:n, f, j] / c["C"][:, i, j]; r = r[np.isfinite(r)]
        if len(r): unit.setdefault(i, set()).add((round(float(np.log10(r.min())), 9), round(float(np.log10(r.max())), 9)))
    for i, z in unit.items():
        lo, hi = next(iter(z)); flat = len(z) == 1 and lo == hi and abs(lo - round(lo)) < 1e-9
        if flat and lo:
            print("   unit only:", c["coins"][i], "x 10 ^", int(round(lo)), "on every venue and bar")
            for k in ("C", "H", "L"): c[k][:, i] *= 10.0 ** round(lo)
    for k in ("C", "H", "L", "F", "LIQ"):
        d = [(c["coins"][i], panel.VEN[j]) for i, f, j in same if not np.allclose(c[k][:, i, j], full[k][:n, f, j], rtol=1e-9, atol=1e-15, equal_nan=True)]
        bad += len(d); print(cut, k, "series compared", len(same), "changed", len(d), d[:4])
    # the same account run on the cut data and on the full data must be identical up to the cut
    keep = np.array([x in set(c["coins"]) for x in full["coins"]]); order = [ia[x] for x in c["coins"]]
    g = {k: full[k][:, order] for k in ("C", "H", "L", "F", "LIQ")} | {"T": full["T"], "coins": c["coins"]}
    for i, x in enumerate(c["coins"]):
        for j in range(len(panel.VEN)):                                  # a venue dropped in only one of the two builds is left out of both
            if np.isfinite(c["C"][:, i, j]).any() != np.isfinite(g["C"][:n, i, j]).any():
                for k in ("C", "H", "L", "F"): g[k][:, i, j] = np.nan; c[k][:, i, j] = np.nan
                g["LIQ"][:, i, j] = 0; c["LIQ"][:, i, j] = 0; print("   only in one build:", x, panel.VEN[j])
    cf = sim.Cfg(look=6, enter=0.4, exit=0.0, hold=3.0, k=12, stop=0.4)
    if len(sys.argv) > 1: z = json.load(open(sys.argv[1]))["cfg"]; cf = sim.Cfg(**{**z, "venues": tuple(z["venues"])})      # the frozen setting
    a, b = sim.run(c, cf, coef)["eq"][:-1], sim.run(g, cf, coef)["eq"][:n - 1]; ok = np.allclose(a, b, rtol=1e-10); bad += not ok; print(cut, "account identical up to the cut:", ok)
print("LOOK-AHEAD CHECK", "PASS" if not bad else f"FAIL ({bad})"); sys.exit(bad > 0)
