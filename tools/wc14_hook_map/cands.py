import sys,json,re,collections
sys.path.insert(0,'out/hooks21250'); from cg import load
F=load(); k=json.load(open('tools/xdk_2.0.5632_renut_sigs.json')); p=json.load(open('tools/xdk_2.0.6534_renut_sigs.json'))
C=collections.Counter()
for a,v in F.items():
    for c in v['c']: C[c]+=1
LO,HI=0x82428000,0x82480000
bysz=collections.defaultdict(list)
for a,v in F.items():
    if LO<=int(a,16)<HI: bysz[v['n']].append(a)
al={}
for l in open('out/hooks21250/align.txt'):
    m=re.match(r'(\S+)\s+kat=\S+ n=\S+\s+-> (\S+)',l)
    if m: al[m.group(1)]=m.group(2)
for l in open('out/hooks21250/rest.txt'):
    f=l.split()
    if len(f)<6 or f[2]!='on': continue
    n=f[4]; ks=k.get(n,{}).get('instructions'); ps=p.get(n,{}).get('instructions')
    c=sorted(set(bysz.get(ks,[]))|set(bysz.get(ps,[]))) if ks or ps else []
    print('%-44s kat=%-4s ps=%-4s align=%s lead=%s exact[%d]=%s'%(n,ks,ps,al.get(n,'?'),f[5],len(c),' '.join('%s(%d)'%(a,C[a]) for a in c[:8])))
