"""Q1 passo 5 (a), regra A (pesquisador, 11/12/2026, cartão "Conta, desde a homologação"): toda ação emitida conta, paga ou não, a partir da
homologação do aumento; a linha com data anterior à homologação que já conta as ações do aumento está errada.

Triagem (só seleciona; a prova é a ata no IPE, lida caso a caso):
1. saltos: em cada tabela e finalidade, o mês em que a quantidade total da linha (q_ON + q_PN_total) sobe em relação à linha anterior;
2. aumento: o salto casa com um aumento do quadro 17.2 do FRE (dados abertos, todas as versões) com emissão de ações, deliberado até o fim
   do mês do salto e no máximo 13 meses antes, e o salto não passa da quantidade do aumento (mais 2%);
3. homologação no índice do IPE: documentos da companhia com "homolog" no assunto, com data de referência entre a deliberação e 18 meses
   depois; vale a primeira. Se ela é posterior ao fim do mês do salto, a linha é candidata a erro (regra A). Sem homologação no índice,
   ficam listados os documentos de aumento de capital da janela, para ler.
Uso: q1_5_regra_a.py. Lê as duas tabelas, os pacotes do FRE (fre_capital_20261207) e o índice do IPE (trava_provas_20261210/baixados/ipe)."""
import csv, io, json, sys, zipfile
from datetime import date
from pathlib import Path
import polars as pl
sys.stdout.reconfigure(encoding='utf-8', errors='replace')
c = pl.col
B = Path('C:/motor_execucoes/pendencias_quantidade_20261211'); S = B / 'saida' / 'q1_5'; S.mkdir(parents=True, exist_ok=True)
TAB = {'v15_3': 'C:/motor_execucoes/trava_provas_20261210/privado_p4/data/research/ff3_capitalizacao_v15_3_20261027/capitalizacao_documental_contemporanea.parquet',
       'v2_24_bruta': 'C:/Users/hcarr/OneDrive/Documentos/Mestrado/CIÊNCIAS E DADOS APLICADA/Trabalho Fama 3 Fatores/ff3_v2_24/variantes/contemporanea/dados/capitalizacao_documental.parquet'}
FRE = Path('C:/motor_execucoes/fre_capital_20261207'); IPE = Path('C:/motor_execucoes/trava_provas_20261210/baixados/ipe')

def fim_mes(am):
    y, m = int(am[:4]), int(am[5:7]); return (date(y + m // 12, m % 12 + 1, 1).toordinal() - 1)
def mes_mais(am, k):
    y, m = int(am[:4]), int(am[5:7]) - 1 + k; return f'{y + m // 12:04d}-{m % 12 + 1:02d}'

# 1. saltos
saltos = []
for n, p in TAB.items():
    t = pl.read_parquet(p, columns=['company_id', 'ano_mes', 'finalidade', 'q_ON', 'q_PN_total', 'me_documental'])
    t = (t.filter(c('finalidade').is_in(['mensal', 'dezembro_formacao']))
          .with_columns(q=c('q_ON').fill_null(0) + c('q_PN_total').fill_null(0)).sort('company_id', 'finalidade', 'ano_mes')
          .with_columns(q_ant=c('q').shift(1).over('company_id', 'finalidade'), am_ant=c('ano_mes').shift(1).over('company_id', 'finalidade')))
    s = t.filter(c('q_ant').is_not_null() & (c('q') - c('q_ant') > 0.5)).with_columns(salto=c('q') - c('q_ant'), tabela=pl.lit(n))
    saltos.append(s.select('tabela', 'company_id', 'finalidade', 'ano_mes', 'am_ant', 'q_ant', 'q', 'salto', 'me_documental'))
saltos = pl.concat(saltos)

# 2. aumentos do 17.2 (todas as versões dos dados abertos), com emissão de ações
aum = []
for z in sorted(FRE.glob('fre_cia_aberta_20*.zip')):
    ano = z.stem[-4:]
    with zipfile.ZipFile(z) as zz:
        idx = {r['ID_DOC']: ('BR_CVM_' + r['CD_CVM'].strip().zfill(6), r['DT_RECEB'][:10])
               for r in csv.DictReader(io.TextIOWrapper(zz.open(f'fre_cia_aberta_{ano}.csv'), 'latin1'), delimiter=';')}
        nome = f'fre_cia_aberta_capital_social_aumento_{ano}.csv'
        if nome not in zz.namelist(): continue
        for r in csv.DictReader(io.TextIOWrapper(zz.open(nome), 'latin1'), delimiter=';'):
            if r['ID_Documento'] not in idx or r['Tipo_Subscricao'].startswith('Sem') or not r['Data_Deliberacao']: continue
            try: qt = float(r['Quantidade_Total_Acoes'] or 0)
            except ValueError: continue
            if qt <= 0: continue
            cid, ent = idx[r['ID_Documento']]
            aum.append((cid, r['Data_Deliberacao'][:10], (r['Data_Emissao'] or '')[:10], r['Tipo_Subscricao'], r['Orgao_Deliberacao_Aumento'], qt, r['ID_Documento'], ent))
aum = (pl.DataFrame(aum, schema=['company_id', 'deliberacao', 'emissao', 'tipo', 'orgao', 'quantidade', 'id_fre', 'entrega_fre'], orient='row')
       .sort('entrega_fre').group_by('company_id', 'deliberacao', 'quantidade').agg(c('emissao').last(), c('tipo').last(), c('orgao').last(),
       c('id_fre').first().alias('primeiro_fre'), c('entrega_fre').first().alias('primeira_entrega')))
aum.write_csv(S / 'aumentos_fre_17_2.csv')

# 3. índice do IPE: homologações e documentos de aumento por companhia
ipe = []
for z in sorted(IPE.glob('ipe_cia_aberta_*.zip')):
    with zipfile.ZipFile(z) as zz:
        for nome in zz.namelist():
            for r in csv.DictReader(io.TextIOWrapper(zz.open(nome), 'latin1'), delimiter=';'):
                txt = ' '.join([r.get('Categoria', ''), r.get('Tipo', ''), r.get('Especie', ''), r.get('Assunto', '')]).lower()
                hom = 'homolog' in txt
                if hom or 'aumento' in txt or 'capital' in txt or 'subscri' in txt:
                    ipe.append(('BR_CVM_' + r['Codigo_CVM'].strip().zfill(6), r['Data_Referencia'][:10], r['Data_Entrega'][:10], hom,
                                f"{r['Categoria']} | {r['Tipo']} | {r['Especie']} | {r['Assunto']}"[:300], r['Link_Download']))
ipe = pl.DataFrame(ipe, schema=['company_id', 'referencia', 'entrega', 'homologacao', 'descricao', 'link'], orient='row').unique()
ipe.write_csv(S / 'ipe_aumento_homologacao.csv')

# casa salto com aumento e com a homologação
A = {}
for r in aum.iter_rows(named=True): A.setdefault(r['company_id'], []).append(r)
I = {}
for r in ipe.iter_rows(named=True): I.setdefault(r['company_id'], []).append(r)
out = []
for r in saltos.iter_rows(named=True):
    fm = date.fromordinal(fim_mes(r['ano_mes'])).isoformat(); ini = mes_mais(r['ano_mes'], -13) + '-01'
    cand = [a for a in A.get(r['company_id'], []) if ini <= a['deliberacao'] <= fm and r['salto'] <= a['quantidade'] * 1.02 + 1]
    if not cand: continue
    a = max(cand, key=lambda a: a['deliberacao'])
    lim = mes_mais(a['deliberacao'][:7], 18) + '-31'
    docs = sorted([d for d in I.get(r['company_id'], []) if a['deliberacao'] <= d['referencia'] <= lim], key=lambda d: d['referencia'])
    hom = [d for d in docs if d['homologacao']]
    h = hom[0] if hom else None
    if h is None: classe = 'sem_homologacao_no_indice'
    elif h['referencia'] <= fm: classe = 'homologacao_ate_o_fim_do_mes'
    else: classe = 'homologacao_depois_do_mes'
    out.append(r | {'fim_mes': fm, 'deliberacao': a['deliberacao'], 'emissao': a['emissao'], 'tipo': a['tipo'], 'orgao': a['orgao'], 'quantidade_aumento': a['quantidade'],
                    'fre_aumento': a['primeiro_fre'], 'salto_igual_ao_aumento': abs(r['salto'] - a['quantidade']) < 1,
                    'homologacao_ref': h['referencia'] if h else None, 'homologacao_entrega': h['entrega'] if h else None,
                    'homologacao_doc': h['descricao'] if h else None, 'homologacao_link': h['link'] if h else None,
                    'docs_aumento_janela': ' || '.join(f"{d['referencia']} ({d['entrega']}) {d['descricao']}" for d in docs[:6]), 'classe': classe})
x = pl.DataFrame(out, infer_schema_length=None)
x.write_csv(S / 'saltos_casados_regra_a.csv')
res = {'saltos': saltos.height, 'saltos_por_tabela': dict(saltos.group_by('tabela').len().iter_rows()), 'casados_com_aumento': x.height,
       'por_classe': {f'{a} {b}': n for a, b, n in x.group_by('tabela', 'classe').len().sort('tabela', 'classe').iter_rows()},
       'eventos_homologacao_depois': x.filter(c('classe') == 'homologacao_depois_do_mes').select('company_id', 'deliberacao').unique().height,
       'eventos_sem_homologacao': x.filter(c('classe') == 'sem_homologacao_no_indice').select('company_id', 'deliberacao').unique().height}
(S / 'regra_a_triagem.json').write_text(json.dumps(res, ensure_ascii=False, indent=1), 'utf8')
print(json.dumps(res, ensure_ascii=False))
with pl.Config(tbl_rows=60, tbl_width_chars=250, fmt_str_lengths=60):
    print(x.filter(c('classe') == 'homologacao_depois_do_mes').select('tabela', 'company_id', 'finalidade', 'ano_mes', 'salto', 'deliberacao', 'tipo', 'homologacao_ref', 'homologacao_entrega'))
