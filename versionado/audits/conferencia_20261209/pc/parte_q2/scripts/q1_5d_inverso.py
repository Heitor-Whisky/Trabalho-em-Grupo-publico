"""Q1 passo 5d: regra A no sentido inverso: a linha que não conta ações já emitidas e homologadas. Triagem, sem prova.

Para cada aumento do quadro 17.2 do FRE (aumentos_fre_17_2.csv, do q1_5_regra_a.py) que emite pelo menos 1% da quantidade de antes:
- antes = a quantidade da última linha (mesma tabela e finalidade) com fim de mês anterior à deliberação;
- H = a data do primeiro documento do IPE com "homolog" no assunto entre a deliberação e 18 meses depois (decisão do pesquisador de
  11/12/2026: vale a data do ato); sem documento, a própria deliberação (aumento subscrito no ato);
- candidatas: as linhas com fim de mês entre H e 12 meses depois cuja quantidade não chega a antes + metade do aumento.
Controles positivos (parte O e passo 5b): 008605 2022-09..12, 014605 2016-11..2017-02, 000094 2016-12..2017-03.
Uso: q1_5d_inverso.py."""
import json, sys
from datetime import date
from pathlib import Path
import polars as pl
sys.stdout.reconfigure(encoding='utf-8', errors='replace')
c = pl.col
B = Path('C:/motor_execucoes/pendencias_quantidade_20261211'); S = B / 'saida' / 'q1_5'
TAB = {'v15_3': 'C:/motor_execucoes/trava_provas_20261210/privado_p4/data/research/ff3_capitalizacao_v15_3_20261027/capitalizacao_documental_contemporanea.parquet',
       'v2_24_bruta': 'C:/Users/hcarr/OneDrive/Documentos/Mestrado/CIÊNCIAS E DADOS APLICADA/Trabalho Fama 3 Fatores/ff3_v2_24/variantes/contemporanea/dados/capitalizacao_documental.parquet'}
def fim_mes(am):
    y, m = int(am[:4]), int(am[5:7]); return date.fromordinal(date(y + m // 12, m % 12 + 1, 1).toordinal() - 1).isoformat()
def mais(d, meses):
    y, m = int(d[:4]), int(d[5:7]) - 1 + meses; return f'{y + m // 12:04d}-{m % 12 + 1:02d}{d[7:]}'
aum = pl.read_csv(S / 'aumentos_fre_17_2.csv', infer_schema_length=0).with_columns(c('quantidade').cast(float))
hom = (pl.read_csv(S / 'ipe_aumento_homologacao.csv', infer_schema_length=0).filter(c('homologacao') == 'true')
         .select('company_id', 'referencia').group_by('company_id').agg(c('referencia').sort()))
H = {r['company_id']: r['referencia'] for r in hom.iter_rows(named=True)}
out = []
for n, p in TAB.items():
    t = (pl.read_parquet(p, columns=['company_id', 'ano_mes', 'finalidade', 'q_ON', 'q_PN_total'])
           .filter(c('finalidade').is_in(['mensal', 'dezembro_formacao'])).with_columns(q=c('q_ON').fill_null(0) + c('q_PN_total').fill_null(0))
           .with_columns(fim=c('ano_mes').map_elements(fim_mes, return_dtype=pl.String)))
    por = {k[0]: g.sort('fim') for k, g in t.group_by('company_id')}
    for a in aum.iter_rows(named=True):
        g = por.get(a['company_id'])
        if g is None: continue
        d = a['deliberacao']; hs = [x for x in H.get(a['company_id'], []) if d <= x <= mais(d, 18)]
        h = hs[0] if hs else d
        for fin in ('mensal', 'dezembro_formacao'):
            gf = g.filter(c('finalidade') == fin); ant = gf.filter(c('fim') < d)
            if not ant.height: continue
            q0 = ant['q'][-1]
            if q0 <= 0 or a['quantidade'] < 0.01 * q0: continue
            for r in gf.filter((c('fim') >= h) & (c('fim') <= mais(h, 12))).iter_rows(named=True):
                if r['q'] >= q0 + 0.5 * a['quantidade']: break
                out.append({'tabela': n, 'company_id': a['company_id'], 'finalidade': fin, 'ano_mes': r['ano_mes'], 'q': r['q'], 'q_antes': q0,
                            'deliberacao': d, 'quantidade_aumento': a['quantidade'], 'tipo': a['tipo'], 'h': h, 'h_fonte': 'ipe_homolog' if hs else 'deliberacao',
                            'rel': a['quantidade'] / q0})
X = pl.DataFrame(out).unique(['tabela', 'company_id', 'finalidade', 'ano_mes'], keep='first').sort('company_id', 'finalidade', 'ano_mes', 'tabela')
X.write_csv(S / 'regra_a_inverso_triagem.csv')
ctl = {'BR_CVM_008605': ('2022-09', '2022-12'), 'BR_CVM_014605': ('2016-11', '2017-02'), 'BR_CVM_000094': ('2016-12', '2017-03')}
rec = {k: X.filter((c('company_id') == k) & (c('finalidade') == 'mensal') & (c('ano_mes') >= a) & (c('ano_mes') <= b) & (c('tabela') == 'v15_3'))['ano_mes'].to_list() for k, (a, b) in ctl.items()}
v = X.filter(c('tabela') == 'v15_3')
res = {'linhas_por_tabela': X.group_by('tabela').len().sort('tabela').rows(), 'eventos_v15_3': v.select('company_id', 'deliberacao').unique().height,
       'companhias_v15_3': v['company_id'].n_unique(), 'por_fonte_h_v15_3': v.group_by('h_fonte').len().sort('h_fonte').rows(),
       'materiais_10pct_v15_3': v.filter(c('rel') >= 0.10).select('company_id', 'deliberacao').unique().height, 'controles_recuperados': rec}
json.dump(res, open(S / 'regra_a_inverso_triagem.json', 'w', encoding='utf-8'), ensure_ascii=False, indent=1); print(json.dumps(res, ensure_ascii=False))
