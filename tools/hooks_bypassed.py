# wc14-nx (2026-12-26): the generated calls that go past a REX_HOOK_RAW of app/src (none may be left before a build; docs/wc14-notes.md).
import re,glob,os
from concurrent.futures import ThreadPoolExecutor
R=os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),'app','').replace(os.sep,'/')
def rd(p): return p,open(p,encoding='utf-8',errors='replace').read()
src=[p for e in('cpp','h') for p in glob.glob(R+'src/**/*.'+e,recursive=True)]
hk=set()
with ThreadPoolExecutor(8) as ex:
    for p,t in ex.map(rd,src): hk|=set(re.findall(r'^\s*REX_HOOK_RAW\(\s*sub_([0-9A-F]{8})',t,re.M))
    print(len(hk),'raw hooks in app/src')
    for p,t in ex.map(rd,glob.glob(R+'generated/*.cpp')+glob.glob(R+'generated/hot/*.h')):
        for i,l in enumerate(t.split('\n'),1):
            for m in re.finditer(r'__imp__sub_([0-9A-F]{8})\(ctx, base\)',l):
                if m[1] in hk: print(os.path.relpath(p,R),i,l.strip()[:120])
