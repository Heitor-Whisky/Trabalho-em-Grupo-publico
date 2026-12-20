"""E5r: documento de tesouraria usado na r3, na E5r e na E5o (regra da posição mais recente) nos meses das três conversões, e os ITR/FRE da ON do 017892.
Uso: e5r_evidencia.py <pasta dos pacotes> <saída da e5r>"""
import sys; from pathlib import Path
import polars as pl
sys.stdout.reconfigure(encoding='utf-8'); c = pl.col; B, O = Path(sys.argv[1]), Path(sys.argv[2]); J = {'BR_CVM_017892': ('2016-07', '2017-09'), 'BR_CVM_002429': ('2020-10', '2021-03'), 'BR_CVM_014826': ('2020-02', '2020-06')}; o = []
for n in ('r3', 'e5r', 'e5o'):
    d = pl.read_parquet(B / f'ff3_pacote_v2_25_{n}/dados/capitalizacao_documental.parquet')
    for cia, (i, f) in J.items(): o.append(d.filter((c('company_id') == cia) & (c('finalidade') == 'mensal') & (c('ano_mes') >= i) & (c('ano_mes') <= f)).select('company_id', 'ano_mes', rodada=pl.lit(n), valor='me_documental', tes_ON='tes_ON', tes_PN='tes_PN', doc_ON='tes_doc_ON', ref_ON='tes_ref_original_ON', estado_PN='estado_PN', superada_PN='tesouraria_superada_desconsiderada_PN', reclass='tesouraria_classe_extinta_reclassificada'))
d = pl.concat([x.cast({k: pl.String for k in ('reclass', 'superada_PN', 'doc_ON')}) for x in o]).sort('company_id', 'ano_mes', 'rodada'); d.write_csv(O / 'evidencia_tesouraria.csv')
for r in d.rows(): print(r[0][-6:], *r[1:])
t = pl.read_parquet(B / 'ff3_pacote_v2_25_e5p/dados/acoes_docs_tesouraria.parquet').filter((c('company_id') == 'BR_CVM_017892') & (c('especie') == 'ON') & (c('data_ref') >= pl.date(2015, 12, 1)) & (c('data_ref') <= pl.date(2017, 9, 30)) & c('tipo_doc').is_in(['ITR', 'DFP'])); print([tuple(map(str, r)) for r in t.select('tipo_doc', 'doc_id', 'data_ref', 'data_pub', 'tesouraria').sort('data_ref').rows()])
