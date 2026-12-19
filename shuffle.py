"""crforge's BattleRandom + DeckShuffle (Apache-2.0, github.com/voonhous/crforge), for working out the app's opening deals."""
def i32(x): x&=0xffffffff; return x-(1<<32) if x>>31 else x
class BR:
    def __init__(s,x): s.x=i32(x)
    def next(s,r):
        x=s.x or -1; x=i32(x^i32(x<<13)); x=i32(x^(x>>17)); x=i32(x^i32(x<<5)); s.x=x; return (abs(x)&0xffffffff)%r
def gen(seed):
    W=[i32(seed)]
    for i in range(1,624): p=W[-1]; x=p^(p>>30); W.append(i32(x*0x6c078965+0x6c078965))
    for i in range(624):
        n=W[0 if i==623 else i+1]; f=W[i+397 if i<227 else i-227]; y=i32((W[i]&0x80000000)|(n&0x7ffffffe)); y=i32(f^(y>>1)); W[i]=i32(y^0x9908b0df) if n&1 else y
    for y in W:
        y^=y>>11; y=i32(y^i32((y<<7)&0x9d2c5680)); y=i32(y^i32((y<<15)&0xefc60000)); y^=y>>18; yield y&0x7fffffff
def order(omit,seed,n=8):
    rest=[i for i in range(n) if i not in omit]; held=sorted(omit); g=gen(seed); o=[]
    while rest and len(o)<4: o.append(rest.pop(next(g)%len(rest)))
    rest+=held
    while rest: o.append(rest.pop(next(g)%len(rest)))
    return o
if __name__=="__main__":
    OBS=[(330057378,0,1,{6},[7,1,4,0,6,2,5,3]),(330057378,1,2,set(),[6,7,0,3,2,4,5,1]),(1664445940,0,1,set(),[7,0,3,1,2,6,5,4]),(1664445940,1,2,set(),[4,2,0,3,7,6,1,5])]
    import json
    s=json.load(open("plans/v2-hog_v3-giant.json",encoding="utf-8"))["seed"]; OBS+=[(s,0,1,set(),[6,2,3,1,4,5,0,7]),(s,1,0,{4},[6,2,7,1,0,5,4,3])]
    for seed,side,lo,om,want in OBS:
        hit=[]
        for pre in range(0,12):
            r=BR(seed); d=[r.next(0x0fffffff) for _ in range(pre+1)][-1]
            hit+=[(pre,w) for w in range(-40,41) if order(om,d+w)==want]
        print(seed,"side",side,"lo",lo,"-> (draws before, word)",hit)
    # crforge's own deals
    for slug in ("v2-hog_v3-giant","v3-hog_v2-bridgespam"):
        P=json.load(open(f"plans/{slug}.json",encoding="utf-8"))
        for k,S in enumerate(P["sides"]):
            om={i for i,c in enumerate(S["cards"]) if c in (27000007,28000006)}; w=[S["cards"].index(c) for c in S["hand"]+S["queue"]]
            r=BR(P["seed"]); D=[r.next(0x0fffffff) for _ in range(12)]; print(slug,k,w,[(p,x) for p in range(12) for x in range(-3,4) if order(om,D[p]+x)==w])
