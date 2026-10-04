import os, sys, ctypes, subprocess, time, json
from ctypes import wintypes
D=os.path.dirname(os.path.abspath(__file__))
k=ctypes.WinDLL('kernel32',use_last_error=True)
k.CreateFileW.restype=wintypes.HANDLE
k.CreateFileW.argtypes=[wintypes.LPCWSTR,wintypes.DWORD,wintypes.DWORD,wintypes.LPVOID,wintypes.DWORD,wintypes.DWORD,wintypes.HANDLE]
GENERIC_READ=0x80000000; FILE_READ_ATTRIBUTES=0x80
R,W,DEL=1,2,4
if len(sys.argv)>1 and sys.argv[1]=='hold':
    path,how=sys.argv[2],sys.argv[3]
    if how=='pyopen': f=open(path,'rb')
    else:
        acc,share={'rwd':(GENERIC_READ,R|W|DEL),'attr':(FILE_READ_ATTRIBUTES,0),'rw':(GENERIC_READ,R|W)}[how]
        h=k.CreateFileW(path,acc,share,None,3,0x80,None); assert h!=wintypes.HANDLE(-1).value, ctypes.get_last_error()
    print('held',flush=True); time.sleep(4); sys.exit()
res={}
for which in ['dest','src']:
    for how in ['pyopen','rw','rwd','attr']:
        src=os.path.join(D,'c.partial.json'); dst=os.path.join(D,'c.json')
        for p in (src,dst):
            with open(p,'w') as f: f.write('{}')
        p=subprocess.Popen([sys.executable,__file__,'hold',dst if which=='dest' else src,how],stdout=subprocess.PIPE,text=True)
        p.stdout.readline()
        try: os.replace(src,dst); res[f'{which}:{how}']='ok'
        except OSError as e: res[f'{which}:{how}']=f'WinError {e.winerror}'
        p.wait()
print(sys.version.split()[0], json.dumps(res))
