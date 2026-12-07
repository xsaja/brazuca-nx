import sys,json
sys.path.insert(0,'out/hooks21250'); from cg import load
F=load(); k=json.load(open('tools/xdk_2.0.5632_renut_sigs.json')); p=json.load(open('tools/xdk_2.0.6534_renut_sigs.json'))
import collections; C=collections.Counter()
for a,v in F.items():
    for c in v['c']: C[c]+=1
args=sys.argv[1:]
for i in range(0,len(args),2):
    n,a=args[i],args[i+1]
    print('%-40s %s n=%-4s callers=%-3s | kat n=%s ps n=%s'%(n,a,F.get(a,{}).get('n'),C[a],k.get(n,{}).get('instructions'),p.get(n,{}).get('instructions')))
