import json,re,sys
m=json.load(open('map.json',encoding='utf-8'))
inv={v:k for k,v in m.items()}
key=sys.argv[1]; ctx=int(sys.argv[2]); pats=sys.argv[3:]
for ff in [v for v in m.values() if key in v]:
    t=open('txt/'+inv[ff]+'.txt',encoding='utf-8',errors='replace').read()
    t2=re.sub(r'\s+',' ',t)
    print('=====',ff[:95])
    for p in pats:
        for mm in re.finditer(p,t2,flags=re.I):
            s=max(0,mm.start()-ctx); print('  ['+p+'] ...'+t2[s:mm.end()+ctx]+'...')
