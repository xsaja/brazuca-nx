import re
def funcs(path):
    out={};cur=None;body=[]
    for l in open(path,encoding='utf-8',errors='replace'):
        m=re.match(r'^(?:template\s*<[^>]*>\s*)?(?:static\s+)?(?:inline\s+)?\w[\w:<>*& ]*\s+(\w+)\s*\([^;]*\)\s*\{',l)
        if m and not l.startswith(' '):
            if cur: out[cur]=body
            cur=m.group(1);body=[]
        if cur: body.append(re.sub(r'//.*','',l))
    if cur: out[cur]=body
    return out
if __name__=="__main__":
  for f in ("d3d_native_state.cpp",):
      a=funcs('app/src/renut_engine/gpu/d3d/'+f); b=funcs('/s/Proyectos/renut-ultimate/asura-nx-ref/'+f)
      n=0
      for k in a:
          if k in b:
              la=re.findall(r'0x[0-9A-Fa-f]{3,4}\b',''.join(a[k])); lb=re.findall(r'0x[0-9A-Fa-f]{3,4}\b',''.join(b[k]))
              if la!=lb: n+=1; print(k,la,'->',lb)
      print('functions differing in hex literals:',n,'of',len([k for k in a if k in b]),'shared; only base:',[k for k in a if k not in b][:30])
