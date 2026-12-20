"""E5w: FRE que mudam, valores exatos da Magnesita e, para a amostra (017671, 011592, 025399, 020745), a sequência de documentos de emitidas e
tesouraria em volta do documento e os eventos entre o balanço e a entrega. Uso: e5w_amostra.py <ligada> <saidas>"""
import sys; from pathlib import Path
import polars as pl
sys.stdout.reconfigure(encoding='utf-8'); c = pl.col; B = Path(sys.argv[1]) / 'dados'; O = Path(sys.argv[2])
pl.Config.set_tbl_formatting('ASCII_MARKDOWN'); pl.Config.set_tbl_cols(25); pl.Config.set_tbl_width_chars(400); pl.Config.set_tbl_rows(60); pl.Config.set_fmt_str_lengths(50)
d = pl.read_csv(O / 'posicoes_tesouraria_que_mudam.csv', infer_schema_length=0)
print('### FRE que mudam'); print(d.filter(c('tipo_doc') == 'FRE_tesouraria').select('company_id', 'doc_id', 'data_ref', 'tesouraria', 'base_tesouraria', 'base_tesouraria_lig', 'data_ref_efetiva', 'data_ref_efetiva_lig'))
m = pl.read_csv(O / 'magnesita.csv', infer_schema_length=0); print('### Magnesita'); print(m.select('finalidade', 'ano_mes', 'me_documental', 'me_documental_lig', 'tes_ON', 'tes_ON_lig'))
ev = [f for f in B.glob('*.parquet') if 'evento' in f.name.lower()]
print('### tabelas de eventos', [f.name for f in ev])
CASOS = {'BR_CVM_017671': ('2024-06-30', '2025-12-31'), 'BR_CVM_011592': ('2023-06-30', '2024-12-31'), 'BR_CVM_025399': ('2024-01-01', '2025-06-30'), 'BR_CVM_020745': ('2025-01-01', '2026-09-30')}
T = pl.read_parquet(B / 'acoes_docs_tesouraria.parquet'); E = pl.read_parquet(B / 'acoes_docs_emitidas.parquet')
for cid, (a, b) in CASOS.items():
    print(f'\n######## {cid} {a}..{b}')
    print('-- tesouraria'); print(T.filter(c('company_id') == cid, c('data_ref').cast(pl.String) >= a, c('data_ref').cast(pl.String) <= b).select('especie', 'tipo_doc', 'doc_id', 'versao', 'data_ref', 'data_pub', 'tesouraria', 'base_tesouraria', 'origem_base_tesouraria', 'data_ref_efetiva').sort('especie', 'data_ref', 'data_pub'))
    print('-- emitidas'); print(E.filter(c('company_id') == cid, c('data_ref').cast(pl.String) >= a, c('data_ref').cast(pl.String) <= b).select('especie', 'tipo_doc', 'doc_id', 'versao', 'data_ref', 'data_pub', 'emitidas', 'base_do_documento', 'data_ref_efetiva', 'ln_base_pre', 'ln_base_pos').sort('especie', 'data_ref', 'data_pub'))
    for f in ev:
        x = pl.read_parquet(f)
        if 'company_id' in x.columns:
            x = x.filter(c('company_id') == cid)
            dc = [k for k in x.columns if 'data' in k.lower()]
            if dc: x = x.filter(c(dc[0]).cast(pl.String) >= a, c(dc[0]).cast(pl.String) <= b)
            if x.height: print('--', f.name); print(x)
