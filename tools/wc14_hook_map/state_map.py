import re,struct,glob
img=open('out/renut_image.bin','rb').read();B=0x82000000
def rec(tab,i): return struct.unpack_from('>III',img,tab-B+12*i)
TAB={'render':0x83BC4150,'sampler':0x83BC4610}
leads={}
for l in open('out/hooks21250/leads.tsv'):
    n,k,p,ins,a=l.rstrip('\n').split('\t')
    if a!='-': leads[n]=a
H=re.compile(r'BANJO_RENUT_(?:UNHOOKED_)?HOOK(?:_SHARED|_RAW)?\((sub_[0-9A-F]{8}),\s*([^)]*)\);\s*//\s*(\S+)')
out=open('out/hooks21250/state_map.tsv','w'); agree=dis=0
for f in sorted(glob.glob('app/src/renut_engine/gpu/d3d/hooks/*.cpp')):
    for ln,l in enumerate(open(f,encoding='utf-8'),1):
        m=H.search(l); s=re.search(r'(render|sampler) state (\d+) (setter|getter)',l)
        if not(m and s): continue
        g,st,d=rec(TAB[s.group(1)],int(s.group(2)))
        new='%08X'%(st if s.group(3)=='setter' else g)
        name=m.group(3); ld=leads.get(name)
        if ld: 
            if ld==new: agree+=1
            else: dis+=1; print('DISAGREE',name,'table',new,'lead',ld)
        out.write('\t'.join([f.split('/')[-1],str(ln),m.group(1),new,name,'state table %s %s %s'%s.groups()])+'\n')
print('agree',agree,'disagree',dis)
