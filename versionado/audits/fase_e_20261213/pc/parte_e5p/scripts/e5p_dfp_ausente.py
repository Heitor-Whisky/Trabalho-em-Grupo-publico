"""E5p: o ITR/DFP da data existe nos dados abertos da CVM? Procura as companhias das linhas NA nos zips de DFP e ITR já baixados (composição do capital e demonstrações). Só lê.
Uso: python -I e5p_dfp_ausente.py <pacote e5p> <pasta data/raw/cvm>"""
import csv, io, sys, zipfile; from pathlib import Path
import polars as pl
sys.stdout.reconfigure(encoding='utf-8'); c = pl.col; N, R = Path(sys.argv[1]), Path(sys.argv[2])
C = pl.read_parquet(N / 'camada_dados/dados/cvm_composicao.parquet')
print('cvm_composicao, linhas por documento e ano:', C.group_by(c('doc'), c('data_ref').cast(pl.String).str.slice(0, 4).alias('ano')).len().sort('doc', 'ano').rows())
alvo = {'006173': 2013, '011312': 2013, '014460': 2012, '020842': 2015, '020265': 2010, '020931': 2010, '021180': 2009, '020974': 2008}
for k, y in alvo.items():
    z = R / f'dfp/dfp_cia_aberta_{y}.zip'
    if not z.exists(): print(k, y, 'sem zip de DFP no PC'); continue
    with zipfile.ZipFile(z) as f:
        nomes = f.namelist(); comp = [n for n in nomes if 'composicao_capital' in n]; geral = f'dfp_cia_aberta_{y}.csv'
        def le(n): return list(csv.DictReader(io.TextIOWrapper(f.open(n), encoding='latin1'), delimiter=';'))
        g = [r for r in le(geral) if int(r['CD_CVM']) == int(k)] if geral in nomes else None
        cn = {r['CNPJ_CIA'] for r in g or []}; q = [r for n in comp for r in le(n) if r['CNPJ_CIA'] in cn]
        print(k, y, '| cadastro da DFP:', [(r['DT_REFER'], r['VERSAO'], r['DT_RECEB'], r['ID_DOC']) for r in g or []], '| composição:', comp and [(r['DT_REFER'], r['VERSAO'], r['QT_ACAO_ORDIN_CAP_INTEGR'], r['QT_ACAO_PREF_CAP_INTEGR'], r['QT_ACAO_ORDIN_TESOURO'], r['QT_ACAO_PREF_TESOURO']) for r in q])
T = pl.read_parquet(N / 'dados/acoes_docs_tesouraria.parquet').with_columns(mes=c('data_ref').dt.month(), ano=c('data_ref').dt.year())
print('companhias com tesouraria por ano: ano, DFP, ITR de setembro, com ITR de setembro e sem DFP de dezembro')
for y in range(2009, 2026):
    d = set(T.filter((c('tipo_doc') == 'DFP') & (c('ano') == y))['company_id']); i = set(T.filter((c('tipo_doc') == 'ITR') & (c('ano') == y) & (c('mes') == 9))['company_id']); print(y, len(d), len(i), len(i - d))
