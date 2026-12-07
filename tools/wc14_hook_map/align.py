import sys,json,re,collections
sys.path.insert(0,'out/hooks21250'); from cg import load
F=load()
k=json.load(open('tools/xdk_2.0.5632_renut_sigs.json')); p=json.load(open('tools/xdk_2.0.6534_renut_sigs.json'))
LO,HI=0x82428000,0x82480000
ours=sorted(a for a in F if LO<=int(a,16)<HI); idx={a:i for i,a in enumerate(ours)}
ref=sorted(k, key=lambda n:int(k[n]['address'],16))
size={n:k[n]['instructions'] for n in k}
anch={}
for l in open('out/hooks21250/state_map.tsv'):
    f,ln,old,new,name,ev=l.rstrip('\n').split('\t'); anch[name]=new
try:
    for l in open('out/hooks21250/manual.tsv'):
        if l.strip() and not l.startswith('#'): n,a=l.split()[:2]; anch[n]=a
except FileNotFoundError: pass
# keep anchors that are increasing in ours along ref order (LIS)
import bisect
seq=[(i,n) for i,n in enumerate(ref) if n in anch and anch[n] in idx]
vals=[idx[anch[n]] for i,n in seq]
# LIS with reconstruction
tails=[];tidx=[];prev=[-1]*len(vals)
for j,v in enumerate(vals):
    q=bisect.bisect_left(tails,v)
    if q==len(tails): tails.append(v); tidx.append(j)
    else: tails[q]=v; tidx[q]=j
    prev[j]=tidx[q-1] if q>0 else -1
keep=[];j=tidx[-1] if tidx else -1
while j>=0: keep.append(seq[j]); j=prev[j]
keep=keep[::-1]
print('anchors',len(seq),'in order',len(keep),file=sys.stderr)
def nw(R,O):
    # R: ref names, O: our addrs. score exact size 3, within 15% 1, else no match. gaps 0.
    n,m=len(R),len(O); S=[[0]*(m+1) for _ in range(n+1)]; B=[[0]*(m+1) for _ in range(n+1)]
    for i in range(1,n+1):
        for j in range(1,m+1):
            a=size[R[i-1]]; b=F[O[j-1]]['n']
            s=3 if a==b else (1 if abs(a-b)<=0.15*max(a,b) and a>8 else -99)
            best=(S[i-1][j],1);
            if S[i][j-1]>best[0]: best=(S[i][j-1],2)
            if S[i-1][j-1]+s>best[0]: best=(S[i-1][j-1]+s,3)
            S[i][j],B[i][j]=best
    i,j=n,m;out={}
    while i>0 and j>0:
        if B[i][j]==3: out[R[i-1]]=(O[j-1],size[R[i-1]]==F[O[j-1]]['n']); i-=1;j-=1
        elif B[i][j]==1: i-=1
        else: j-=1
    return out
res={}
bounds=[(-1,-1)]+[(i,idx[anch[n]]) for i,n in keep]+[(len(ref),len(ours))]
for (ri,oi),(rj,oj) in zip(bounds,bounds[1:]):
    R=[n for n in ref[ri+1:rj] if n not in anch]; O=ours[oi+1:oj]
    if R and O and len(R)*len(O)<4_000_000: res.update(nw(R,O))
for n in ref:
    if n in anch: continue
    a,ex=res.get(n,('-',False))
    print('%-50s kat=%s n=%-4s -> %s %s'%(n,k[n]['address'],size[n],a,'EXACT' if ex else ('near(n=%s)'%F[a]['n'] if a!='-' else '')))
