"""a small memory test from inside Windows: fills <MB> with known numbers, reads them back <rounds> times. Reads and writes only its own memory. Not a replacement for MemTest86"""
import sys,time,ctypes,numpy as np
MB,R=int(sys.argv[1]),int(sys.argv[2]); N=MB*131072//64; B=64; bad=0; t=time.time()
A=[np.empty(N*B//B,np.uint64) for _ in range(B)]
for r in range(R):
    for k,a in enumerate(A):
        s=np.uint64((r*7919+k*104729+1)*0x9E3779B97F4A7C15&(2**64-1)); a[:]=np.arange(len(a),dtype=np.uint64)*np.uint64(0xD1342543DE82EF95)+s if r%2==0 else ~(np.arange(len(a),dtype=np.uint64)*np.uint64(0xD1342543DE82EF95)+s)
    time.sleep(8)
    for k,a in enumerate(A):
        s=np.uint64((r*7919+k*104729+1)*0x9E3779B97F4A7C15&(2**64-1)); w=np.arange(len(a),dtype=np.uint64)*np.uint64(0xD1342543DE82EF95)+s
        if r%2: w=~w
        i=np.nonzero(a!=w)[0]
        for j in i[:5]: print('round %d block %d word %d: wrote %016x read %016x, bits %s'%(r,k,j,w[j],a[j],bin(int(w[j]^a[j])).count('1')),'again %016x'%a[j],'address %x'%(a.ctypes.data+int(j)*8),flush=True)
        bad+=len(i)
    print('round',r,'wrong words so far',bad,'%.0f s'%(time.time()-t),flush=True)
