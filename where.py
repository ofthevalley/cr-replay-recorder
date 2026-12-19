import sys,drift,json
s=sys.argv[1]; lo,hi=int(sys.argv[2]),int(sys.argv[3])
A=drift.load_app(s); import gzip; T={int(k):v for k,v in json.load(gzip.open(f"truth/{s}.json.gz","rt")).items()}
for t in range(lo,hi,5):
    if t in A and t in T: print(t,"APP",sorted(drift.troops(A[t]["units"],1)),"\n    EVAL",sorted(drift.troops(T[t]["units"],0)))
