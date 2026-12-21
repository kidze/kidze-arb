import sys, os, time
sys.path.insert(0, os.path.join(os.getcwd(), "arb-bot", "research"))
import xemm2_choose as C
if __name__ == "__main__":
    for n in ("AS > BY", "HL > BY"):
        t = time.time(); g = C.one(sys.argv[1], n, workers=12); p = g.pivot_table(index=["edge", "tol"], columns="part", values="net"); print(n, "seconds", round(time.time() - t, 1), "| positive in both halves", int((p > 0).all(axis=1).sum()), "of", len(p)); print(g.groupby("part")[["fills", "usd", "moves"]].max().round(0).to_string())
