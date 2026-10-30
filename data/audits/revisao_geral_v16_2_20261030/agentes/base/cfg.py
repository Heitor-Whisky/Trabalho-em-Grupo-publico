import json,sys
sys.stdout.reconfigure(encoding='utf8')
R=r"C:\Users\hcarr\OneDrive\Documentos\Mestrado\CIÊNCIAS E DADOS APLICADA\Trabalho em Grupo"
c=json.load(open(R+r"\examples\prepare_didactic_panel_v16_2.json",encoding='utf8'))
for k,v in c.items():
    s=json.dumps(v,ensure_ascii=False)
    if k in('features',): continue
    print(k,':',s[:900]+(' ...['+str(len(s))+']' if len(s)>900 else ''))
print('-----features')
for f in c['features']:
    print(json.dumps({k:v for k,v in f.items() if k not in('definition','limitation')},ensure_ascii=False))
