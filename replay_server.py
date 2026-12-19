"""Plays a plan (plans/<slug>.json) in the FL Rec app on MuMu, both sides, and records it.
   python replay_server.py SLUG [SLUG...] [--no-record]   (app installed and open on its Home; adb reverse is set here)
Each play: same card, point and tick as in the source game. If the app's battle has drifted (card not in hand yet, or short
of elixir) the play waits up to LATE_MAX ticks, else it is skipped; everything is logged in out/<slug>/.
Paths/instances/encoder come from config.py (environment-variable overrides); see README.md."""
import argparse,json,re,socket,struct,subprocess,sys,threading,time,zlib
from pathlib import Path
H=Path(__file__).resolve().parent
sys.path.insert(0,str(H))
import config as C
sys.path.insert(0,str(C.VENDOR_MOBILE_SEMANTICS))
from native_runner.match_factory import MatchConfig
from native_runner.competitive_data import load_competitive_data
ADB=C.ADB; SER=C.MUMU_SERIAL; PK=C.PACKAGE; PORT=C.PORT
LATE_MAX=160; OMIT={27000007,28000006}   # Elixir Collector, Mirror
SUP={int(r["card_id"]):r for r in load_competitive_data("card_support")["supported_cards"]}
def adb(*a,t=60): return subprocess.run([ADB,"-s",SER,*a],capture_output=True,text=True,encoding="utf-8",errors="replace",timeout=t,cwd=str(H)).stdout
class Link:
    def __init__(s,k): s.k=k; s.r=k.makefile("rb",buffering=65536); s.behind=0
    def send(s,m):
        d=json.dumps(m,separators=(",",":")).encode(); t=0
        if len(d)>4096: d=zlib.compress(d,1); t=1
        s.k.sendall(struct.pack(">IB",len(d)+1,t)+d)
    def recv(s):
        h=s.r.read(5)
        if len(h)<5: raise ConnectionError("app disconnected")
        n,t=struct.unpack(">IB",h); p=s.r.read(n-1)
        if t==4: s.behind=p[0]<<8|p[1]; p=p[2:]
        if t==3: return None
        return json.loads(zlib.decompress(p) if t else p)
def orders(plan):
    """Side 1 keeps the eval game's deck order and account word (0). Side 0 must keep the app's login number, word 1, so its
    deck is ordered such that the game's own shuffle with that word deals the eval game's hand and queue."""
    from shuffle import BR,order
    s=plan["sides"][0]; r=BR(plan["seed"]); draw=[r.next(1),r.next(1),r.next(0x0fffffff)][2]
    if any(c in OMIT for c in s["cards"]): raise SystemExit(plan["slug"]+": side 0 has a card held out of the opening hand")
    o=order(set(),draw+1); want=[s["cards"].index(c) for c in s["hand"]+s["queue"]]; new=[None]*8
    for slot,i in zip(o,want): new[slot]=i
    return [new,list(range(8))]
def match_json(plan):
    d=[]; m=[]
    for s,o in zip(plan["sides"],orders(plan)): d.append(tuple(s["cards"][i] for i in o)); m.append(tuple(s["forms"][i] for i in o))
    S=plan["sides"]; r=MatchConfig(deck0=d[0],deck1=d[1],deck0_form_availability=m[0],deck1_form_availability=m[1],tower_troop0_id=S[0]["tower"],tower_troop1_id=S[1]["tower"],
        seed=plan["seed"],king_tower_level=11,level_cap=11,minimum_card_level=11,owner0_name=S[0]["name"],owner1_name=S[1]["name"]).to_replay_dict()
    for k in (0,1):
        cf={str(SUP[c]["name"]):f for c,f in zip(d[k],m[k]) if f}
        if cf: r["battle"][f"deck{k}"]["cf"]=cf
    r["battle"]["avatar1"].update({"accountID.hi":1,"accountID.lo":0})   # side 1 shuffles exactly as in the eval game; side 0 must keep the app login number (0,1)
    r["battle"]["hbd"]=[{"kt":11,"em":{"oe":[],"de":[]}} for _ in (0,1)]   # each player's data takes one random draw before the shuffles, as in the eval game
    return json.dumps(r,separators=(",",":"))
def solve(side,od,slots):
    """The game's shuffle (crforge DeckShuffle): cards that may not start in hand are held back for the first four draws; each
    draw removes index r_i from the rest. The r_i depend only on the seed, so one observed deal gives the deck order we want."""
    from itertools import permutations
    omit=lambda i: side["cards"][i] in OMIT
    def deal(o,r):   # o: card index by slot -> dealt slots
        rest=[s for s in range(8) if not omit(o[s])]; held=[s for s in range(8) if omit(o[s])]; out=[]
        for n in range(8):
            if n==4: rest+=held
            out.append(rest.pop(r[n]))
        return out
    rest=[s for s in range(8) if not omit(od[s])]; held=[s for s in range(8) if omit(od[s])]; r=[]
    for n,s in enumerate(slots):
        if n==4: rest+=held
        r.append(rest.index(s)); rest.remove(s)
    want=[side["cards"].index(c) for c in side["hand"]+side["queue"]]; hs=sorted(want[:4])
    for o in permutations(range(8)):
        x=[o[s] for s in deal(o,r)]
        if x==want: return list(o)
    raise RuntimeError("no deck order gives this deal")
def rate(t): return (1 if t<2400 else 2 if t<4800 else 3)/56
class Rec:   # capture.py: MuMu's own frames -> NVENC, 60 fps; its own process, so the replay loop stays on time
    def __init__(s,d): s.d=d; s.p=None; s.f=d/"raw.mp4"
    def start(s): s.p=subprocess.Popen([sys.executable,str(H/"capture.py"),str(s.f)],cwd=str(H),stdout=subprocess.PIPE,stderr=subprocess.STDOUT)
    def stop(s):
        Path(str(s.f)+".stop").write_text("x"); print("capture:",s.p.communicate(timeout=120)[0].decode(errors="replace")[:300],flush=True)
def play(L,req,plan,out,rec):
    G=req["generation"]; log=open(out/"log.jsonl","w",encoding="utf-8")
    def note(**k): log.write(json.dumps(k)+"\n"); log.flush()
    import gzip
    tr=gzip.open(out/"app_frames.jsonl.gz","wt",compresslevel=3,encoding="utf-8")
    def frame(t):
        L.send(dict(op="nextFrame",generation=G,tick=t,backlog=True)); f=L.recv()
        if f is None: tr.close(); return None
        o=f["ordinary"]; objs=(f.get("rich") or {}).get("objects") or o.get("objects") or []
        tr.write(json.dumps(dict(tick=o.get("tick",f.get("tick")),crowns=o.get("crownsRaw"),elixir=[p["elixir"] for p in o["players"]],units=[[u.get("dataGlobalId"),u["owner"],u["x"],u["y"],u["hp"],u["maxHp"],u.get("nativeObjectId"),u.get("cardId")] for u in objs]))+"\n")
        if o.get("ended"): tr.close()
        return f
    def act(**k):
        L.send(dict(op="queueAction",generation=G,observed=k["obs"],due=k["due"],hand=k["hand"],card=k.get("card",0),x=k.get("x",0),y=k.get("y",0),ability=k.get("ability",False),object=k.get("o",0),secondary=k.get("s",0)))
        return json.loads(L.recv()["receipt"])
    c=frame(0); pl=lambda c,o:next(p for p in c["ordinary"]["players"] if p["owner"]==o)
    od=orders(plan); fix=[]; deal=[]; got_slots=[]
    for k in (0,1):
        p=pl(c,k); w=plan["sides"][k]; h=sorted(p["hand"],key=lambda x:x["handIndex"]); q=sorted(p.get("cycle") or [],key=lambda x:x["cycleIndex"])
        got=([x["cardId"] for x in h],[x["cardId"] for x in q]); ok=sorted(got[0])==sorted(w["hand"]) and got[1][:len(w["queue"])]==w["queue"]; deal.append(ok)
        note(ev="deal",owner=k,ok=ok,native=got,slots=[[x["deckSlot"] for x in h],[x["deckSlot"] for x in q]],want=[w["hand"],w["queue"]])
        got_slots.append([x["deckSlot"] for x in h+q]); new=[None]*8
        for s,cid in list(zip([x["deckSlot"] for x in h],w["hand"]))+list(zip([x["deckSlot"] for x in q],w["queue"])): new[s]=w["cards"].index(cid)
        fix.append(new)
    print("opening hands as in the eval game:",deal)
    if not all(deal):
        if any(None in f for f in fix): print("cannot calibrate",fix)
        else:
            fix=[od[k] if deal[k] else solve(plan["sides"][k],od[k],got_slots[k]) for k in (0,1)]
            f=H/"deals.json"; d=json.loads(f.read_text()) if f.exists() else {}; d[plan["slug"]]=fix; f.write_text(json.dumps(d)); L.send(dict(op="error",message="redeal")); return None
    if rec: rec.start()
    todo=[[dict(p) for p in plan["plays"] if p["owner"]==k and p["kind"]=="card"] for k in (0,1)]; ab=[p for p in plan["plays"] if p["kind"]=="ability"]
    wait=[[],[]]; st=dict(cards=sum(map(len,todo)),on_time=0,late=[],skipped=[],abilities=len(ab),ab_ok=0,ab_missed=[],retried=0,max_behind=0)
    while True:
        t=c["ordinary"]["tick"] if "tick" in c["ordinary"] else c["tick"]; st["max_behind"]=max(st["max_behind"],L.behind)
        ended=c["ordinary"].get("ended")
        for k in (0,1):
            if ended: break
            p=pl(c,k); hand={x["cardId"]:x for x in p["hand"]}
            for w in list(wait[k]):
                if t<w["due"]+5: continue
                wait[k].remove(w)
                if w["card"] in hand and hand[w["card"]].get("deckSlot")==w["slot"] and not any(z is w for z in wait[k]): st["retried"]+=1; note(ev="not_played",t=t,**w); todo[k].insert(0,{x:w[x] for x in ("owner","given","tick","kind","card","name","x","y","form")})
                else:
                    late=w["due"]-w["tick"]; note(ev="played",late=late,**w)
                    if late>0: st["late"].append(late)
                    else: st["on_time"]+=1
            spent=sum(w["cost"] for w in wait[k] if w["due"]>=t)
            while todo[k] and todo[k][0]["tick"]-20<=t:
                q=todo[k][0]; due=max(q["tick"],t+2); e=hand.get(q["card"]); why=None
                if e is None or any(w["card"]==q["card"] for w in wait[k]): why="not in hand"
                elif p["elixir"]+(due-t)*rate(t)-spent<e["cost"]-0.02: why="elixir"
                if why:
                    if t-q["tick"]>LATE_MAX: st["skipped"].append([q["name"],k,q["tick"],why]); note(ev="skipped",why=why,t=t,**q); todo[k].pop(0); continue
                    break
                r=act(obs=t,due=due,hand=e["handIndex"]+(8 if k==0 else 0),card=q["card"],x=q["x"],y=q["y"])
                if not r.get("ok"): note(ev="refused",t=t,r=r,**q); 
                if not r.get("ok"):
                    if t-q["tick"]>LATE_MAX: st["skipped"].append([q["name"],k,q["tick"],"refused"]); todo[k].pop(0); continue
                    break
                todo[k].pop(0); wait[k].append(dict(q,due=r["executeTick"],cost=e["cost"],slot=e["deckSlot"],got_form=r.get("formName"))); spent+=e["cost"]
        for q in list(ab):
            if ended or q["tick"]-6>t: continue
            rows=next((r.get("abilityRuntime") or [] for r in (c.get("rich") or {}).get("players") or () if r.get("owner")==q["owner"]),[])
            hint=re.sub(r"(hero.*|_.*|[^a-z])","",(q.get("champion") or "").lower())[:7]
            rows=sorted(rows,key=lambda r:hint not in re.sub(r"[^a-z]","",str(r.get("actionDataName","")).lower())); r={}
            for row in rows:
                for key in (row.get("championEntityKeys") or [])[:1]:
                    r=act(obs=t,due=max(q["tick"],t+2),hand=-2 if q["owner"]==0 else -1,ability=True,o=key[1],s=key[2])
                if r.get("ok"): break
            if r.get("ok"): st["ab_ok"]+=1; ab.remove(q); late=r.get("executeTick",0)-q["tick"]; st.setdefault("ab_late",[]).append(late); note(ev="ability",t=t,late=late,**q)
            elif t-q["tick"]>60: st["ab_missed"].append([q.get("champion"),q["owner"],q["tick"]]); ab.remove(q); note(ev="ability_missed",t=t,rows=[(r.get("actionDataName"),r.get("buttonStateLabel")) for r in rows],**q)
        if ended: break
        n=frame(t+5)
        if n is None: print("frames ended at",t); break
        c=n
    st.update(tick=t,eval_tick=plan["end"],crowns=c["ordinary"].get("crownsRaw"),eval_crowns=plan["crowns"],left=[len(x) for x in todo],deal=deal)
    L.send(dict(op="done",result="{}")); return st
TRIM=1.0   # seconds of loading screen at the start
def finish(slug):
    (H/"mp4").mkdir(exist_ok=True)
    subprocess.run([C.FFMPEG,"-v","error","-y","-ss",str(TRIM),"-i",str(H/"out"/slug/"raw.mp4"),"-map","0:v:0","-vf","fps=60",*C.finish_encode_args(),"-pix_fmt","yuv420p","-movflags","+faststart",str(H/"mp4"/(slug+".mp4"))],check=True)
def ui(): adb("shell","uiautomator","dump","/sdcard/ui.xml"); return adb("shell","cat","/sdcard/ui.xml")
def tap_text(words,secs=30):
    for _ in range(secs):
        for m in re.finditer(r'text="([^"]*)"[^>]*bounds="\[(\d+),(\d+)\]\[(\d+),(\d+)\]"',ui()):
            if any(w.lower() in m[1].lower() for w in words):
                adb("shell","input","tap",str((int(m[2])+int(m[4]))//2),str((int(m[3])+int(m[5]))//2)); return m[1]
        time.sleep(1)
def main():
    a=argparse.ArgumentParser(); a.add_argument("slugs",nargs="+"); a.add_argument("--no-record",action="store_true"); a=a.parse_args()
    state=dict(plan=None); done=threading.Event(); box={}
    cat=dict(schema="firstlight-android-ai-catalog.v2",default="replay",handicap_tiers={},models=[dict(id="replay",model="replay",label="Replay",rating=1000,description="Eval game")])
    sv=socket.create_server(("127.0.0.1",PORT)); adb("reverse",f"tcp:{PORT}",f"tcp:{PORT}")
    def serve(k):
        try:
            L=Link(k); h=L.recv(); P=state["plan"]
            L.send(dict(ok=True,protocol=2,name="recorder",models=["replay"],catalog=cat,engine=False,replay_match=match_json(P) if P and h.get("ai_id") else ""))
            q=L.recv()
            if q and q.get("op")=="match": box["r"]=play(L,q,P,state["out"],state["rec"]); done.set(); time.sleep(1)
        except (ConnectionError,OSError): pass
        except Exception as e: import traceback; traceback.print_exc(); box["r"]={"error":repr(e)}; done.set()
        finally: k.close()
    def loop():
        while True: threading.Thread(target=serve,args=(sv.accept()[0],),daemon=True).start()
    threading.Thread(target=loop,daemon=True).start(); print("listening",flush=True)
    if not adb("shell","pidof",PK).strip():
        adb("logcat","-c"); adb("shell","monkey","-p",PK,"-c","android.intent.category.LAUNCHER","1")
        for _ in range(120):
            if "AI mode LOCAL" in adb("logcat","-d","-s","FirstlightConnection"): break
            time.sleep(2)
        else: print("app did not reach its Home"); return
        print("app ready",flush=True); time.sleep(8)
    for slug in a.slugs:
        P=json.loads((H/"plans"/(slug+".json")).read_text(encoding="utf-8"))
        for attempt in range(16):
            out=H/"out"/slug; out.mkdir(parents=True,exist_ok=True); done.clear(); box.clear()
            state.update(plan=P,out=out,rec=None if a.no_record else Rec(out))
            got=None
            for _ in range(8):   # the first tap after boot can land before the Home takes input
                if tap_text(["back to lobby"],1): time.sleep(8)
                adb("shell","input","tap","540","1495"); time.sleep(2); got=tap_text(["Replay"],3)
                if got: break
            print(slug,"picker:",got,flush=True)
            if not done.wait(420): box["r"]={"error":"timeout"}
            if state["rec"] and state["rec"].p: time.sleep(9 if box.get("r") else 0); state["rec"].stop()
            if box.get("r") is None: print("redeal: deck order set, starting again"); tap_text(["OK","lobby"],15); time.sleep(8); continue
            break
        if state["rec"] and (out/"raw.mp4").exists() and "tick" in (box["r"] or {}): finish(slug)
        (out/"summary.json").write_text(json.dumps(box["r"],indent=1)); print(slug,json.dumps(box["r"]),flush=True); time.sleep(12)
if __name__=="__main__": main()
