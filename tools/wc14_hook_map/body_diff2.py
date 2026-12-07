import re,sys
sys.path.insert(0,'out/hooks21250')
from body_diff import funcs
for f in sys.argv[1:]:
    a=funcs('app/src/renut_engine/gpu/d3d/'+f); b=funcs('/s/Proyectos/renut-ultimate/asura-nx-ref/'+f)
    n=0
    for k in a:
        if k in b:
            la=re.findall(r'\b(?:0x[0-9A-Fa-f]{3,4}|1[0-6]\d{3}|[2-9]\d{3})\b',''.join(a[k])); lb=re.findall(r'\b(?:0x[0-9A-Fa-f]{3,4}|1[0-6]\d{3}|[2-9]\d{3})\b',''.join(b[k]))
            if la!=lb: n+=1; print(' ',k,la[:12],'->',lb[:12])
    print(f,'differ',n,'shared',len([k for k in a if k in b]),'only base',len([k for k in a if k not in b]),'only asura',len([k for k in b if k not in a]))
