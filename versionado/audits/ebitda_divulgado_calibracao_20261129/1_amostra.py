"""Sorteia 100 exercicios (e reservas) por estrato ANTES da coleta e lista os documentos do indice IPE. So leitura."""
import csv, glob, io, json, sys, zipfile
from pathlib import Path
import numpy as np, pandas as pd
RAIZ = Path(sys.argv[1]); SAIDA = Path(__file__).resolve().parent
K = ['company_id', 'reference_date']; SEMENTE = 20261129
COTAS = {'controle_validado': 25, 'ganhou_validacao': 15, 'perdeu_valor': 20,
         'vazio_dva_difere_dfc': 20, 'so_estimado': 15, 'vazio_outras_causas': 5}
v = ['ebit_ttm', 'ebitda_ttm', 'ebitda_estimated_ttm', 'dda_dva_ttm', 'dda_dfc_candidate_ttm']
p = pd.read_parquet(RAIZ/'data/live/bloco8_3/painel_fundamentos.parquet', columns=K+['document_type', 'observation_document']+v)
w = pd.read_parquet('C:/motor_execucoes/vivo_ebitda_dfc2/pit/reintegrado/analytical_wide.parquet', columns=K+v)
b = pd.read_parquet(RAIZ/'data/live/bases/viva_20261125_auditoria/base_principal.parquet', columns=K+['name', 'cvm_code'])
for d in (p, w, b): d['reference_date'] = pd.to_datetime(d.reference_date)
nomes = b.drop_duplicates('company_id')[['company_id', 'name']]
b = b.drop_duplicates(K)[K].assign(na_base=True)
a = p.merge(w, on=K, how='left', suffixes=('', '_dfc2')).merge(b, on=K, how='left').merge(nomes, on='company_id', how='left')
a['na_base'] = a.na_base.eq(True)
a = a[(a.reference_date.dt.month == 12) & (a.document_type == 'DFP') & a.reference_date.dt.year.between(2012, 2024) & a.ebit_ttm.notna()].copy()
def nivel(s):
    return np.select([a['ebitda_ttm'+s].notna(), a['ebitda_estimated_ttm'+s].notna()], ['validado', 'estimado'], 'vazio')
a['nivel_bloco8_3'] = nivel(''); a['nivel_dfc2'] = nivel('_dfc2')
dva, dfc = a.dda_dva_ttm_dfc2, a.dda_dfc_candidate_ttm_dfc2
difere = dva.notna() & dfc.notna() & ((dva-dfc).abs() > 0.01*dva.abs())
x, y = a.nivel_bloco8_3, a.nivel_dfc2
a['estrato'] = np.select([
    (x != 'vazio') & (y == 'vazio'), (x != 'validado') & (y == 'validado'), (x == 'validado') & (y == 'validado'),
    (x == 'vazio') & (y == 'vazio') & difere, (y == 'estimado') & (x != 'validado'), (x == 'vazio') & (y == 'vazio')],
    ['perdeu_valor', 'ganhou_validacao', 'controle_validado', 'vazio_dva_difere_dfc', 'so_estimado', 'vazio_outras_causas'], 'fora')
a['estrato'] = a.estrato.astype(str)
pop = a.groupby(['estrato', 'na_base']).size().unstack(fill_value=0); print(pop)
rng = np.random.default_rng(SEMENTE); a['sorteio'] = rng.random(len(a))
# prioridade da base de estudo, depois a ordem do sorteio; no maximo um exercicio por companhia na amostra toda
a = a.sort_values(['na_base', 'sorteio'], ascending=[False, True], kind='stable')
usadas, sel = set(), []
for e, n in sorted(COTAS.items(), key=lambda t: (a.estrato == t[0]).sum()):
    ordem = 0
    for r in a[a.estrato == e].itertuples():
        if r.company_id in usadas: continue
        ordem += 1; usadas.add(r.company_id); sel.append((r.Index, 'titular' if ordem <= n else 'reserva', ordem))
        if ordem == n + max(3, n//3): break
s = a.loc[[i for i, _, _ in sel]].copy(); s['papel'] = [q for _, q, _ in sel]; s['ordem_no_estrato'] = [o for _, _, o in sel]
s['cvm'] = s.company_id.str[-6:].astype(int)
# documentos candidatos: escolhidos por categoria e data, sem olhar nenhum valor
docs = []
for f in sorted(glob.glob(str(RAIZ/'data/research/eventos_documentados_v15_20261024/ipe/ipe_20??.json'))):
    d = json.load(open(f, encoding='utf8')); z = zipfile.ZipFile(Path(f).parent/(d['sha256']+'.zip'))
    with z.open(z.namelist()[0]) as h:
        for r in csv.DictReader(io.TextIOWrapper(h, 'latin1'), delimiter=';'):
            if r['Categoria'] == 'Dados Econômico-Financeiros' and r['Tipo'] in ('Press-release', 'Demonstrações Financeiras Anuais Completas'):
                docs.append({c: r[c] for c in ['Codigo_CVM', 'Data_Referencia', 'Tipo', 'Assunto', 'Data_Entrega', 'Versao', 'Protocolo_Entrega', 'Link_Download']})
docs = pd.DataFrame(docs); docs['cvm'] = docs.Codigo_CVM.astype(int); docs['Data_Entrega'] = pd.to_datetime(docs.Data_Entrega)
out = []
for r in s.itertuples():
    ano = r.reference_date.year
    q = docs[(docs.cvm == r.cvm) & docs.Data_Entrega.between(f'{ano+1}-01-01', f'{ano+1}-06-30')]
    for t in q.itertuples():
        out.append(dict(company_id=r.company_id, exercicio=ano, estrato=r.estrato, papel=r.papel, tipo=t.Tipo, referencia_ipe=t.Data_Referencia,
                        entrega=t.Data_Entrega.date(), versao=t.Versao, assunto=t.Assunto, protocolo=t.Protocolo_Entrega, link=t.Link_Download))
out = pd.DataFrame(out)
s.drop(columns=['sorteio', 'cvm']).to_csv(SAIDA/'amostra.csv', index=False, encoding='utf-8-sig')
out.to_csv(SAIDA/'documentos_candidatos.csv', index=False, encoding='utf-8-sig')
pop.to_csv(SAIDA/'populacao_por_estrato.csv', encoding='utf-8-sig')
print(s.groupby(['estrato', 'papel']).size().unstack()); print(s.na_base.groupby(s.papel).agg(['sum', 'size']))
c = out.drop_duplicates(['company_id', 'exercicio', 'tipo']).groupby(['papel', 'tipo']).size(); print(c, len(out))
t = s.assign(tem=[((out.company_id == i) & (out.tipo == 'Press-release')).any() for i in s.company_id], df=[((out.company_id == i)).any() for i in s.company_id])
print(t.groupby(['papel', 'estrato'])[['tem', 'df']].sum()); print(out.groupby(['papel', 'tipo']).size()); print(out.link.str.split('?').str[0].value_counts())
