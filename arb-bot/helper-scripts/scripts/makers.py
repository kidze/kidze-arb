"""Who was hit in the big market orders recorded so far, at which distance, and what do those public accounts look like? Read-only public data."""
import json, sys, time, urllib.request
from collections import defaultdict
def ask(b):
    for k in range(4):
        try: return json.load(urllib.request.urlopen(urllib.request.Request("https://api.hyperliquid.xyz/info", json.dumps(b).encode(), {"Content-Type": "application/json"}), timeout=20))
        except Exception as e: err = e; time.sleep(3 + 4 * k)
    return None
ev = [json.loads(x) for x in open(sys.argv[1])]; A = defaultdict(lambda: [0, 0.0, 0.0, 0.0]); same = 0
for e in ev:
    p0 = e["before"] or e["makers"][0][1]; same += any(m[0] in e["taker"] for m in e["makers"])
    for a, p, u in e["makers"]: d = abs(p / p0 - 1); z = A[a]; z[0] += 1; z[1] += u; z[2] = max(z[2], d); z[3] += u if d >= 0.007 else 0
    print(time.strftime("%H:%M:%S", time.localtime(e["t"] / 1000)), e["coin"], "sell" if e["side"] == "A" else "buy", f"${e['usd']:,} ran {e['far']:.2%}", f"{len(e['makers'])} trades, {len({m[0] for m in e['makers']})} accounts hit", "| sender:", e["taker"][0][:10])
print("market orders", len(ev), "| accounts hit", len(A), "| sender also on the other side:", same)
for a, (n, u, d, deep) in sorted(A.items(), key=lambda x: -x[1][3])[:14]:
    c = ask(dict(type="clearinghouseState", user=a)); pf = dict(ask(dict(type="portfolio", user=a)) or []); o = ask(dict(type="openOrders", user=a)) or []; time.sleep(1.5)
    val = float(c["marginSummary"]["accountValue"]) if c else float("nan"); g = lambda k: (float(pf[k]["pnlHistory"][-1][1]) - float(pf[k]["pnlHistory"][0][1]), float(pf[k]["vlm"])) if pf.get(k) and pf[k]["pnlHistory"] else (float("nan"), 0)
    print(f"{a[:10]} hit {n:3d} times, ${u:8,.0f}, deepest {d:.2%} | account ${val:12,.0f}, open orders {len(o):4d} on {len({x['coin'] for x in o}):3d} coins | result: week ${g('perpWeek')[0]:+11,.0f} month ${g('perpMonth')[0]:+12,.0f} all time ${g('perpAllTime')[0]:+13,.0f} | volume a month ${g('perpMonth')[1] / 1e6:8,.1f}M")
