import json,re,sys
k=json.load(open('tools/xdk_2.0.5632_renut_sigs.json')); p=json.load(open('tools/xdk_2.0.6534_renut_sigs.json'))
leads={}
for t,f in (('k','out/hooks21250/find_5632_full.txt'),('p','out/hooks21250/find_6534_full.txt')):
    for l in open(f):
        m=re.match(r'(\S+)\s+([0-9A-F]{8})\s+\(a lead',l)
        if m: leads.setdefault(m.group(1),{})[t]=m.group(2)
names=sorted(set(k)|set(p), key=lambda n:int(k[n]['address'],16) if n in k else 0)
conf=0; rows=[]
for n in names:
    L=leads.get(n,{}); a=set(L.values())
    if len(a)>1: conf+=1
    rows.append((n,k.get(n,{}).get('address','-'),p.get(n,{}).get('address','-'),k.get(n,{}).get('instructions',p.get(n,{}).get('instructions')),'/'.join(sorted(a)) or '-'))
# monotonicity in Katamari order
prev=0;inv=0
for r in rows:
    if r[4]!='-' and '/' not in r[4] and r[1]!='-':
        v=int(r[4],16)
        if v<prev: inv+=1
        prev=max(prev,v)
print('names',len(names),'with lead',sum(1 for r in rows if r[4]!='-'),'conflicting',conf,'order inversions',inv)
with open('out/hooks21250/leads.tsv','w') as o:
    for r in rows: o.write('\t'.join(map(str,r))+'\n')
import bisect
def lis(seq):
    t=[]
    for v in seq:
        i=bisect.bisect_left(t,v)
        if i==len(t): t.append(v)
        else: t[i]=v
    return len(t)
for col,name in ((1,'katamari'),(2,'pokersmash')):
    s=[(int(r[col],16),int(r[4],16)) for r in rows if r[4]!='-' and '/' not in r[4] and r[col]!='-']
    s.sort(); print(name,'pairs',len(s),'LIS',lis([b for a,b in s]))
print('k leads',sum(1 for v in leads.values() if 'k' in v),'p leads',sum(1 for v in leads.values() if 'p' in v),'both',sum(1 for v in leads.values() if len(v)==2))
