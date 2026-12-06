import json,sys,os
d=json.load(open(sys.argv[1]))
for e in d[1]['drawCallCommands']:
    for c in e['colorAttachments']:
        f=c['subresources'][0]['file'].replace(chr(92),'/')
        print(e['beginCommandBufferIndex'],e['drawIndex'],c['imageId'],c['extent'][:2],os.path.basename(f))
