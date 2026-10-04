"""E06 (b): Tenda, documento 125703 tipado como 'DFP 2023-03-31'.

Evidência mecânica a partir dos dados abertos da CVM (cópias locais, somente leitura):
- índice dfp_cia_aberta_2023.csv / itr_cia_aberta_2023.csv: 125703 (DFP, DT_REFER 2023-03-31) e
  125713 (ITR, DT_REFER 2023-03-31), ambos recebidos em 2023-05-03;
- comparação conta a conta: coluna ÚLTIMO do 125703 x coluna ÚLTIMO do ITR 125713 (1T23) e
  coluna PENÚLTIMO do 125703 x coluna ÚLTIMO da DFP 2022 (124040);
- parecer/relatório do auditor arquivado com cada protocolo (dfp/itr_cia_aberta_parecer_2023.csv);
- efeito no painel/base v9 (inferência do exercício fiscal e escolha do documento).
Rodar da raiz do projeto.
"""
import io
import json
import zipfile
from decimal import Decimal
from pathlib import Path

import polars as pl

ROOT = Path.cwd()
OUT = Path(__file__).resolve().parent
Z = {
    'dfp2023': ROOT / 'data/raw/cvm/dfp/dfp_cia_aberta_2023.zip',
    'itr2023': ROOT / 'data/raw/cvm/itr/itr_cia_aberta_2023.zip',
    'dfp2022': ROOT / 'data/research/round3/raw/dfp_cia_aberta_2022.zip',
}
CD = '021148'
STATEMENTS = ['BPA', 'BPP', 'DRE', 'DRA', 'DFC_MI', 'DFC_MD', 'DVA', 'DMPL']


def read_csv(zf, name):
    with zf.open(name) as f:
        raw = f.read()
    return pl.read_csv(io.BytesIO(raw), separator=';', encoding='latin1', infer_schema_length=0, quote_char='"')


def doc_rows(zkey, kind, year, refer):
    zf = zipfile.ZipFile(Z[zkey])
    frames = []
    for st in STATEMENTS:
        for scope in ['con', 'ind']:
            name = f'{kind}_cia_aberta_{st}_{scope}_{year}.csv'
            if name not in zf.namelist():
                continue
            df = read_csv(zf, name).filter((pl.col('CD_CVM') == CD) & (pl.col('DT_REFER') == refer))
            if df.height == 0:
                continue
            if 'COLUNA_DF' not in df.columns:
                df = df.with_columns(pl.lit(None, pl.String).alias('COLUNA_DF'))
            if 'DT_INI_EXERC' not in df.columns:
                df = df.with_columns(pl.lit(None, pl.String).alias('DT_INI_EXERC'))
            frames.append(df.select(pl.lit(st).alias('quadro'), pl.lit(scope).alias('escopo'), 'VERSAO', 'ORDEM_EXERC',
                                    'DT_INI_EXERC', 'DT_FIM_EXERC', 'CD_CONTA', 'DS_CONTA', 'COLUNA_DF', 'ESCALA_MOEDA', 'VL_CONTA'))
    return pl.concat(frames, how='vertical')


def index_rows(zkey, kind, year):
    zf = zipfile.ZipFile(Z[zkey])
    return read_csv(zf, f'{kind}_cia_aberta_{year}.csv').filter(pl.col('CD_CVM') == CD)


def parecer(zkey, kind, year, refer):
    import csv
    zf = zipfile.ZipFile(Z[zkey])
    name = f'{kind}_cia_aberta_parecer_{year}.csv'
    with zf.open(name) as f:
        text = f.read().decode('latin1')
    rows = list(csv.DictReader(io.StringIO(text, newline=''), delimiter=';'))
    rows = [r for r in rows if r.get('CD_CVM') == CD and r.get('DT_REFER') == refer]
    return pl.DataFrame(rows, schema={k: pl.String for k in (rows[0].keys() if rows else ['CD_CVM'])})


def compare(a, b, label):
    key = ['quadro', 'escopo', 'DT_INI_EXERC', 'DT_FIM_EXERC', 'CD_CONTA', 'COLUNA_DF']
    j = a.join(b, on=key, how='full', suffix='_b', nulls_equal=True, coalesce=True)
    def dec(x):
        return Decimal(x) if x not in (None, '') else None
    eq = [dec(x) == dec(y) if (x is not None and y is not None) else None for x, y in zip(j['VL_CONTA'], j['VL_CONTA_b'])]
    j = j.with_columns(pl.Series('igual', eq, dtype=pl.Boolean))
    summary = (j.group_by('quadro', 'escopo').agg(
        pl.len().alias('linhas'), pl.col('igual').eq(True).sum().alias('iguais'), pl.col('igual').eq(False).sum().alias('diferentes'),
        pl.col('VL_CONTA').is_null().sum().alias('so_no_segundo'), pl.col('VL_CONTA_b').is_null().sum().alias('so_no_primeiro'))
        .sort('quadro', 'escopo').with_columns(pl.lit(label).alias('comparacao')))
    return j.with_columns(pl.lit(label).alias('comparacao')), summary


def main():
    idx = pl.concat([index_rows('dfp2023', 'dfp', 2023), index_rows('itr2023', 'itr', 2023), index_rows('dfp2022', 'dfp', 2022)], how='diagonal')
    idx = idx.filter(pl.col('DT_REFER').is_in(['2022-12-31', '2023-03-31']))
    idx.write_csv(OUT / 'indice_cvm_tenda_2022_2023.csv')

    d125703 = doc_rows('dfp2023', 'dfp', 2023, '2023-03-31')
    i125713 = doc_rows('itr2023', 'itr', 2023, '2023-03-31')
    d124040 = doc_rows('dfp2022', 'dfp', 2022, '2022-12-31')
    janelas = (pl.concat([d125703.with_columns(pl.lit('125703 (DFP 2023-03-31)').alias('documento')),
                          i125713.with_columns(pl.lit('125713 (ITR 2023-03-31)').alias('documento')),
                          d124040.with_columns(pl.lit('124040 (DFP 2022-12-31)').alias('documento'))])
               .group_by('documento', 'quadro', 'ORDEM_EXERC', 'DT_INI_EXERC', 'DT_FIM_EXERC').agg(pl.len().alias('linhas'))
               .sort('documento', 'quadro', 'ORDEM_EXERC', 'DT_FIM_EXERC'))
    janelas.write_csv(OUT / 'janelas_por_documento.csv')

    ult_703 = d125703.filter(~pl.col('ORDEM_EXERC').str.contains('PEN'))
    pen_703 = d125703.filter(pl.col('ORDEM_EXERC').str.contains('PEN'))
    ult_713 = i125713.filter(~pl.col('ORDEM_EXERC').str.contains('PEN'))
    ult_040 = d124040.filter(~pl.col('ORDEM_EXERC').str.contains('PEN'))
    j1, s1 = compare(ult_703, ult_713, '125703 ÚLTIMO x 125713 ÚLTIMO (1T23)')
    j2, s2 = compare(pen_703, ult_040, '125703 PENÚLTIMO x 124040 ÚLTIMO (exercício 2022)')
    pl.concat([s1, s2]).write_csv(OUT / 'comparacao_resumo.csv')
    pl.concat([j1, j2], how='diagonal').write_csv(OUT / 'comparacao_conta_a_conta.csv')

    par = pl.concat([parecer('dfp2023', 'dfp', 2023, '2023-03-31').with_columns(pl.lit('dfp_cia_aberta_parecer_2023.csv').alias('arquivo')),
                     parecer('itr2023', 'itr', 2023, '2023-03-31').with_columns(pl.lit('itr_cia_aberta_parecer_2023.csv').alias('arquivo'))], how='diagonal')
    # parecer: sem linhas para 2023-03-31 nos arquivos de parecer da CVM (não gravado)

    # Efeito na base v9 e no painel (somente leitura)
    obs = (pl.scan_parquet(ROOT / 'data/exports/mestrado_didatico_v9_20261003/observacoes_auditadas.parquet')
           .filter(pl.col('company_id') == 'BR_CVM_021148', pl.col('reference_date').is_between(pl.lit('2022-12-31'), pl.lit('2023-12-31')))
           .select('reference_date', pl.col('formation_date').cast(pl.Date), 'observation_document', 'included_main', 'primary_exclusion',
                   pl.col('exclusion_reasons').list.join(';'), 'revenue_ytd_same_doc', 'revenue_ytd_same_doc_prior_year', 'revenue_growth_pct',
                   'revenue_growth_months', 'revenue_growth_comparative_months', 'revenue_growth_expected_months', 'revenue_growth_period_irregular',
                   'assets_prior_year_at_current_cutoff', 'assets_average', 'roa_pct', 'asset_turnover')
           .collect().sort('formation_date'))
    # Crescimento acumulado no ano civil, pelo próprio ITR (mesmo documento), para comparação
    cand = (pl.scan_parquet(ROOT / 'data/audits/v10g_20261003/current_candidate_accounts_v10g.parquet')
            .filter(pl.col('company_id') == 'BR_CVM_021148', pl.col('statement_type') == 'DRE', pl.col('account_code') == '3.01',
                    pl.col('consolidated'), pl.col('document_id').is_in(['125713', '129678', '132126', '125703']))
            .select('document_key', 'exercise_order', 'start_date', 'end_date', pl.col('analytic_value').cast(pl.Float64)).collect()
            .sort('document_key', 'end_date', 'start_date'))
    cand.write_csv(OUT / 'receita_consolidada_documentos_2023.csv')
    def val(doc, s, e):
        x = cand.filter(pl.col('document_key').str.ends_with('|' + doc), pl.col('start_date') == s, pl.col('end_date') == e)
        return x['analytic_value'][0] if x.height else None
    calendario = []
    for ref, doc, cur, pri in [('2023-03-31', '125713', ('2023-01-01', '2023-03-31'), ('2022-01-01', '2022-03-31')),
                               ('2023-06-30', '129678', ('2023-01-01', '2023-06-30'), ('2022-01-01', '2022-06-30')),
                               ('2023-09-30', '132126', ('2023-01-01', '2023-09-30'), ('2022-01-01', '2022-09-30'))]:
        a, b = val(doc, *cur), val(doc, *pri)
        calendario.append({'reference_date': ref, 'documento': doc, 'janela_atual': '..'.join(cur), 'janela_comparativa': '..'.join(pri),
                           'receita_atual': a, 'receita_comparativa': b, 'crescimento_ytd_civil_pct': (a / b - 1) * 100 if a and b else None,
                           'meses': int(cur[1][5:7])})
    cal = pl.DataFrame(calendario)
    cal.write_csv(OUT / 'crescimento_ytd_civil_esperado.csv')
    obs.write_csv(OUT / 'efeito_base_v9.csv')

    # DFC: o formulário DFP e o ITR ordenam as linhas de forma diferente; compara-se o multiconjunto de valores
    dfc = []
    for scope in ['con', 'ind']:
        a = sorted(Decimal(v) for v in ult_703.filter((pl.col('quadro') == 'DFC_MI') & (pl.col('escopo') == scope))['VL_CONTA'] if Decimal(v) != 0)
        b = sorted(Decimal(v) for v in ult_713.filter((pl.col('quadro') == 'DFC_MI') & (pl.col('escopo') == scope))['VL_CONTA'] if Decimal(v) != 0)
        dfc.append({'escopo': scope, 'valores_nao_nulos_125703': len(a), 'valores_nao_nulos_125713': len(b),
                    'multiconjunto_igual': a == b, 'somente_125703': [str(x) for x in sorted(set(a) - set(b))],
                    'somente_125713': [str(x) for x in sorted(set(b) - set(a))]})
    # Contas-chave
    chave = []
    for cod in ['3.01', '3.03', '3.05', '3.09', '3.11', '1', '2.03']:
        for scope in ['con', 'ind']:
            def pick(df, q):
                x = df.filter((pl.col('CD_CONTA') == cod) & (pl.col('escopo') == scope) & pl.col('quadro').is_in(q))
                return x['VL_CONTA'][0] if x.height else None
            q = ['BPA', 'BPP'] if cod in ('1', '2.03') else ['DRE']
            chave.append({'conta': cod, 'escopo': scope, '125703_ULTIMO': pick(ult_703, q), '125713_ULTIMO': pick(ult_713, q),
                          '125703_PENULTIMO': pick(pen_703, q), '124040_ULTIMO': pick(ult_040, q)})
    pl.DataFrame(chave).write_csv(OUT / 'contas_chave.csv')
    out = {'indice': idx.select('CATEG_DOC', 'DT_REFER', 'VERSAO', 'ID_DOC', 'DT_RECEB').to_dicts(),
           'dfc_multiconjunto': dfc, 'contas_chave': chave,
           'resumo_comparacao': pl.concat([s1, s2]).to_dicts(),
           'parecer_linhas': par.height,
           'crescimento_ytd_civil': cal.to_dicts()}
    (OUT / 'resumo_tenda.json').write_text(json.dumps(out, ensure_ascii=False, indent=1, default=str), encoding='utf8')
    print(json.dumps(out, ensure_ascii=False, indent=1, default=str)[:6000])


if __name__ == '__main__':
    main()
