# XMA contexts and their packets out of a running PC match (read only): py tools/wc14_xma_grab.py <pid> <seconds> -> out/t/xmareal.bin
import ctypes as C,struct,sys,time,numpy as np,collections
from ctypes import wintypes as W
k=C.WinDLL('kernel32',use_last_error=True);P=C.c_void_p;U=C.c_uint64
k.OpenProcess.restype=P;k.OpenProcess.argtypes=[W.DWORD,W.BOOL,W.DWORD];k.ReadProcessMemory.argtypes=[P,U,P,C.c_size_t,P]
h=k.OpenProcess(0x0410,False,int(sys.argv[1]));PH=0x200000000
def rd(a,n):
    b=C.create_string_buffer(n);g=C.c_size_t()
    return b.raw if k.ReadProcessMemory(h,a,b,n,C.byref(g)) and g.value==n else None
def ctxok(w):  # 16 big-endian words of a context
    p0,p1,o=w[5]&0x1FFFFFFF,w[6]&0x1FFFFFFF,w[7]&0x1FFFFFFF
    return bool(w[0]&0x300000) and o and 0<(w[0]>>22&31) and ((w[0]&0xFFF) or (w[1]&0xFFF)) and (p0&3)==0 and (o&0xFF)==0
t=time.time();base=None;best=(0,None)
for a in range(0,0x20000000,1<<20):
    d=rd(PH+a,(1<<20))
    if not d: continue
    w=np.frombuffer(d,'>u4').reshape(-1,16)
    p0,o=w[:,5]&0x1FFFFFFF,w[:,7]&0x1FFFFFFF
    ok=((w[:,0]&0x300000)!=0)&(o!=0)&((o&0xFF)==0)&((w[:,0]>>22&31)>0)&((w[:,0]&0xFFF)>0)&((p0&0x7FF)==0)&(p0>0x1000)&(w[:,10:16]==0).all(1)&((w[:,2]>>26)==0)
    q=np.convolve(ok,np.ones(320),'full')[319:] if ok.any() else np.zeros(1)
    if q.max()>best[0]: best=(q.max(),a+64*int(np.flatnonzero(ok)[0]))
print('contexts like XMA: %d near %x, %.1f s'%(best[0],best[1] or 0,time.time()-t))
lo=max(0,(best[1]&~0xFF)-320*64);S={}
end=time.time()+float(sys.argv[2])
while time.time()<end:
    d=rd(PH+lo,640*64)
    for i in range(640):
        w=struct.unpack_from('>16I',d,i*64)
        if not ctxok(w): continue
        for j in (0,1):
            if not w[0]>>(20+j)&1: continue
            n,p=w[j]&0xFFF,w[5+j]&0x1FFFFFFF
            if not n or n>64: continue
            b=rd(PH+p,2048*n)
            if b: S.setdefault((w[1]>>27&3,w[1]>>29&1,b),0)
    time.sleep(.1)
def frames(b):
    n=len(b)//2048;bits=''.join;out=[];hd=lambda i: struct.unpack_from('>I',b,2048*i)[0]
    val=[int.from_bytes(b[2048*i:2048*i+2048],'big') for i in range(n)]
    seen=set()
    for s in range(n):
        if s in seen: continue
        i=s;cur=None;q=(hd(i)>>11&0x7FFF)+32  # position of the first frame
        chain=[]
        while i<n and i not in seen: seen.add(i);chain.append(i);i+=(hd(i)&0xFF)+1
        # one bit string of the chain's payloads
        if q>=16384: continue
        acc=0;L=0
        for c in chain: acc=(acc<<16352)|(val[c]&((1<<16352)-1));L+=16352
        o=q-32
        while o+15<=L:
            z=(acc>>(L-o-15))&0x7FFF
            if z<16 or z==0x7FFF or o+z>L: break
            f=(acc>>(L-o-z))&((1<<z)-1);pad=o&7;tot=pad+z;by=(tot+7)//8;end_=by*8-tot
            out.append(bytes([(pad<<5)|(end_<<2)])+(f<<end_).to_bytes(by,'big'))
            o+=z
            if not f&1:  # the last frame of its packet: to the next packet's first
                r=o//16352+1
                if r>=len(chain): break
                fo=(hd(chain[r])>>11&0x7FFF)
                if fo>=16352: break
                o=r*16352+fo
    return out
f=open('out/t/xmareal.bin','wb');c=collections.Counter()
for (rate,st,b) in S:
    F=frames(b)
    if len(F)<2: continue
    c[rate,st]+=len(F);f.write(struct.pack('<4sIII',b'XGRP',(24000,32000,44100,48000)[rate],st+1,len(F)))
    for x in F: f.write(struct.pack('<I',len(x))+x)
print(len(S),'buffers; frames by (rate, stereo):',dict(c))
