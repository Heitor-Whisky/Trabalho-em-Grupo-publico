"""Leitura (sem trava, sem baixar) sobre a tesouraria de 30% da 016705 e as tesourarias descartadas das outras 6 companhias dos descartes E5as.
Fontes: zips da CVM do corte 2.25 (ITR/DFP/FRE, só a última versão de cada documento), índice do IPE, tabelas do pacote _e5at (todas as versões que a cadeia leu).
Não imprime nomes de pessoas: do FRE 15.1 só sai a linha de tesouraria (e "outros")."""
import sys, io, zipfile, hashlib
from pathlib import Path
from datetime import date, timedelta
import polars as pl
sys.stdout.reconfigure(encoding='utf-8'); pl.Config.set_tbl_rows(300); pl.Config.set_tbl_cols(40); pl.Config.set_tbl_width_chars(400); pl.Config.set_fmt_str_lengths(110)
c = pl.col; INS, IPE, PB = Path(sys.argv[1]), Path(sys.argv[2]), Path(sys.argv[3])
sha = lambda p: hashlib.sha256(Path(p).read_bytes()).hexdigest()[:16]
def ler(zp, nome):
    with zipfile.ZipFile(zp) as z:
        if nome not in z.namelist(): return None
        return pl.read_csv(io.BytesIO(z.read(nome)), separator=';', encoding='latin1', infer_schema_length=0, quote_char=None, truncate_ragged_lines=True)
CNPJ = {'BR_CVM_016705': '02.217.319/0001-07'}
cad = pl.read_parquet(PB / 'dados/acoes_docs_emitidas.parquet').select('company_id').unique()
print('########## 1. 016705: BPP (2.03*) e DMPL nos dados abertos (última versão de cada documento)')
for tipo, anos in (('itr', (2023, 2024)), ('dfp', (2023,))):
    for a in anos:
        zp = INS / 'cvm' / tipo / f'{tipo}_cia_aberta_{a}.zip'
        idx = ler(zp, f'{tipo}_cia_aberta_{a}.csv').filter(c('CNPJ_CIA') == CNPJ['BR_CVM_016705'])
        print(f'\n== {zp.name} (sha256 {sha(zp)}…) documentos:', idx.select('DT_REFER', 'VERSAO', 'ID_DOC', 'DT_RECEB').rows())
        for dem in ('BPP_ind', 'BPP_con'):
            d = ler(zp, f'{tipo}_cia_aberta_{dem}_{a}.csv')
            if d is None: continue
            d = d.filter(c('CNPJ_CIA') == CNPJ['BR_CVM_016705'], c('CD_CONTA').str.starts_with('2.03'), c('ORDEM_EXERC') == 'ÚLTIMO')
            if d.height: print(f'-- {dem}:'); print(d.select('DT_REFER', 'VERSAO', 'CD_CONTA', 'DS_CONTA', 'VL_CONTA', 'ESCALA_MOEDA').sort('DT_REFER', 'CD_CONTA'))
        for dem in ('DMPL_ind', 'DMPL_con'):
            d = ler(zp, f'{tipo}_cia_aberta_{dem}_{a}.csv')
            if d is None: continue
            d = d.filter(c('CNPJ_CIA') == CNPJ['BR_CVM_016705'], c('ORDEM_EXERC') == 'ÚLTIMO', c('VL_CONTA').cast(pl.Float64, strict=False).fill_null(0) != 0)
            if d.height: print(f'-- {dem} (linhas com valor ≠ 0):'); print(d.select('DT_REFER', 'VERSAO', 'CD_CONTA', 'DS_CONTA', 'COLUNA_DF', 'VL_CONTA').sort('DT_REFER', 'CD_CONTA', 'COLUNA_DF'))
        cc = ler(zp, f'{tipo}_cia_aberta_composicao_capital_{a}.csv').filter(c('CNPJ_CIA') == CNPJ['BR_CVM_016705'])
        print('-- composicao_capital:'); print(cc.drop('CNPJ_CIA', 'DENOM_CIA'))
print('\n########## 2. 016705: tesouraria por documento, versão e entrega (tabelas do pacote _e5at = todas as versões lidas pela cadeia)')
for tab in ('cadeia_entradas_itr', 'acoes_docs_tesouraria', 'cadeia_entradas_tesouraria_fre', 'acoes_docs_arquivados', 'acoes_docs_tesouraria_fre_para_leitura', 'cadeia_entradas_descartes'):
    p = PB / 'dados' / f'{tab}.parquet'
    if not p.exists(): print(tab, 'não existe'); continue
    d = pl.read_parquet(p).filter(c('company_id') == 'BR_CVM_016705')
    if 'especie' in d.columns: d = d.filter(c('especie') == 'PN')
    cols = [k for k in ('tipo_doc', 'doc_id', 'versao', 'data_ref', 'data_pub', 'especie', 'emitidas', 'tesouraria', 'base_tesouraria', 'estado_tesouraria', 'conferencia_tesouraria_vizinhos',
                        'origem', 'decisao', 'causa_leitura', 'campos', 'evidencia_disponivel_desde') if k in d.columns]
    dd = d.select(cols)
    if 'data_ref' in cols: dd = dd.filter(c('data_ref').cast(pl.Utf8) >= '2022-12-31')
    print(f'-- {tab}: {dd.height} linhas'); print(dd.sort([k for k in ('data_pub', 'data_ref', 'doc_id') if k in cols]))
tt = pl.read_parquet(PB / 'dados/acoes_docs_tesouraria_temporal.parquet').filter(c('company_id') == 'BR_CVM_016705', c('especie') == 'PN', c('data_ref').cast(pl.Utf8) >= '2022-12-31')
print('-- acoes_docs_tesouraria_temporal (PN):'); print(tt.select('tipo_doc', 'doc_id', 'versao', 'data_ref', 'data_pub', 'tesouraria', 'estado_desde', 'estado_ate', *[k for k in ('estado_tesouraria',) if k in tt.columns]).sort('data_pub', 'doc_id', 'estado_desde'))
print('\n-- FRE 15.1 (posicao_acionaria), só linhas de tesouraria/outros, e movimentação de tesouraria (FRE de 2023 a 2026, última versão de cada)')
for a in (2023, 2024, 2025, 2026):
    zp = INS / 'fre' / f'fre_cia_aberta_{a}.zip'
    pa = ler(zp, f'fre_cia_aberta_posicao_acionaria_{a}.csv').filter(c('CNPJ_Companhia') == CNPJ['BR_CVM_016705'])
    t = pa.filter(c('Acionista').str.to_uppercase().str.contains('TESOURARIA|OUTROS|TOTAL'))
    keep = [k for k in pa.columns if any(s in k for s in ('ID_Documento', 'Versao', 'Data_Referencia', 'Acionista', 'Quantidade', 'Percentual', 'Data_Ultima'))]
    print(f'{zp.name} (sha256 {sha(zp)}…): posição acionária {pa.height} linhas; FRE {pa["ID_Documento"].unique().to_list()}; linhas tesouraria/outros/total:')
    print(t.select(keep))
    mv = ler(zp, f'fre_cia_aberta_valor_mobiliario_tesouraria_movimentacao_{a}.csv')
    if mv is not None:
        mv = mv.filter(c('CNPJ_Companhia') == CNPJ['BR_CVM_016705']); print('   movimentação de tesouraria:', mv.height); 
        if mv.height: print(mv.drop('CNPJ_Companhia', 'Nome_Companhia'))
    pr = ler(zp, f'fre_cia_aberta_plano_recompra_{a}.csv')
    if pr is not None:
        pr = pr.filter(c('CNPJ_Companhia') == CNPJ['BR_CVM_016705']); print('   plano de recompra:', pr.height)
        if pr.height: print(pr.drop('CNPJ_Companhia', 'Nome_Companhia'))
print('\n########## 3. 016705: índice do IPE 2023-2026 (todas as linhas)')
for a in (2023, 2024, 2025, 2026):
    zp = IPE / f'ipe_cia_aberta_{a}.zip'
    if not zp.exists(): continue
    d = ler(zp, f'ipe_cia_aberta_{a}.csv').filter(c('CNPJ_Companhia') == CNPJ['BR_CVM_016705'])
    print(f'{zp.name} (sha256 {sha(zp)}…): {d.height}')
    print(d.select('Protocolo_Entrega', 'Categoria', 'Tipo', 'Especie', 'Assunto', 'Data_Referencia', 'Data_Entrega', 'Tipo_Apresentacao').sort('Data_Entrega'))
print('\n########## 5. outras 6 companhias: IPE ±12 meses do documento descartado com assunto de tesouraria/recompra/cancelamento; FRE 15.1 linha de tesouraria')
casos = [('BR_CVM_004537', '2020-06-30', 2020), ('BR_CVM_005380', '2025-05-09', 2025), ('BR_CVM_021180', '2023-08-10', 2023), ('BR_CVM_022055', '2024-07-15', 2024),
         ('BR_CVM_025100', '2023-03-14', 2022), ('BR_CVM_025232', '2021-11-16', 2021)]
cnpj_de = {}
for cid, dt, anofre in casos:
    num = cid.split('_')[-1].lstrip('0')
    zp = INS / 'fre' / f'fre_cia_aberta_{anofre}.zip'
    g = ler(zp, f'fre_cia_aberta_{anofre}.csv')
    cn = g.filter(c('CD_CVM').str.strip_chars_start('0') == num)['CNPJ_CIA'].unique().to_list()
    print(f'\n=== {cid} (CNPJ {cn}), descartado entregue em {dt}')
    if not cn: continue
    d0 = date.fromisoformat(dt)
    for a in sorted({d0.year - 1, d0.year, d0.year + 1}):
        zi = IPE / f'ipe_cia_aberta_{a}.zip'
        if not zi.exists(): continue
        d = ler(zi, f'ipe_cia_aberta_{a}.csv').filter(c('CNPJ_Companhia').is_in(cn), c('Data_Entrega').str.to_date(strict=False).is_between(pl.lit(d0 - timedelta(days=365)), pl.lit(d0 + timedelta(days=365))),
                                                         pl.concat_str('Categoria', 'Tipo', 'Especie', 'Assunto', separator=' ', ignore_nulls=True).str.to_lowercase().str.contains('tesour|recompra|aquisi|cancel|alien|própria|propria'))
        if d.height: print(d.select('Protocolo_Entrega', 'Categoria', 'Tipo', 'Assunto', 'Data_Referencia', 'Data_Entrega').sort('Data_Entrega'))
    for a in sorted({anofre, d0.year}):
        zf = INS / 'fre' / f'fre_cia_aberta_{a}.zip'
        pa = ler(zf, f'fre_cia_aberta_posicao_acionaria_{a}.csv').filter(c('CNPJ_Companhia').is_in(cn), c('Acionista').str.to_uppercase().str.contains('TESOURARIA'))
        keep = [k for k in pa.columns if any(s in k for s in ('ID_Documento', 'Versao', 'Data_Referencia', 'Acionista', 'Quantidade_Acao', 'Data_Ultima'))]
        print(f'FRE {a} 15.1 tesouraria:', pa.select(keep).rows() if pa.height else 'nenhuma linha')
        mv = ler(zf, f'fre_cia_aberta_valor_mobiliario_tesouraria_movimentacao_{a}.csv')
        if mv is not None:
            mv = mv.filter(c('CNPJ_Companhia').is_in(cn))
            if mv.height: print(f'FRE {a} movimentação de tesouraria:'); print(mv.drop('CNPJ_Companhia', 'Nome_Companhia'))
