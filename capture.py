"""MuMu's own capture library (external_renderer_ipc.dll) -> ffmpeg NVENC, constant 60 fps at the instance's full resolution.
   As a program: capture.py OUT.mp4 [seconds]   (stop early: create OUT.mp4.stop)"""
import ctypes as C,json,subprocess,sys,threading,time
from pathlib import Path
import config as CFG
ROOT=str(CFG.MUMU_ROOT); DLL=str(CFG.MUMU_RENDERER_DLL); FPS=60
class Cap:
    def __init__(s,vm=None):
        vm=CFG.MUMU_INSTANCE if vm is None else vm
        s.d=C.CDLL(DLL); s.d.nemu_connect.argtypes=[C.c_wchar_p,C.c_int]; s.d.nemu_connect.restype=C.c_int
        s.d.nemu_capture_display.argtypes=[C.c_int,C.c_uint,C.c_int,C.POINTER(C.c_int),C.POINTER(C.c_int),C.c_void_p]; s.d.nemu_disconnect.argtypes=[C.c_int]
        s.h=s.d.nemu_connect(ROOT,vm); 
        if not s.h: raise RuntimeError("cannot connect to MuMu's renderer")
        w,h=C.c_int(),C.c_int(); r=s.d.nemu_capture_display(s.h,0,0,C.byref(w),C.byref(h),None); s.w,s.H=w.value,h.value; s.n=s.w*s.H*4
        if not s.n: raise RuntimeError(f"no picture size ({r})")
    def grab(s,buf):
        w,h=C.c_int(s.w),C.c_int(s.H); return s.d.nemu_capture_display(s.h,0,s.n,C.byref(w),C.byref(h),buf)
    def close(s): s.d.nemu_disconnect(s.h)
def record(out,stop,vm=None,limit=900):
    c=Cap(vm); ff=subprocess.Popen([CFG.FFMPEG,"-v","error","-y","-f","rawvideo","-pix_fmt","rgba","-s",f"{c.w}x{c.H}","-r",str(FPS),"-i","-","-vf","vflip,format=yuv420p",*CFG.capture_encode_args(),"-movflags","+faststart",str(out)],stdin=subprocess.PIPE)
    # three buffers: grabbing never waits for the pipe
    import queue
    bufs=[(C.c_ubyte*c.n)() for _ in range(6)]; free=queue.Queue(); full=queue.Queue(); [free.put(b) for b in bufs]
    def writer():
        while True:
            x=full.get()
            if x is None: return
            b,k=x; m=memoryview(b).cast("B")
            for _ in range(k): ff.stdin.write(m)
            free.put(b)
    th=threading.Thread(target=writer); th.start(); t0=time.perf_counter(); n=0; st=dict(frames=0,grabs=0,new=0,late=0); last=None
    held=None   # newest picture not yet written; poll ~2x the refresh rate so no drawn frame is missed
    S=range(c.w*4*150,c.n,c.w*4*23)
    while not stop() and time.perf_counter()-t0<limit:
        b=free.get(); st["err"]=c.grab(C.addressof(b)); st["grabs"]+=1; m=memoryview(b).cast("B")
        sig=hash(b"".join(m[i:i+c.w*4] for i in S)); now=time.perf_counter()-t0
        if held is None: held=b; last=sig; st["new"]+=1; continue
        if sig==last: free.put(b)
        else:
            lead=n-now*FPS        # +-2 frames of slack (33 ms): a frame that comes a little early or late is kept, not dropped and then repeated
            if lead>2: free.put(held); st["dropped"]=st.get("dropped",0)+1
            else:
                k=1 if lead>-2 else int(-lead); full.put((held,k)); n+=k
                if k>1: st["late"]+=k-1
            held=b; last=sig; st["new"]+=1; st["pend"]=1
        time.sleep(0.003)
    full.put((held,max(1,int((time.perf_counter()-t0)*FPS)-n))); n+=1
    full.put(None); th.join()
    ff.stdin.close(); ff.wait(); st.update(frames=n,seconds=round(time.perf_counter()-t0,1)); st["new_fps"]=round(st["new"]/st["seconds"],1); c.close(); return st
if __name__=="__main__":
    ctypes_timer=C.windll.winmm.timeBeginPeriod(1); o=Path(sys.argv[1]); f=Path(str(o)+".stop"); f.unlink(missing_ok=True)
    print(json.dumps(record(o,f.exists,limit=float(sys.argv[2]) if len(sys.argv)>2 else 900)),flush=True); f.unlink(missing_ok=True)
