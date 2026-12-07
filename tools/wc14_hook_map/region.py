import sys,collections
sys.path.insert(0,'out/hooks21250'); from cg import load
G=load(); C=collections.defaultdict(list)
for a,v in G.items():
    for c in v['c']: C[c].append(a)
known={}
for l in open('out/hooks21250/manual.tsv'):
    if l.strip() and not l.startswith('#'): n,a=l.split('\t')[:2]; known[a]=n
for l in open('out/hooks21250/state_map.tsv'):
    p=l.split('\t'); known[p[3]]=p[4]
lo,hi=int(sys.argv[1],16),int(sys.argv[2],16)
for a in sorted(G):
    if lo<=int(a,16)<hi:
        v=G[a]; print('%s n=%-4d c=%-3d %-34s calls=%s'%(a,v['n'],len(C[a]),known.get(a,'')[:34],' '.join(v['c'][:6])))
