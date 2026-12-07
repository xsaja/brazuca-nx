"""wc14-nx: the device layout constants of the base's d3d.h / d3d_native.h / d3d_native_state.cpp (Katamari, XDK
2.0.5632) set to asura-nx's (XDK 2.0.20871, checked on this game's code: tools/wc14_hook_map/README.md). Game data
addresses (state tables, format table, memexport switches) are not taken from asura: GAME gives this game's."""
import re,sys
sys.path.insert(0,'tools/wc14_hook_map')
from const_diff import consts
base='app/src/renut_engine/gpu/d3d/'; ref='/s/Proyectos/renut-ultimate/asura-nx-ref/'
GAME={'renut::kRenderStateTable':0x83BC4150,'renut::kSamplerStateTable':0x83BC4610}
SKIP={'renut::kFormatTable','renut::kSkipExportNanVertex','renut::kSkipExport512Pixels'}
R=re.compile(r'(constexpr\s+(?:u32|uint32_t|int|u16|size_t)\s+(\w+)\s*=\s*)(0x[0-9A-Fa-f]+|\d+)(\s*;)')
for f in ('d3d.h','d3d_native.h','d3d_native_state.cpp'):
    a=consts(base+f); b=consts(ref+f)
    path=base+f; txt=open(path,encoding='utf-8',newline='').read(); out=[]; ns=''; n=0
    for line in txt.split('\n'):
        m=re.match(r'\s*namespace\s+(\w+)',line)
        if m: ns=m.group(1)
        if line.startswith('}'): ns=''
        mm=R.search(line)
        if mm:
            key=(ns+'::' if ns else '')+mm.group(2)
            new=GAME.get(key, b.get(key) if key not in SKIP else None)
            if new is not None and key in a and a[key]!=new:
                old=mm.group(3); val=('0x%X'%new) if old.lower().startswith('0x') else str(new)
                cr='\r' if line.endswith('\r') else ''
                body=line[:-1] if cr else line
                body=body[:mm.start(3)]+val+body[mm.end(3):]
                note='wc14-nx: %s->%s'%(old,val)+(' (asura-nx 20871)' if key not in GAME else ' (this game)')
                body+=('  // '+note) if '//' not in body[mm.end(3):] else (' ('+note+')')
                line=body+cr; n+=1; print(f,key,old,'->',val)
        out.append(line)
    open(path,'w',encoding='utf-8',newline='').write('\n'.join(out)); print(f,n,'changed')
