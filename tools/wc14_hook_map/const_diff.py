import re,sys
R=re.compile(r'constexpr\s+(?:u32|uint32_t|int|u16|size_t)\s+(\w+)\s*=\s*(0x[0-9A-Fa-f]+|\d+)\s*;')
def consts(path):
    out={}; ns=''
    for l in open(path,encoding='utf-8',errors='replace'):
        m=re.match(r'\s*namespace\s+(\w+)',l)
        if m: ns=m.group(1)
        if l.startswith('}'): ns=''
        m=R.search(l)
        if m: out[(ns+'::' if ns else '')+m.group(1)]=int(m.group(2),0)
    return out
base='app/src/renut_engine/gpu/d3d/'; ref='/s/Proyectos/renut-ultimate/asura-nx-ref/'
for f in ('d3d.h','d3d_native.h','d3d_native_state.cpp'):
    a=consts(base+f); b=consts(ref+f)
    same=[k for k in a if k in b and a[k]==b[k]]; diff=[k for k in a if k in b and a[k]!=b[k]]
    print('==',f,'base',len(a),'asura',len(b),'same',len(same),'differ',len(diff),'only base',len([k for k in a if k not in b]),'only asura',len([k for k in b if k not in a]))
    for k in diff: print('   %-45s %6X -> %6X'%(k,a[k],b[k]))
    for k in [k for k in a if k not in b][:40]: print('   only base',k,hex(a[k]))
    for k in [k for k in b if k not in a][:40]: print('   only asura',k,hex(b[k]))
pairs=set()
for f in ('d3d.h','d3d_native.h','d3d_native_state.cpp'):
    a=consts(base+f); b=consts(ref+f)
    for k2 in a:
        if k2 in b and 0x2000<=a[k2]<0x7000 and 0x2000<=b[k2]<0x7000: pairs.add((a[k2],b[k2]))
print('--- zones (katamari -> 20871)')
for x,y in sorted(pairs): print('%5X -> %5X  %+d'%(x,y,y-x))
