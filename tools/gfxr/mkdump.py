import re,sys,json
struct=open(sys.argv[1]).read().splitlines()
cbs=[int(x) for x in sys.argv[2].split(',')]
subs=sorted(int(l.split()[2]) for l in struct if l.startswith('## vkQueueSubmit'))
out={"BeginCommandBuffer":[],"Draw":[],"RenderPass":[],"QueueSubmit":[]}
cur=None; passes=[]; data={}
for l in struct:
    m=re.match(r'CB (\d+)',l)
    if m: cur=int(m.group(1)); data[cur]=[]; continue
    m=re.match(r'\s+pass (\d+) (\d+) \((\d+), (\d+)\) draws (\d+) first \[(\d*)\] last \[(\d*)\] (.*)',l)
    if m and cur is not None:
        data[cur].append(m.groups())
for cb in cbs:
    draws=[];rps=[]
    for b,e,w,h,n,f,la,cols in data[cb]:
        if int(n)>0 and 'VK_FORMAT' in cols:
            draws.append(int(la)); rps.append([int(b),int(e)])
    end=max(int(p[1]) for p in data[cb])
    out["BeginCommandBuffer"].append(cb); out["Draw"].append(draws); out["RenderPass"].append(rps)
    out["QueueSubmit"].append(min(s for s in subs if s>end))
json.dump(out,open(sys.argv[3],'w'))
print({k:(len(v) if k!='Draw' else [len(x) for x in v]) for k,v in out.items()}, out["QueueSubmit"])
