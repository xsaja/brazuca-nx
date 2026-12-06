import json,sys
arr=json.load(open(sys.argv[1],encoding='utf-8'))
lo,hi=int(sys.argv[2]),int(sys.argv[3])
for o in arr:
    if isinstance(o,dict) and 'function' in o and lo<=o['index']<=hi:
        fn=o['function']; a=json.dumps(fn.get('args',{}))
        print(o['index'],fn['name'],a[:int(sys.argv[4]) if len(sys.argv)>4 else 300])
