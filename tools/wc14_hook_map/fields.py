"""Per function in a range: its D-form loads/stores (base reg not r1) as (mnemonic, disp). Query by disp."""
import re,glob,json,os,sys
P='out/hooks21250/fields.json'
FUNC=re.compile(r'^DEFINE_REX_FUNC\(sub_([0-9A-F]{8})\)')
D=re.compile(r'^\t// (l[bhwd]zu?x?|lha|lwa|st[bhwd]u?|lfs|lfd|stfs|stfd|addi)\s+r?f?\d+,(-?\d+)\((r\d+)\)')
LO,HI=0x82428000,0x82480000
def build():
    F={}
    for f in sorted(glob.glob('app/generated/renut_recomp.*.cpp')):
        cur=None
        for l in open(f,encoding='utf-8',errors='replace'):
            m=FUNC.match(l)
            if m:
                a=int(m.group(1),16); cur=m.group(1) if LO<=a<HI else None
                if cur: F[cur]=[]
                continue
            if cur:
                m=re.match(r'^\t// (\S+)\s+([^,]+),(-?\d+)\((r\d+)\)',l)
                if m and m.group(4)!='r1': F[cur].append((m.group(1),int(m.group(3)),m.group(4)))
    json.dump(F,open(P,'w')); return F
def load(): return json.load(open(P)) if os.path.exists(P) else build()
if __name__=='__main__':
    F=build() if '--build' in sys.argv else load()
    for q in sys.argv[1:]:
        if q.startswith('--'): continue
        op,_,d=q.partition(':'); d=int(d,0)
        hits=[a for a,v in F.items() if any(x[1]==d and x[0].startswith(op) for x in v)]
        print(q,len(hits),' '.join(sorted(hits)[:40]))
