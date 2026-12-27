# wc14-nx (2026-12-26; docs/wc14-notes.md, run 63): who has core 3, by the rex_profile.log of the console runs
# core 3 of runs 57-63: ours, idle, and what is left (Horizon and what the user's console runs beside the game)
#   python tools/wc14_core3_share.py <the folder with a folder of logs for each run>
import re,statistics as st,glob,os,sys
P=sys.argv[1].replace(os.sep,'/').rstrip('/')+'/'
for n in ('51','52','54','56','57','58','59','60','62','63','64','66','67'):
    c=[P+n+'/rex_profile.log']+glob.glob(P+n+'/logs/rex/rex_profile.log')+glob.glob(P+n+'/**/rex_profile.log',recursive=True); c=[x for x in c if os.path.exists(x)]
    if not c: continue
    q=open(c[0],encoding='utf8',errors='replace').read(); A=[]
    for x in re.split(r'\n(?===== )',q):
        i=re.search(r'system core 3: idle ([\d.]+)%',x); h=re.match(r'==== ([\d.]+) s .*?CPU total (\d+)%',x)
        if not i or not h: continue
        T=re.findall(r'-- thread \d+ "([^"]*)": CPU ([\d.]+)% \| priority 0x\w+, preferred core (-?\d+), mask 0x(\w+)',x)
        our=sum(float(c) for _,c,_,k in T if k=='8'); f=sum(float(c) for _,c,_,k in T if k=='F')
        k=re.search(r'kickoff (\d+) \(([\d.]+) ms\)',x); d=re.search(r'dequeue buffer ([\d.]+)',x); z=re.search(r'"renut stage".*?up to 1 ms (\d+)',x); cl=re.search(r'GPU ([\d.]+) MHz',x)
        A.append((float(i[1]),our,f,100-float(i[1])-our,int(k[1]) if k else 0,int(h[2]),int(z[1]) if z else 0,cl and cl[1]))
    for nm,g in (('partido',[a for a in A if a[5]>300]),('ligero',[a for a in A if a[5]<200])):
        if len(g)>2: print(n,nm,len(g),'idle %.1f ours %.1f (four-core thread %.1f) others %.1f | kickoffs/s %.0f stage naps/s %.0f GPU %s | others min %.1f max %.1f'%(*(st.mean(a[i] for a in g) for i in(0,1,2,3,4,6)),g[0][7],min(a[3] for a in g),max(a[3] for a in g)))
