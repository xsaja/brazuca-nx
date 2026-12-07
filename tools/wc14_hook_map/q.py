import sys,collections
sys.path.insert(0,'out/hooks21250'); from cg import load
F=load(); C=collections.defaultdict(list)
for a,v in F.items():
    for c in v['c']: C[c].append(a)
def show(a): v=F.get(a); return '%s n=%s calls=[%s] callers=[%s]'%(a,v and v['n'],' '.join(v['c'][:14]) if v else '',' '.join(sorted(C.get(a,[]))[:10]))
for arg in sys.argv[1:]:
    if arg.startswith('callers:'):
        for a in sorted(C.get(arg[8:],[])): print(show(a))
    else: print(show(arg))
