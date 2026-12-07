"""wc14-nx: the device offsets written inline in Renut's natives, Katamari's -> asura-nx's (XDK 2.0.20871), by position
where the two functions have the same literals in the same order; the others are listed for a reading by hand."""
import re,sys
LIT=re.compile(r'\b(?:0x[0-9A-Fa-f]{3,4}|1[0-6]\d{3}|[2-9]\d{3})\b')
def spans(text):
    out={}
    for m in re.finditer(r'^(?:template\s*<[^>]*>\s*)?(?:static\s+)?(?:inline\s+)?\w[\w:<>*& ]*\s+(\w+)\s*\([^;{]*\)\s*(?:const\s*)?\{',text,re.M):
        i=m.end(); depth=1
        while depth and i<len(text):
            c=text[i]; depth+= (c=='{')-(c=='}'); i+=1
        out.setdefault(m.group(1),(m.end(),i))
    return out
def lits(s): return LIT.findall(re.sub(r'//[^\n]*','',s))
apply='--apply' in sys.argv; only=[a for a in sys.argv[1:] if not a.startswith('--')]
for f in ('hooks/device.cpp','hooks/draw.cpp','hooks/state.cpp','d3d_native_state.cpp'):
    p='app/src/renut_engine/gpu/d3d/'+f; t=open(p,encoding='utf-8',newline='').read()
    r=open('/s/Proyectos/renut-ultimate/asura-nx-ref/'+f,encoding='utf-8').read()
    A=spans(t); B=spans(r); edits=[]
    for k,(s,e) in A.items():
        if k not in B: continue
        la=lits(t[s:e]); lb=lits(r[B[k][0]:B[k][1]])
        if la==lb: continue
        if len(la)==len(lb) and (not only or k in only):
            pairs=[(x,y) for x,y in zip(la,lb) if x!=y]
            print('%s %s: %s'%(f,k,' '.join('%s->%s'%q for q in pairs)))
            edits.append((s,e,pairs))
        else:
            print('%s %s: BY HAND %s -> %s'%(f,k,la,lb))
    if apply:
        for s,e,pairs in sorted(edits,reverse=True):
            body=t[s:e]
            # replace occurrences in code (not comments) in order
            out=[];pos=0;pi=0
            for m in LIT.finditer(body):
                # skip if inside a comment on this line
                ls=body.rfind('\n',0,m.start())+1
                if '//' in body[ls:m.start()]: continue
                tok=m.group(0)
                if pi<len(pairs) and tok==pairs[pi][0]:
                    out.append(body[pos:m.start()]); out.append(pairs[pi][1]); pos=m.end(); pi+=1
                elif pi<len(pairs) and tok!=pairs[pi][0]:
                    pass
            out.append(body[pos:]); t=t[:s]+''.join(out)+t[e:]
            assert pi==len(pairs),(f,pi,len(pairs))
        open(p,'w',encoding='utf-8',newline='').write(t)
