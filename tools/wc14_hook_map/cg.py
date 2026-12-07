"""Index of the generated code: per function its size, callees (sub_/imports), and callers. Cached in cg.json."""
import re,glob,json,os,sys
P='out/hooks21250/cg.json'
FUNC=re.compile(r'^DEFINE_REX_FUNC\(sub_([0-9A-F]{8})\)')
CALL=re.compile(r'\b(sub_[0-9A-F]{8}|__imp__\w+)\(ctx, base\)')
INSN=re.compile(r'^\t// [a-z]')
def build():
    F={}
    for f in sorted(glob.glob('app/generated/renut_recomp.*.cpp')):
        cur=None
        for l in open(f,encoding='utf-8',errors='replace'):
            m=FUNC.match(l)
            if m: cur=m.group(1); F[cur]={'n':0,'c':[]}; continue
            if cur is None: continue
            if INSN.match(l): F[cur]['n']+=1
            for c in CALL.findall(l):
                c=c[4:] if c.startswith('sub_') else (c[11:] if c.startswith('__imp__sub_') else c)
                if c not in F[cur]['c']: F[cur]['c'].append(c)
    json.dump(F,open(P,'w')); return F
def load():
    return json.load(open(P)) if os.path.exists(P) else build()
if __name__=='__main__':
    F=build(); print(len(F),'functions')
