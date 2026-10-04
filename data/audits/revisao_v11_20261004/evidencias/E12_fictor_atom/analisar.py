"""E12 Fictor/Atom (CVM 015423): composição do resultado por exercício, setor por período, datas da cisão e
estimativa de linhas para o regime Atom recuperado por company_periods.

Só leitura de dados locais (sem rede); grava apenas em tabelas/ desta pasta.
Uso (da raiz do projeto): python data/audits/revisao_v11_20261004/evidencias/E12_fictor_atom/analisar.py

Insumos (leitura):
- data/research/round5/canonical/*.parquet: DRE e datas de entrega (versão sobrevivente nos dados abertos da CVM);
- data/research/cotahist_vista_v11_20261004/anos/COTAHIST_VISTA_<ano>.parquet: pregões de ATOM3/FICT3/ATED3/INET3;
- data/audits/formacao_v9_20261003/resultado/calendario.parquet: pregões da B3 usados pela formação v9;
- data/research/round14/resumo.json: fator de calibração da estimativa (base v8 real / estimativa nas 277).

Regra da estimativa: a mesma da round14 (reavaliar_60.py, função estimate), com o limite de idade da
demonstração de 200 dias (maximum_statement_age_days da formação e da preparação v9), presença >= 95% no ano
anterior com janela de negociação cobrindo o ano inteiro, maturidade de 4 datas elegíveis anteriores dentro do
período e o período restrito valendo para a data de formação e para a janela de retorno (até a data seguinte).
"""
from datetime import date, timedelta
from pathlib import Path
import hashlib, json

import polars as pl

from marketdata.services.universe_review import SAME_SECURITY_BDI, trading_windows, year_window

ROOT = Path.cwd()
PASTA = ROOT / 'data/audits/revisao_v11_20261004/evidencias/E12_fictor_atom'
SAIDA = PASTA / 'tabelas'
CANON = ROOT / 'data/research/round5/canonical'
COTA = ROOT / 'data/research/cotahist_vista_v11_20261004/anos'
CAL = ROOT / 'data/audits/formacao_v9_20261003/resultado/calendario.parquet'
RESUMO14 = ROOT / 'data/research/round14/resumo.json'
CID = 'BR_CVM_015423'
MAX_AGE, MIN_PRESENCE, MATURITY = 200, 0.95, 4
TICKERS = ['INET3', 'ATOM3', 'FICT3', 'FASA3', 'ATED3']

# Cenários de período (start = primeira data de formação admitida; end = último dia que a janela de retorno pode alcançar)
CENARIOS = {
    'proposta_2020-06-30_2024-12-10': ('2020-06-30', '2024-12-10', MAX_AGE),
    'inicio_tarefa_2018-06-30_2024-12-10': ('2018-06-30', '2024-12-10', MAX_AGE),
    'regime_atom_inteiro_2017-03-31_2024-12-10': ('2017-03-31', '2024-12-10', MAX_AGE),
    'proposta_sem_limite_de_idade': ('2020-06-30', '2024-12-10', None),
    'inicio_tarefa_sem_limite_de_idade': ('2018-06-30', '2024-12-10', None),
}


def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def dre():
    """Linhas da DRE (exercício corrente, acumulado do ano) da 015423, 2016 em diante."""
    d = (pl.scan_parquet(CANON / '*.parquet')
         .filter((pl.col('company_id') == CID) & pl.col('statement_type').str.contains('DRE')
                 & (pl.col('exercise_order') == 'ÚLTIMO') & (pl.col('reference_date') >= '2016-12-31'))
         .select('document_type', 'reference_date', 'filing_version', 'filing_date', 'consolidated', 'account_code',
                 'account_name', 'start_date', 'end_date', pl.col('value_original_canonical').cast(pl.Float64).alias('v'))
         .collect())
    # acumulado do ano: início em 1º de janeiro do ano de referência
    return d.filter(pl.col('start_date') == pl.col('reference_date').str.slice(0, 4) + '-01-01')


def composicao(d):
    linhas = []
    for (tipo, ref, ver, filed), g in d.group_by(['document_type', 'reference_date', 'filing_version', 'filing_date']):
        for escopo in (True, False):
            h = g.filter(pl.col('consolidated') == escopo)
            if h.is_empty():
                continue
            def conta(code):
                x = h.filter(pl.col('account_code') == code)['v']
                return float(x[0]) if len(x) else None
            cap = h.filter(pl.col('account_name').str.contains(r'(?i)(ganho|perda).*capital'))
            cg_fora = float(cap.filter(pl.col('account_code').str.starts_with('3.06.02'))['v'].sum()) if cap.height else 0.0
            cg_dentro = float(cap.filter(pl.col('account_code').str.starts_with('3.06.01'))['v'].sum()) if cap.height else 0.0
            rv, rf = conta('3.01'), conta('3.06.01')
            total = (rv or 0) + max(rf or 0, 0) + max(cg_fora, 0)
            fin = max(rf or 0, 0) + max(cg_fora, 0)
            linhas.append(dict(documento=tipo, referencia=ref, versao=ver, entrega_cvm=str(filed)[:10], consolidado=escopo,
                               receita_venda_3_01=rv, receitas_financeiras_3_06_01=rf, ganhos_perdas_capital_em_3_06_02=cg_fora,
                               ganhos_perdas_capital_em_3_06_01=cg_dentro, resultado_financeiro_3_06=conta('3.06'),
                               operacoes_descontinuadas_3_10=conta('3.10'), lucro_3_11=conta('3.11'),
                               receita_total_considerada=total,
                               participacao_financeira=round(fin / total, 4) if total > 0 else None))
    c = pl.DataFrame(linhas, infer_schema_length=None).sort('referencia', 'documento', 'consolidado', descending=[False, False, True])
    # escopo usado: consolidado quando existe receita consolidada (3.01 não nula); senão, individual
    usado = (c.with_columns(pl.col('receita_venda_3_01').is_not_null().alias('_tem'))
             .sort('referencia', 'documento', '_tem', 'consolidado', descending=[False, False, True, True])
             .unique(['documento', 'referencia'], keep='first', maintain_order=True).drop('_tem'))
    usado = usado.with_columns(
        pl.when(pl.col('participacao_financeira').is_null()).then(pl.lit('sem_receita'))
        .when(pl.col('participacao_financeira') > 0.5).then(pl.lit('financeira'))
        .otherwise(pl.lit('nao_financeira')).alias('classe_pela_regra'))
    return c, usado


def documentos():
    d = (pl.scan_parquet(CANON / '*.parquet').filter(pl.col('company_id') == CID)
         .select('document_type', 'reference_date', 'filing_version', 'filing_date').unique().collect())
    d = d.with_columns(pl.col('reference_date').str.to_date(), pl.col('filing_date').str.slice(0, 10).str.to_date())
    return d.group_by('document_type', 'reference_date', 'filing_version').agg(pl.col('filing_date').min()).sort('reference_date', 'document_type')


def lucro_por_documento(d):
    """3.11 presente (consolidado ou individual) em cada documento."""
    x = d.filter(pl.col('account_code') == '3.11').group_by('document_type', 'reference_date').agg(
        pl.col('v').is_not_null().any().alias('lucro_presente'))
    return {(r['document_type'], r['reference_date']): r['lucro_presente'] for r in x.iter_rows(named=True)}


def cotacoes():
    q = (pl.scan_parquet(COTA / 'COTAHIST_VISTA_*.parquet')
         .filter(pl.col('ticker').is_in(TICKERS) & (pl.col('market_type_code') == '010'))
         .select('ticker', 'isin', pl.col('date').str.slice(0, 10).str.to_date(), pl.col('bdi_code').alias('bdi'),
                 'close_per_unit', 'trades_count', 'volume', 'dist_number')
         .collect())
    return q


def formation_dates():
    out, y, q = [], 2011, 2
    while (y, q) <= (2026, 2):
        m = 3 * q
        out.append(date(y, m, 30 if m in (6, 9) else 31))
        y, q = (y + 1, 1) if q == 4 else (y, q + 1)
    return out


def estimar(docs, quotes, cal, start, end, max_age, lucro):
    """Estimativa por data (mesma regra da round14), só para a 015423 e só com ATOM3/FICT3 (ON)."""
    same = quotes.filter(pl.col('bdi').is_in(list(SAME_SECURITY_BDI)) & pl.col('ticker').is_in(['ATOM3', 'FICT3']))
    wins = trading_windows(same.select('ticker', 'isin', 'date'), keys=('ticker', 'isin'))
    traded = {k: set(g['date'].to_list()) for k, g in same.group_by(['ticker', 'isin'])}
    special = {k: set(g['date'].to_list()) for k, g in same.filter(pl.col('bdi') != '02').group_by(['ticker', 'isin'])}
    w = {}
    for r in wins.iter_rows(named=True):
        w.setdefault((r['ticker'], r['isin']), []).append((r['start'], r['end']))
    known = sorted(zip(docs['filing_date'].to_list(), docs['reference_date'].to_list(), docs['document_type'].to_list()))
    dates = formation_dates()
    rows, before = [], 0
    for i, d in enumerate(dates):
        exit_day = dates[i + 1] if i + 1 < len(dates) else d + timedelta(days=92)
        inside = (start is None or date.fromisoformat(start) <= d) and (end is None or exit_day <= date.fromisoformat(end))
        refs = [(ref, tp) for filed, ref, tp in known if filed <= d and 0 <= (d - ref).days and (max_age is None or (d - ref).days <= max_age)]
        ref, tp = max(refs) if refs else (None, None)
        statement = bool(refs)
        s0, s1 = year_window(d)
        expected = [x for x in cal if s0 <= x <= s1]
        liquid, best, sp, tick = False, None, None, None
        for k, iv in w.items():
            if not any(a <= s0 and b >= s1 for a, b in iv):
                continue
            hits = traded.get(k, set())
            p = sum(x in hits for x in expected) / len(expected) if expected else None
            best = p if best is None or (p is not None and p > best) else best
            if p is not None and p >= MIN_PRESENCE:
                liquid, tick = True, k[0]
                sp = sum(x in special.get(k, set()) for x in expected)
                break
        has_profit = bool(ref is not None and lucro.get((tp, str(ref)), False))
        eligible = inside and statement and liquid and has_profit
        mature = eligible and before >= MATURITY
        rows.append(dict(data_formacao=d, saida_janela=exit_day, dentro_do_periodo=inside, documento_mais_recente=tp,
                         referencia_mais_recente=ref, idade_dias=(d - ref).days if ref else None, demonstracao=statement,
                         lucro_presente=has_profit, papel=tick, presenca_ano_anterior=round(best, 4) if best is not None else None,
                         liquido=liquid, pregoes_situacao_especial=sp, elegivel=eligible, madura=mature))
        before += eligible
    return pl.DataFrame(rows, infer_schema_length=None)


def main():
    SAIDA.mkdir(exist_ok=True)
    d = dre()
    todas, usado = composicao(d)
    todas.write_csv(SAIDA / 'dre_composicao_todos_escopos.csv')
    anual = usado.filter((pl.col('documento') == 'DFP') | (pl.col('referencia') == '2024-09-30'))
    anual.write_csv(SAIDA / 'composicao_resultado_anual.csv')
    usado.filter(pl.col('documento') == 'ITR').write_csv(SAIDA / 'composicao_resultado_itr_acumulado.csv')

    docs = documentos()
    docs.write_csv(SAIDA / 'documentos_015423_entrega_cvm.csv')
    lucro = lucro_por_documento(d.with_columns())
    lucro = {(k[0], k[1]): v for k, v in lucro.items()}

    q = cotacoes()
    resumo_q = (q.group_by('ticker', 'isin', 'bdi').agg(pl.len().alias('pregoes'), pl.col('date').min().alias('primeiro'),
                                                       pl.col('date').max().alias('ultimo')).sort('primeiro'))
    resumo_q.write_csv(SAIDA / 'pregoes_tickers_cotahist.csv')
    evento = q.filter(pl.col('date').is_between(date(2024, 12, 2), date(2024, 12, 20))).sort('date', 'ticker')
    evento.write_csv(SAIDA / 'pregoes_em_torno_da_cisao.csv')

    cal = sorted(pl.read_parquet(CAL)['date'].to_list())
    fator = json.loads(RESUMO14.read_text(encoding='utf8'))['estimativa']['fator_de_calibracao']
    por_cenario, tabelas = [], []
    for nome, (start, end, max_age) in CENARIOS.items():
        e = estimar(docs, q, cal, start, end, max_age, lucro).with_columns(pl.lit(nome).alias('cenario'))
        tabelas.append(e)
        m = e.filter(pl.col('madura'))
        por_cenario.append(dict(cenario=nome, start=start, end=end, limite_idade_dias=max_age,
                                datas_no_periodo=int(e['dentro_do_periodo'].sum()),
                                datas_com_demonstracao_no_periodo=int((e['dentro_do_periodo'] & e['demonstracao']).sum()),
                                datas_elegiveis=int(e['elegivel'].sum()), linhas_estimadas_bruto=m.height,
                                linhas_estimadas_calibrado=round(m.height * fator, 1),
                                primeira_linha=str(m['data_formacao'].min()) if m.height else None,
                                ultima_linha=str(m['data_formacao'].max()) if m.height else None,
                                referencias_usadas=', '.join(sorted({str(x) for x in m['referencia_mais_recente'].to_list()}))))
    pl.concat(tabelas).write_csv(SAIDA / 'estimativa_linhas_por_data.csv')
    rc = pl.DataFrame(por_cenario)
    rc.write_csv(SAIDA / 'estimativa_linhas_resumo.csv')
    manifest = dict(insumos={str(p.relative_to(ROOT)): sha(p) for p in [CAL, RESUMO14]},
                    canonical=sorted({str(p.relative_to(ROOT)) for p in CANON.glob('*.parquet')}),
                    cotahist={str(p.relative_to(ROOT)): sha(p) for p in sorted(COTA.glob('COTAHIST_VISTA_*.parquet'))},
                    fator_de_calibracao_round14=fator, codigo=sha(Path(__file__)))
    (SAIDA / 'manifest_analise.json').write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding='utf8')
    with pl.Config(tbl_rows=100, tbl_cols=30, tbl_width_chars=250, fmt_str_lengths=60):
        print(anual.select('documento', 'referencia', 'versao', 'entrega_cvm', 'consolidado', 'receita_venda_3_01',
                           'receitas_financeiras_3_06_01', 'ganhos_perdas_capital_em_3_06_02', 'lucro_3_11',
                           'participacao_financeira', 'classe_pela_regra'))
        print(usado.filter(pl.col('documento') == 'ITR').select('referencia', 'entrega_cvm', 'consolidado', 'receita_venda_3_01',
                                                               'receitas_financeiras_3_06_01', 'ganhos_perdas_capital_em_3_06_02',
                                                               'lucro_3_11', 'participacao_financeira', 'classe_pela_regra'))
        print(rc)


if __name__ == '__main__':
    main()
