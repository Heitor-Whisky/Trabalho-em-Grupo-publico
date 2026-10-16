"""E06 (d): Padtec (BR_CVM_018414), giro do ativo negativo nas formações 2017-06-30 e 2017-09-30.

O TTM da receita nas referências 2017-03-31 e 2017-06-30 soma a receita anual de 2016 já reapresentada
(DFP 63713, só operações continuadas) com o acumulado de 2017 e subtrai o acumulado de 2016 ORIGINAL
(ITR 56426 e 59194, base anterior à reapresentação). Reconstrói a conta a partir do painel v10g e grava
correcoes_valor.csv (NA com motivo). Somente leitura. Rodar da raiz do projeto.
"""
import json
from pathlib import Path

import polars as pl

ROOT = Path.cwd()
OUT = Path(__file__).resolve().parent
PANEL = ROOT / 'data/exports/v10g_20261003/painel_fundamentos.parquet'
META = ROOT / 'data/audits/didatico_v9_20261003/metadados_v10g.parquet'
BASE = ROOT / 'data/exports/mestrado_didatico_v9_20261003/base_principal.parquet'
CID = 'BR_CVM_018414'


def main():
    p = (pl.scan_parquet(PANEL).filter(pl.col('company_id') == CID, pl.col('reference_date').is_between(pl.lit('2015-12-31'), pl.lit('2017-12-31')))
         .select('reference_date', 'observation_document', 'knowledge_date', 'revenue_quarter', 'revenue_ttm', 'revenue_ttm__route_class',
                 'revenue_ytd_same_doc', 'revenue_ytd_same_doc_prior_year', 'revenue_ttm_restated', 'assets', 'assets_average', 'asset_turnover_ttm')
         .collect().sort('reference_date'))
    p.write_csv(OUT / 'painel_padtec_2015_2017.csv')
    r = {x['reference_date']: x for x in p.to_dicts()}
    anual16 = r['2016-12-31']['revenue_ytd_same_doc']            # DFP 63713, 2016 reapresentado
    comp15_reap = r['2016-12-31']['revenue_ytd_same_doc_prior_year']  # 2015 na DFP 2016
    anual15_orig = r['2015-12-31']['revenue_ytd_same_doc']        # DFP 54210 original
    linhas, contas = [], []
    for ref, ytd_orig_ref, form in [('2017-03-31', '2016-03-31', '2017-06-30'), ('2017-06-30', '2016-06-30', '2017-09-30')]:
        ytd17 = r[ref]['revenue_ytd_same_doc']
        ytd16_reap = r[ref]['revenue_ytd_same_doc_prior_year']
        ytd16_orig = r[ytd_orig_ref]['revenue_ytd_same_doc']
        ttm_misto = anual16 + ytd17 - ytd16_orig
        ttm_uma_base = anual16 + ytd17 - ytd16_reap
        giro_misto = ttm_misto / r[ref]['assets_average']
        contas.append({'reference_date': ref, 'formacao': form, 'receita_anual_2016_reapresentada_DFP63713': anual16,
                       'receita_acumulada_2017': ytd17, 'receita_acumulada_2016_original': ytd16_orig,
                       'documento_acumulado_2016_original': r[ytd_orig_ref]['observation_document'],
                       'receita_acumulada_2016_reapresentada_no_ITR_2017': ytd16_reap,
                       'ttm_painel': r[ref]['revenue_ttm'], 'ttm_recalculado_misto': ttm_misto, 'confere_painel': abs(ttm_misto - r[ref]['revenue_ttm']) < 1,
                       'ttm_uma_so_base_reapresentada': ttm_uma_base, 'revenue_ttm_restated_painel': r[ref]['revenue_ttm_restated'],
                       'ativo_medio': r[ref]['assets_average'], 'giro_painel': r[ref]['asset_turnover_ttm'], 'giro_recalculado': giro_misto})
        f = lambda x: f"{x:,.0f}".replace(',', '.')
        ev = (f"formação {form} (referência {ref}); revenue_ttm = {f(anual16)} (anual 2016 reapresentado, DFP 63713) + {f(ytd17)} "
              f"(acumulado 2017, doc {r[ref]['observation_document'].split('|')[-1]}) - {f(ytd16_orig)} (acumulado 2016 original, "
              f"doc {r[ytd_orig_ref]['observation_document'].split('|')[-1]}) = {f(ttm_misto)} (em R$); o mesmo acumulado 2016 reapresentado no ITR 2017 é "
              f"{f(ytd16_reap)}; comparativo 2015 na DFP 2016 = {f(comp15_reap)} contra {f(anual15_orig)} na DFP 2015 original; "
              f"asset_turnover_ttm = {f(ttm_misto)} / {f(r[ref]['assets_average'])} = {giro_misto:.6f}; numa só base (reapresentada) o TTM seria {f(ttm_uma_base)}")
        linhas.append({'company_id': CID, 'reference_date': ref, 'variable': 'asset_turnover_ttm', 'action': 'na',
                       'reason': 'TTM de receita mistura anual reapresentado (2016, só operações continuadas) com acumulado de 2016 na base original; giro negativo sem significado econômico',
                       'evidence': ev, 'formation_date': form, 'valor_original': r[ref]['asset_turnover_ttm'], 'evidence_available_date': r[ref]['knowledge_date']})
        linhas.append({'company_id': CID, 'reference_date': ref, 'variable': 'revenue_ttm', 'action': 'na',
                       'reason': 'operando do giro: mesma mistura de bases; receita TTM negativa',
                       'evidence': ev, 'formation_date': form, 'valor_original': r[ref]['revenue_ttm'], 'evidence_available_date': r[ref]['knowledge_date']})
    base = (pl.scan_parquet(BASE).filter(pl.col('company_id') == CID, pl.col('reference_date').is_in(['2016-12-31', '2017-03-31', '2017-06-30']))
            .select(pl.col('formation_date').cast(pl.Date).cast(pl.String), 'reference_date', 'revenue_ttm', 'asset_turnover_ttm', 'asset_turnover',
                    'asset_turnover_winsor', 'asset_turnover_winsor_w25').collect().sort('formation_date'))
    base.write_csv(OUT / 'base_v9_padtec.csv')
    pl.DataFrame(linhas).write_csv(OUT / 'correcoes_valor.csv')
    (OUT / 'aritmetica_padtec.json').write_text(json.dumps({'contas': contas, 'base_v9': base.to_dicts()}, ensure_ascii=False, indent=1, default=str), encoding='utf8')
    print(json.dumps(contas, ensure_ascii=False, indent=1, default=str))
    print(base)


if __name__ == '__main__':
    main()
