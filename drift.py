"""drift.py SLUG... : the app's battle (out/<slug>/app_frames.jsonl.gz) against the eval game (truth/<slug>.json.gz), tick by tick.
   A unit matches when the other engine has one of the same side and same max hp within 1.5 tiles at the same tick (best assignment)."""
import gzip,json,sys
import numpy as np
from scipy.optimize import linear_sum_assignment
TW=[(0,9000,3000),(0,3500,6500),(0,14500,6500),(1,9000,29000),(1,3500,25500),(1,14500,25500)]; TN=["v-king","v-left","v-right","^king","^left","^right"]
def load_app(s):
    r={}
    for l in gzip.open(f"out/{s}/app_frames.jsonl.gz","rt"): f=json.loads(l); r[f["tick"]]=f
    return r
def towers(units,app):
    o=[0]*6
    for u in units:
        k=(u[1],u[2],u[3])
        if k in TW and (app or u[6]==2) and u[4]: o[TW.index(k)]=u[4]
    return o
def troops(units,app):
    if app: return [(u[1],u[2],u[3],u[4],u[5],u[7]) for u in units if u[5] and u[4] and (u[1],u[2],u[3]) not in TW]
    return [(u[1],u[2],u[3],u[4],u[5],u[0]) for u in units if u[6]==1 and u[4]>0]
def run(s,shift=0,verbose=True):
    A=load_app(s); T={int(k):v for k,v in json.load(gzip.open(f"truth/{s}.json.gz","rt")).items()}
    rows=[]; first=None
    for t in sorted(T):
        if t+shift not in A: continue
        a,b=A[t+shift],T[t]; ta,tb=towers(a["units"],1),towers(b["units"],0); ua,ub=troops(a["units"],1),troops(b["units"],0)
        m=0; d=[]; hp=[]
        if ua and ub:
            X=np.array([[x[1],x[2]] for x in ua],float); Y=np.array([[x[1],x[2]] for x in ub],float)
            D=np.hypot(*(X[:,None]-Y[None]).transpose(2,0,1)); bad=np.array([[x[0]!=y[0] or abs(x[4]-y[4])>2 for y in ub] for x in ua]); D=D+bad*1e6
            for i,j in zip(*linear_sum_assignment(D)):
                if D[i,j]<1500: m+=1; d.append(D[i,j]); hp.append(abs(ua[i][3]-ub[j][3])/ub[j][4])
        rows.append((t,ta,tb,len(ua),len(ub),m,d,hp,a["elixir"],b["elixir"]))
        if first is None and (ta!=tb or len(ua)!=len(ub) or m<len(ub) or (d and max(d)>50) or (hp and max(hp)>0.01)): first=(t,ta,tb,[x for x in ua],[y for y in ub])
    tot=sum(max(r[3],r[4]) for r in rows); mat=sum(r[5] for r in rows); dd=np.concatenate([r[6] for r in rows if r[6]] or [[0]]); hh=np.concatenate([r[7] for r in rows if r[7]] or [[0]])
    maxhp=[4824,3052,3052]*2; te=np.array([[abs(x-y)/m for x,y,m in zip(r[1],r[2],maxhp)] for r in rows])
    res=dict(slug=s,frames=len(rows),units_matched=round(mat/max(tot,1),4),exact_place=round(float((dd<=50).mean()),4),dist_median=float(np.median(dd)),dist_p95=float(np.percentile(dd,95)),same_hp=round(float((hh<=.01).mean()),4),tower_err_mean=round(float(te.mean()),4),tower_err_max=round(float(te.max()),4),app_end=max(A),eval_end=max(T),app_crowns=A[max(A)]["crowns"],eval_crowns=T[max(T)]["crowns"],first_diff=first and first[0])
    if verbose:
        print(json.dumps(res)); last=None
        for r in rows:
            if r[0]%300==0 or r is rows[-1]: print(r[0],"app",r[1],"eval",r[2],"units",r[3],r[4],"matched",r[5])
        if first: print("FIRST DIFF",first[0],"\n app ",sorted(first[3]),first[1],"\n eval",sorted(first[4]),first[2])
    return res,rows
if __name__=="__main__":
    for s in sys.argv[1:]: run(s)
