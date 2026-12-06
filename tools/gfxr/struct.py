import json,sys
arr=json.load(open(sys.argv[1],encoding='utf-8'))
# find where the trimmed frame begins: first vkBeginCommandBuffer after state setup
view_img={}; img_info={}
cur=None; out=[]
def g(o,*k):
    for kk in k:
        if o is None: return None
        o=o.get(kk) if isinstance(o,dict) else None
    return o
for o in arr:
    if not isinstance(o,dict) or 'function' not in o: continue
    fn=o['function']; n=fn['name']; a=fn.get('args',{}); idx=o['index']
    if n=='vkCreateImage':
        ci=a['pCreateInfo']; img_info[a['pImage']]=(ci['format'],ci['extent']['width'],ci['extent']['height'],ci.get('usage'))
    elif n=='vkCreateImageView':
        view_img[a['pView']]=a['pCreateInfo']['image']
    elif n=='vkBeginCommandBuffer':
        cur={'cb':a['commandBuffer'],'begin':idx,'passes':[]}; out.append(cur)
    elif n=='vkCmdBeginRendering' and cur:
        ri=a['pRenderingInfo']; cols=[]
        for c in (ri.get('pColorAttachments') or []):
            v=c['imageView']; im=view_img.get(v); cols.append((v,im,img_info.get(im,('?',0,0))[:3],c.get('loadOp')))
        ra=ri['renderArea']['extent']
        cur['passes'].append({'b':idx,'cols':cols,'area':(ra['width'],ra['height']),'draws':[]})
    elif n.startswith('vkCmdDraw') and cur and cur['passes']:
        cur['passes'][-1]['draws'].append(idx)
    elif n=='vkCmdEndRendering' and cur and cur['passes']:
        cur['passes'][-1]['e']=idx
    elif n in ('vkQueueSubmit','vkQueueSubmit2','vkQueuePresentKHR'):
        print('##',n,idx)
for cb in out:
    print('CB',cb['begin'],len(cb['passes']))
    for p in cb['passes']:
        print('  pass',p['b'],p.get('e'),p['area'],'draws',len(p['draws']),'first',p['draws'][:1],'last',p['draws'][-1:],[ (c[1],c[2],c[3]) for c in p['cols']])
