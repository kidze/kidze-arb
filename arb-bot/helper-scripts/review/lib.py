import sys, json, types, time, os, pathlib, itertools
W=pathlib.Path(r"<repo>\arb-bot\research")
sys.dont_write_bytecode=True
sys.path.insert(0,str(W))
import numpy as np, pandas as pd
import sim, grid
SRC=(W/"sim.py").read_text(encoding="utf-8")
coef={int(k):v for k,v in json.load(open(sim.DATA/"cost.json")).items()}
def variant(*patches):
    s=SRC
    for a,b in patches:
        assert s.count(a)==1,(s.count(a),a); s=s.replace(a,b)
    m=types.ModuleType("simv"+str(abs(hash(s)))); sys.modules[m.__name__]=m; exec(compile(s,"simv","exec"),m.__dict__); return m
AX_OLD=dict(look=[6,18],enter=[.2,.4,.8],exit=[0.,.1],hold=[3.],k=[8,16],lev=[.6,1.],trim=[1.25,1.5,2.,9e9])
AX_NEW=dict(look=[6,12,18],enter=[.2,.4],exit=[0.],hold=[3.,5.],k=[4,6,8],lev=[1.,1.5,2.],trim=[1.25,1.5,9e9],im=[.25,.4,.5])
