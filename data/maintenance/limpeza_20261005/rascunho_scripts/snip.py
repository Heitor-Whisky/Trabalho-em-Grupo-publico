import sys, re, pandas as pd
from pathlib import Path
sys.dont_write_bytecode=True
B=Path('.')
ev=pd.read_csv(B/'eventos_comparabilidade.csv',dtype=str)
pat=re.compile(r'(nesta data|na presente data|data de hoje|na data de hoje|nessa data|nesta mesma data|presente data|foi conclu|foram conclu|concluiu|consuma|consumou|fechamento|tornou-se efic|efic[aá]cia|passa a deter|passou a deter|controle)', re.I)
def norm(s): return re.sub(r'\s+',' ',s)
a,b=int(sys.argv[1]),int(sys.argv[2])
for i,e in ev.iloc[a:b].iterrows():
    if e.tratamento_contabil=='predecessora': continue
    print(f"\n######## {i} {e.evento_id} {e.company_id} {e.empresa} | data {e.data_evento_economico} conhec {e.data_conhecimento_evento} | disp {e.data_disponibilidade_fontes}")
    print('BASE:', e.base_da_data)
    for fs in e.fontes.split('; '):
        stem=Path(fs).stem
        txts=sorted(B.glob(f'textos/{stem}*.txt'))
        for t in txts:
            s=norm(t.read_text(encoding='utf-8',errors='ignore'))
            hits=[m.start() for m in pat.finditer(s)]
            print(f'  -- {t.name} ({len(s)} chars, {len(hits)} hits)')
            shown=0; last=-10**9
            for h in hits:
                if h-last<350: continue
                print('     »', s[max(0,h-220):h+200])
                last=h; shown+=1
                if shown>=3: break
            if not hits: print('     (sem frase-chave) início:', s[:300])
