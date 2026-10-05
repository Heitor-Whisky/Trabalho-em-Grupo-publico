import sys,re,glob,os
base='data/audits/revisao_v11_20261004/evidencias/E08_saidas_opa/fontes/txt/'
def load(p):
    b=open(p,'rb').read()
    for enc in ('utf-8','cp1252'):
        try: return b.decode(enc)
        except: pass
    return b.decode('latin-1')
mode=sys.argv[1]
if mode=='cat':
    for f in sys.argv[2:]:
        t=load(base+f); t=re.sub(r'[ \t]+',' ',t); t=re.sub(r'\n\s*\n+','\n',t)
        n=int(os.environ.get('N','6000'))
        print('=====',f,len(t)); print(t[:n])
elif mode=='grep':
    pat=re.compile(sys.argv[2],re.I); files=sys.argv[3:]
    for f in files:
        for p in sorted(glob.glob(base+f)):
            t=load(p); t=re.sub(r'\s+',' ',t)
            for m in pat.finditer(t):
                s=max(0,m.start()-int(os.environ.get('B','300'))); e=min(len(t),m.end()+int(os.environ.get('A','300')))
                print('>>',os.path.basename(p),':',t[s:e]); print()
