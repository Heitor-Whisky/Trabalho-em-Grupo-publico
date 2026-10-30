"""Configurable, local-only preparation of an estimation sample from a frozen panel.

Does not extract accounts, repair prices, estimate return regressions or choose
features using significance. Original panel values remain in the audit table.

Optional keys of the v9 review, each absent by default (earlier configurations reproduce their
outputs): winsorization.population, maturity_basis, return_timing_columns, inputs.window_alerts
(+ window_alerts), revenue_growth_period (+ inputs.documents), company_coverage, company_periods (v11: optional documented sector of the period, used before the macro-sector)
and recovered_company.

Optional keys of the v11 review, also absent by default: feature_knowledge ("available_by_signal":
a regressor counts as known when every component is available on or before the signal date, whatever
the mark at the statement's own cutoff), winsorization.admissible_only and winsorization.na_inadmissible
(bounds and exported winsorized values only from admissible values), inputs.value_corrections
(documented NA corrections, never imputation), inputs.comparability_alerts (+ comparability_alerts),
minimum_observation_scenarios and statement_fallback (inputs.fallback_panel; rules R1/R2 as scenarios).
A panel whose return corrections carry suspensions (return_suspension_<h>m) gets the return step
return_suspended.

Optional key of v11.3.1, absent by default: dictionary_fixes = true (winsorized copies take the unit of their original variable
instead of "pontos percentuais"; company_flags columns are described by their own explanation instead of the window-alert text).

Optional keys of v12, absent by default (earlier configurations reproduce their outputs):
- market_columns: {column: date column or null} panel columns measured on the market at formation (formation_panel market_signals:
  market value, momentum, betas), without accounting lineage. A feature dependency listed there is read from the panel only: its
  availability is the date column (null: known at the signal by construction, e.g. betas estimated up to the month before the
  formation) and it has no scope; it never enters the lineage metadata;
- transform "ratio": source / denominator with a positive denominator (e.g. book-to-market = equity / market value), not in percent;
  v12.3 feature key ``positive_numerator`` (false by default): the value is also missing when the source is not positive (book-to-market
  missing with equity <= 0, the Fama-French convention);
- extra_row_scenarios.fixed_rows: [{"label", "note", "rows": [{"company_id", "formation_date", "return_pct"}]}] documented
  observations added in a scenario with the scenario's return (e.g. a suspended window at its observed price-only return).
  extra_row_scenarios.replaced_rows (v17, same shape): rows that stay in the main sample with a documented alternative return; their
  table rows carry replaces_main_row and their line of sensibilidade has replaced_rows.

Optional key of v12.4, absent by default: diagnostic_labels = "v12.4": the exclusion step no_listed_candidate (no listed instrument in
the lineage at the date) is split from invalid_liquidity_timing, which it used to be counted as, and endpoint_not_observed says that the
B3 trades are checked too when the formation uses endpoint_b3_trades. The rows removed are the same; only the labels change.
diagnostic_labels = "v13" does the same and also splits liquidity_unavailable_or_below_threshold by the formation's selection reason:
no_provider_price_series (no price series of the instrument at the provider: an unavailable instrument, not an absence of trades),
liquidity_history_incomplete (the liquidity window is not complete) and liquidity_below_threshold (presence or coverage below the
minimum, or unknown). Same rows, same order of the steps. diagnostic_labels = "v14": as "v13", with liquidity_history_incomplete
taken from the formation's selection_reason (history_incomplete) instead of the best candidate's full_history flag.

Optional key of v12.3, absent by default: sector_periods = [{"company_id", "start", "end", "sector", "sector_evidence"}], the sector of
a company over periods of formation dates by the predominance (> 50% of net revenue) of a segment in its statements, for the issuers
registered as "Emp. Adm. Part. - Sem Setor Principal"; several periods per company, applied after company_periods, no row removed.

Optional keys of v11.4 (data-quality marks; the main sample does not change), absent by default:
- quality_flags: flags (boolean marks per row, each with its scenario sem_<name> and a Gretl alias; rules in
  services/quality_flags.py), fca_sector (sector and macro-sector of the FCA in force at the formation date; inputs.fca_archives) and
  dividend_test_state (state of the v9 repeated-dividend test; inputs.v9_window_alerts and inputs.v9_returns). The scale flag
  reads inputs.scale_panel (painel_fundamentos.parquet);
- extra_row_scenarios: delisting (windows at the end of trading with an assumed return, needs company_coverage) and e10_bounds
  (suspended E10 subscription windows at their lower and upper bounds; inputs.e10_reconstructions), as rows added in a scenario
  (cenarios_linhas_adicionais and lines of sensibilidade with added_rows and mean_return_pct);
- dictionary_complete: dictionary rows for the metadata columns of documented regressors (suffix rules) and every exported column;
- csv_outputs: {"parquet_only": [...]} tables written only as Parquet (the large audit tables);
- quality_gate: true or {"require": true}: runs marketdata.validation.research_gate on the delivery (qualidade/), with the panel of
  inputs.scale_panel; with require, a failing check stops the delivery before it is published.

Optional key of v15.2, absent by default: dictionary_overrides ({variable: {field: text}}) replaces fields (definition, formula,
unit, limitation) of a dictionary entry already defined, by the program or the configuration, instead of adding a second entry for
the same variable; an override of an undefined variable or field fails.
Optional key of v15.5, absent by default: collinearity_sets ({set: [columns]}): colinearidade.csv with one VIF table per regressor
set, on the rows complete in that set, in levels, within the date and within the company (without it, the VIFs of every estimation
column after the dependent, the dependents of the alternative returns included).
Optional key of v15.5, absent by default: features[].inconsistent_flags (list of panel boolean columns): a finite value of the
regressor is marked not consistent with its components where any of these columns is true (revenue_growth_pct with
revenue_growth_period_irregular: a growth over periods of different lengths). As for any inconsistency, the value leaves the
complete_* sets that use the regressor and, with winsorization.na_inadmissible, its winsorized copy is NA.

Optional keys of v17, absent by default (the configuration of v16.2 reproduces its outputs):
- features[].checks with operation ttm_bridge (the TTM against its own bridge, D2): {"operation": "ttm_bridge", "target", "current", "comparative",
  "annual", "assets", "tolerance", "difference", optional "annual_input" and "flag"}. The bridge is current YTD + previous fiscal year -
  comparative YTD of the same document, so it needs the three quarters of a fiscal year ending in December (the year-end rows have no
  bridge: their TTM is the DFP, and a restated comparative would count as a divergence). ``annual`` is the panel column filled by
  execute with the column ``current`` of the company's December DFP of the previous year, read from inputs[annual_input] (without it, from the
  panel itself, which skips the statements no formation date used). ``difference`` is the column (target - bridge) / assets, a fraction
  of the assets; above ``tolerance`` in absolute value the value is not consistent with its components, as in the other checks, and
  ``flag`` names an optional boolean column with that mark. A missing operand is not a divergence;
- formation_known_date = true (needs return_timing_columns): column with the latest return_known_date of the sample rows of the same
  winsorization date, the population of the target's bounds (AI1): the date the winsorized target is known, not only its raw return;
- revenue_growth_period.review_starts = true (D10): a start typed on the eve of the fiscal year counts as its first day and a DFP is
  irregular only if the ITRs do not back it (``revenue_growth_start_reviewed`` marks the rows changed by the rule): the months of a DFP
  period take the expected value when the last ITR of the same fiscal year starts it on the fiscal start and its year-to-date revenue is
  positive and not above the DFP's. Starts confirmed by the ITRs themselves (a company formed during the year) stay irregular;
- transform log_ratio: ln(source / denominator) with both positive (ln_bm).

Optional key of v12.1, absent by default: maturity_predecessors (list of {company_id, predecessor}): with maturity_basis
formation_eligible (other maturity rules ignore it), a successor's row also counts its predecessor issuer's earlier formation-eligible dates (issuer identity, D1);
the rows that mature only that way carry maturity_via_predecessor (the scenario without them is the same configuration without the key).

Optional key of v12.2, absent by default: prior_eligible_count = true exports prior_eligible_formations, the count of earlier
formation-eligible dates of the company known at the formation (the maturity count), for history thresholds without ex post information.

Optional keys of the v11.2 review, absent by default: minimum_observation_scenarios.gretl_common (ready Gretl restrictions for the
minimum counted in the main sample and cut to the common one, and counted inside the common one) and gretl_restrictions_note
(comment lines at the top of restricoes_gretl.inp).

Optional keys of the v11.1 review, absent by default: inputs.row_flags (boolean marks per row, e.g.
documented accounting hypotheses, for scenario_flags; never exclude by themselves),
gretl_export.inadmissible_originals_as_na (inadmissible original regressor values exported as NA to
Gretl; base_principal keeps them with the admissibility mark; v15.5 gretl_export.source_columns_as_na, {raw column: regressor},
does the same for a raw source column exported next to a regressor, where the regressor is not known at the signal) and
overlap_report = "split" (shared
endpoints apart from strict overlaps of the return windows).
"""
from pathlib import Path
import argparse
import hashlib
import json
import math
import numpy as np
import pandas as pd
import polars as pl
from marketdata.services import quality_flags as qf
from marketdata.services.research_preparation import table
from marketdata.utils.code_identity import code_signature
from marketdata.utils.config_files import load_config_file
from marketdata.utils.files import begin_output, compute_file_sha256, compute_text_sha256, publish_output

KEY = ['company_id', 'reference_date']
LABELS = {
 'outside_reference_period':'Referência contábil fora do período configurado',
 'invalid_signal_date':'Data do sinal ausente ou anterior à referência',
 'ambiguous_reference':'Data contábil ambígua identificada na auditoria',
 'repeated_investment_window':'Mesma janela de retorno: mantida referência contábil mais recente',
 'another_signal_in_quarter':'Mais de um sinal no trimestre: mantida divulgação mais recente',
 'stale_statement':'Demonstração ultrapassa a defasagem máxima configurada',
 'liquidity_unavailable_or_below_threshold':'Presença ou cobertura de liquidez insuficiente/desconhecida',
 'instrument_or_return_unavailable':'Instrumento ou retorno tecnicamente indisponível',
 'invalid_prices_or_dates':'Extremos inválidos, datas incompatíveis ou vínculo fora da ocorrência',
 'b3_endpoint_not_observed':'Negócio B3 não observado em pelo menos um extremo',
 'missing_or_invalid_feature':'Regressora ausente ou transformação numericamente inválida',
 'feature_not_known_at_signal':'Regressora sem comprovação de disponibilidade até o sinal',
 'mixed_scope_feature':'Regressora utilizada mistura escopos individual/consolidado',
 'invalid_denominator':'Denominador necessário não positivo ou não finito',
 'invalid_liquidity_timing':'Data final da janela de liquidez ausente ou não anterior ao sinal',
 'inconsistent_feature_components':'Indicador canônico diverge dos componentes da definição configurada',
 'core_internal_gap_in_feature':'Variável configurada em lacuna interna da série (causa mapeada no painel)',
 'endpoint_not_observed':'Negociação não observada no provedor em pelo menos um extremo',
 'insufficient_prior_history':'Companhia ainda sem o mínimo de observações anteriores utilizáveis',
 'benchmark_unavailable':'Retorno do índice de referência indisponível na mesma janela',
 'fora_do_periodo_confiavel_da_companhia':'Data de formação ou janela de retorno fora do período confiável da companhia',
 'return_suspended':'Retorno da janela suspenso na revisão (evento sem ajuste confiável; linha mantida na auditoria)',
}
GAP_MODES = {'flag', 'exclude'}
# Steps that depend on the realized return; every other step uses information known at formation.
RETURN_STEPS = {'instrument_or_return_unavailable','benchmark_unavailable','invalid_prices_or_dates','endpoint_not_observed','b3_endpoint_not_observed','return_suspended'}
KNOWLEDGE_RULES = {'cutoff_and_signal','available_by_signal'}
RETURN_SOURCES = {'b3_cotahist_total_return':'B3 COTAHIST close with B3 cash and share events (total return)',
                  'documental_reconstruction':'Documented reconstruction: B3 COTAHIST closes and observed value of distributed assets or rights (total return)',
                  'opa_cash_exit':'Cash tender offer (OPA) price paid at delisting, held to the window exit; B3 COTAHIST entry',
                  'documental_code_succession':'Documented code succession inside the window: B3 COTAHIST entry on the old code, exit on the new code times the documented ratio, cash events added'}
LIQUIDITY_STEPS = {'invalid_liquidity_timing','liquidity_unavailable_or_below_threshold','no_listed_candidate',
                   'no_provider_price_series','liquidity_history_incomplete','liquidity_below_threshold'}
# v12.4 diagnostic_labels: separate "no listed instrument" from a liquidity window dated wrongly, and say what the endpoint test checks
V12_4_LABELS = {'no_listed_candidate':'Nenhum instrumento listado elegível na data (a linhagem da companhia não tem candidato válido); não é data de liquidez inválida',
                'endpoint_not_observed':'Negociação não observada em pelo menos um extremo, nem no provedor nem na B3 quando a formação usa endpoint_b3_trades'}
V13_LABELS = {'no_provider_price_series':'Instrumento sem série de preços no provedor na data (instrumento indisponível; não é ausência de negócios)',
              'liquidity_history_incomplete':'Janela de liquidez incompleta (histórico do instrumento menor que a janela exigida)',
              'liquidity_below_threshold':'Presença ou cobertura de liquidez abaixo do mínimo, ou desconhecida'}
MATURITY_STEP = 'insufficient_prior_history'
BRIDGE_MONTHS = (3,6,9)  # v17: reference months of a fiscal year ending in December with a TTM that crosses the year-end
MATURITY_BASES = {'usable_rows','formation_eligible'}
GROWTH_DEFAULTS = dict(current='revenue_ytd_same_doc',prior='revenue_ytd_same_doc_prior_year',growth='revenue_ytd_yoy_same_doc',assets='assets',
                       feature='revenue_growth_pct',small_base_annual_pct=1.0,extreme_high_pct=300.0,extreme_low_pct=-80.0,review_starts=False)
GROWTH_COLUMNS = ['revenue_growth_document','revenue_growth_months','revenue_growth_comparative_months','revenue_growth_expected_months',
                  'revenue_growth_period_irregular','revenue_growth_prior_base_assets_pct','revenue_growth_small_base','revenue_current_zero',
                  'revenue_growth_correction','same_statement_as_previous_date']
TIMING_COLUMNS = ['return_known_date','previous_window_exit_date','previous_window_known_at_formation','formation_is_trading_day']
GRETL_NAMES = {'janela_apos_cancelamento_registro':'janela_apos_cancel','return_known_date':'ret_known_date','previous_window_known_at_formation':'prev_window_known','formation_is_trading_day':'formation_trading_day',
               'recovered_company':'recovered','janela_com_alerta':'window_alert','revenue_growth_months':'growth_months',
               'revenue_growth_comparative_months':'growth_comp_months','revenue_growth_period_irregular':'growth_irregular',
               'revenue_growth_prior_base_assets_pct':'growth_base_assets','revenue_growth_small_base':'growth_small_base',
               'revenue_current_zero':'revenue_zero','same_statement_as_previous_date':'same_statement',
               'quebra_comparabilidade':'comp_break','quebra_comparabilidade_crescimento':'comp_break_growth',
               'quebra_comparabilidade_nivel':'comp_break_level','company_rows_main':'n_firm_main','company_rows_common':'n_firm_common',
               'statement_fallback_used':'stmt_fallback','entry_roll_sessions':'entry_roll','exit_roll_sessions':'exit_roll',
               'escopo_equivalente_b3':'escopo_eq_b3'}
COMPARABILITY_COLUMNS=['quebra_comparabilidade_crescimento','quebra_comparabilidade_nivel']
NEW_DICTIONARY = {
 'return_known_date':('Data em que o retorno da janela fica conhecido (saída)','data','Na janela expansiva, a data t só usa linhas com return_known_date ≤ formation_date(t).'),
 'formation_known_date':('Data em que o retorno winsorizado da formação fica conhecido','data','Maior return_known_date entre as linhas da amostra na mesma data de winsorização, as que fixam os limites do alvo; na janela expansiva, o alvo winsorizado só entra com formation_known_date ≤ formation_date(t).'),
 'previous_window_exit_date':('Saída da janela formada na data anterior','data','Primeiro pregão na data de formação ou depois dela.'),
 'previous_window_known_at_formation':('O retorno da janela anterior já é conhecido na data de formação','booleano','Falso quando a formação cai fora de pregão (todo 31/12 e fins de trimestre em fim de semana); nulo na primeira data.'),
 'formation_is_trading_day':('A data de formação é pregão','booleano','Em pregão, o retorno entre o fechamento da formação e o do pregão seguinte fica fora das duas janelas.'),
 'recovered_company':('Companhia recuperada na revisão do universo (round14)','booleano','Sem mapeamentos curados; ver o cenário sem_recuperadas.'),
 'janela_com_alerta':('Janela de retorno com algum alerta de fonte ou de provento','booleano','Alertas da tabela inputs.window_alerts; não exclui linhas (cenário sem_janelas_com_alerta).'),
 'revenue_growth_document':('Documento do qual vem a receita acumulada comparada','texto','Documento componente da linhagem ou, na falta, o da observação.'),
 'revenue_growth_months':('Meses do período acumulado atual no crescimento da receita','meses','Pelos inícios econômicos do documento (3, 6, 9 ou 12 no padrão).'),
 'revenue_growth_comparative_months':('Meses do período comparativo do ano anterior','meses','Pelos inícios e fins econômicos do mesmo documento.'),
 'revenue_growth_expected_months':('Meses esperados pelo ano fiscal da companhia','meses','Ano fiscal pelo mês da DFP mais recente com referência até a da observação (segue mudanças de encerramento); sem DFP anterior, o mês mais frequente das DFP; sem DFP, dezembro.'),
 'revenue_growth_period_irregular':('Período comparado irregular no crescimento da receita','booleano','Meses fora de 3/6/9/12, diferentes entre atual e comparativo ou do esperado pelo ano fiscal vigente na referência. Alerta, não exclui.'),
 'revenue_growth_start_reviewed':('Início do período do crescimento da receita revisto (D10 da revisão da v16.2)','booleano','Início na véspera do exercício contado como o primeiro dia, ou mês da DFP confirmado pelo acumulado do último ITR do mesmo exercício.'),
 'revenue_growth_prior_base_assets_pct':('Receita comparativa do ano anterior, anualizada, sobre o ativo','pontos percentuais','100 × receita comparativa × 12 / meses comparativos / ativo.'),
 'revenue_growth_small_base':('Base do crescimento da receita pequena','booleano','Base anualizada abaixo do corte configurado (padrão 1% do ativo); substitui o alerta sobre a receita TTM. Ver cenário crescimento_sem_base_pequena.'),
 'revenue_current_zero':('Receita acumulada atual igual a zero','booleano','Conferida pela rota da linhagem; zero por ausência vira correção documentada (revenue_growth_correction).'),
 'revenue_growth_correction':('Correção aplicada ao crescimento da receita','texto','receita_atual_zero_por_ausencia: crescimento anulado no painel e na linhagem usada.'),
 'same_statement_as_previous_date':('Mesma demonstração da data de formação anterior','booleano','A companhia não divulgou demonstração nova no trimestre; os indicadores se repetem.'),
 'quebra_comparabilidade':('Quebra de comparabilidade por evento societário (fusão, aquisição de controle, cisão)','booleano','Alerta de inputs.comparability_alerts; não exclui (cenário sem_quebra_comparabilidade).'),
 'quebra_comparabilidade_crescimento':('O crescimento compara períodos de antes e depois de um evento societário','booleano','Marcado enquanto o comparativo acumulado atravessa a data econômica do evento.'),
 'quebra_comparabilidade_nivel':('ROA, giro e FCO sobre ativo misturam a base de antes e depois de um evento societário','booleano','Marcado por quatro documentos a partir do evento (TTM e ativo médio).'),
 'evento_societario':('Evento societário que motiva o alerta de comparabilidade','texto',''),
 'data_evento_economico':('Data econômica do evento societário (fechamento), distinta da troca de ticker na B3','data',''),
 'value_corrections':('Correções documentadas de valor do painel (variável:motivo)','texto','Só NA com motivo e evidência (inputs.value_corrections); nenhum valor é imputado.'),
 'company_rows_main':('Linhas da companhia na amostra principal','contagem','Contada na amostra final inteira: informação ex post, só para os cenários de mínimo de observações.'),
 'company_rows_common':('Linhas da companhia na amostra comum','contagem','Idem, contada na amostra comum.'),
 'statement_fallback_used':('Observação formada com a demonstração anterior (regra de fallback)','booleano','Só nos cenários R1/R2.'),
 'escopo_equivalente_b3':('Alguma regressora soma trimestres de escopos diferentes provados iguais (regra B3 da v15)','booleano','Catálogo inputs.scope_equivalence (equivalencia_escopo_b3.csv): o trimestre individual tem o consolidado igual, ou o TTM misto é igual ao só individual; sem a regra, a linha sairia por mixed_scope_feature.'),
 'entry_roll_sessions':('Pregões que a entrada avançou até o primeiro negócio (rolagem das pontas, B2 da v15)','inteiro','0 quando a entrada está no pregão exato; no máximo 3. Marca da regra, sem mudar o retorno.'),
 'exit_roll_sessions':('Pregões que a saída recuou até o último negócio (rolagem das pontas, B2 da v15)','inteiro','0 quando a saída está no pregão exato; no máximo 3. Com saída recuada, exit_date fica antes de target_date.'),
 'setor_fca_na_data':('Setor de atividade declarado no FCA vigente na data de formação','categoria','Último FCA recebido pela CVM até a data (dados abertos fca_cia_aberta); nulo sem FCA até a data. sector continua o setor do cadastro atual.'),
 'macrossetor_fca_na_data':('Macrossetor do setor do FCA vigente na data de formação','categoria','Mesmo agrupamento de macro_sector (sector_groups), com as holdings de um setor no macrossetor do setor; para efeitos de setor sem informação posterior à data.'),
 'provento_repetido_estado':('Estado do teste de provento repetido da v9 na janela','categoria','nao_se_aplica: retorno fora da série B3 (o teste só vale para ela); sem_repeticao: janela testada na v9 sem repetição; codigo_duplo, inconclusivo, repeticao ou parcelas: classe encontrada; nao_testado: janela da série B3 posterior à v9, sem o teste.'),
}
# v11.4 (dictionary_complete): rows of the metadata columns of a documented regressor, from the column suffix.
SUFFIX_DICTIONARY = {
 '_available_from':('Data a partir da qual todos os componentes de {v} estão disponíveis','data','Maior data de disponibilidade entre os componentes (metadados da linhagem).'),
 '_known_at_signal':('{v} conhecida na data do sinal (formação)','booleano','Regra feature_knowledge da configuração; falso exclui a linha quando a regressora é obrigatória.'),
 '_cutoff_mark':('{v} conhecida no corte da própria demonstração','booleano','Marca anterior à regra available_by_signal, mantida para comparação.'),
 '_routes':('Rotas de cálculo dos componentes de {v}','texto','Rotas da linhagem separadas por ponto e vírgula.'),
 '_mixed_scope':('{v} mistura escopos individual e consolidado','booleano','Componentes de escopos diferentes; ver exclude_mixed_scope_features.'),
 '_components_consistent':('{v} confere com os componentes da definição configurada','booleano','Checagens components/component_units da regressora.'),
 '_admissible':('Valor de {v} admissível para estimação','booleano','Finito, conhecido na formação, consistente com os componentes e sem escopo misto; não admissível fica NA na cópia winsorizada.'),
}


def suffix_dictionary_entry(column,defined):
    """Dictionary row of a metadata column whose regressor is documented, or of a price provenance column; None otherwise."""
    for suffix,(definition,unit,limitation) in SUFFIX_DICTIONARY.items():
        if column.endswith(suffix) and column[:-len(suffix)] in defined:
            v=column[:-len(suffix)]
            return dict(variable=column,definition=definition.format(v=v),formula='',unit=unit,limitation=limitation)
    for prefix,side in (('source_entry_','entrada'),('source_exit_','saída')):
        if column.startswith(prefix):
            return dict(variable=column,definition=f'Proveniência do preço de {side} na tabela de retornos da formação: {column[len(prefix):]}',formula='',unit='texto',
                        limitation='Conferida contra o painel na preparação (junção congelada).')
    return None


def _date(values):
    return pd.to_datetime(values,errors='coerce')


def _finite(values):
    return np.isfinite(pd.to_numeric(values,errors='coerce'))


def feature_dependencies(feature):
    return list(dict.fromkeys([feature['source']]+([feature['denominator']] if 'denominator' in feature else [])+feature.get('dependencies',[])))


def lineage_dependencies(feature,cfg):
    """Dependencies that carry accounting lineage (v12: market_columns are read from the panel only)."""
    market=cfg.get('market_columns') or {}
    return [v for v in feature_dependencies(feature) if v not in market]


def _scopes(row):
    values=row.get('accepted_series_source_scopes')
    values=set(str(v) for v in values if v is not None) if isinstance(values,(list,np.ndarray)) else set()
    if not values:
        for col in ['source_consolidated','consolidated']:
            value=row.get(col)
            if pd.notna(value):
                values.add(str(bool(value)));break
    return values


def _scope_column(m):
    """``m.apply(_scopes,axis=1)`` as a list, read column by column (same values, without building a row per line)."""
    missing=[None]*len(m)
    accepted=list(m['accepted_series_source_scopes']) if 'accepted_series_source_scopes' in m else missing
    fallbacks=[list(m[c]) for c in ['source_consolidated','consolidated'] if c in m]
    out=[]
    for i,values in enumerate(accepted):
        values=set(str(v) for v in values if v is not None) if isinstance(values,(list,np.ndarray)) else set()
        if not values:
            for column in fallbacks:
                value=column[i]
                if pd.notna(value):
                    values.add(str(bool(value)));break
        out.append(values)
    return out


def return_steps(cfg):
    """Exclusion steps that depend on the realized return, including flags marked ``return_dependent``."""
    return RETURN_STEPS|{f['code'] for f in cfg.get('exclusion_flags',[]) if f.get('return_dependent')}


def needs_formation_mask(cfg):
    return (cfg.get('winsorization') or {}).get('population')=='formation_eligible' or cfg.get('maturity_basis')=='formation_eligible' or bool(cfg.get('company_coverage'))


def predecessor_maturity(d,pool,mature,minimum,pairs):
    """Rows of each successor (v12.1, ``maturity_predecessors``: list of {company_id, predecessor}) that reach ``minimum`` earlier
    formation-eligible dates only when the predecessor issuer's dates are counted with the successor's own (distinct dates, all
    before the row's signal date). The predecessor is economically the same business under another issuer (issuer identity, D1);
    its rows are not touched. Returns a boolean Series, True only on those rows."""
    via=pd.Series(False,index=d.index)
    seen=set()
    for p in pairs:
        succ,pred=p['company_id'],p['predecessor']
        if succ==pred or succ in seen:raise ValueError('maturity_predecessors: par repetido ou companhia antecessora de si mesma: '+succ)
        seen.add(succ)
        for c in (succ,pred):
            if not d.company_id.eq(c).any():raise ValueError('maturity_predecessors: companhia ausente do painel: '+c)
    for rows,count in _successor_prior_counts(d,pool,pairs):
        keep=~mature.loc[rows].to_numpy()
        via.loc[rows[keep]]=count[keep]>=minimum
    return via


def prior_eligible_formations(d,pool,pairs=None):
    """Earlier formation dates on which the company already passed every formation-information filter (the count behind the maturity
    rule, known at the formation date; v12.2, ``prior_eligible_count``). For the successors of ``maturity_predecessors`` the predecessor's
    dates count too (distinct dates). Null on rows outside the pool."""
    count=_prior_count(d,pool,pool)
    for rows,n in _successor_prior_counts(d,pool,pairs or []):count.loc[rows]=n
    return count.astype('Int64')


def _successor_prior_counts(d,pool,pairs):
    """The one predecessor count (v16) behind the two functions above: per pair, the successor's pool rows and, for each, the distinct
    pool signal dates of successor and predecessor before the row's own. Pairs without pool rows of the successor are skipped."""
    for p in pairs:
        dates=np.unique(d.loc[pool&d.company_id.isin([p['company_id'],p['predecessor']]),'signal_date'].to_numpy())
        rows=d.index[pool&d.company_id.eq(p['company_id'])]
        if len(rows):yield rows,np.searchsorted(dates,d.loc[rows,'signal_date'].to_numpy(),side='left')


def _prior_count(d,rows,reference):
    """Per row in ``rows``: earlier signal dates of the same company among the ``reference`` rows."""
    count=pd.Series(np.nan,index=d.index)
    ref,query=d.loc[reference],d.loc[rows]
    if ref.signal_date.isna().any() or query.signal_date.isna().any():
        dates={c:np.sort(s.to_numpy()) for c,s in ref.groupby('company_id').signal_date}
        for c,g in query.groupby('company_id'):
            count.loc[g.index]=np.searchsorted(dates[c],g.signal_date.to_numpy(),side='left') if c in dates else 0
        return count
    # Same counts as a per-company searchsorted (side='left'): one sorted key per (company, date rank).
    codes,_=pd.factorize(pd.concat([ref.company_id,query.company_id],ignore_index=True))
    ranks=pd.concat([ref.signal_date,query.signal_date],ignore_index=True).rank(method='dense').astype('int64').to_numpy()
    width=int(ranks.max())+1 if len(ranks) else 1
    keys=codes.astype('int64')*width+ranks;n=len(ref)
    sorted_ref=np.sort(keys[:n]);q_codes=codes[n:].astype('int64')
    count.loc[query.index]=np.searchsorted(sorted_ref,keys[n:],side='left')-np.searchsorted(sorted_ref,q_codes*width,side='left')
    return count


def return_timing(d,h=3):
    """When each return becomes known (its exit) and whether the window formed at the previous date is
    known at this formation date. That window exits on the first trading day on or after this date, the
    same for every company: read from the panel's own exits, so the first date stays unknown. With the v15
    endpoint roll (exit_roll_sessions_<h>m > 0: an exit without a trade moved back to the last traded session),
    the window's exit is read from the rows whose exit did not move; a moved exit is never after it."""
    if 'next_formation_date' not in d or 'formation_date' not in d:raise ValueError('return_timing_columns requer formation_date e next_formation_date')
    day=lambda s:_date(s).dt.strftime('%Y-%m-%d')
    rolled=pd.to_numeric(d[f'exit_roll_sessions_{h}m'],errors='coerce').fillna(0).gt(0) if f'exit_roll_sessions_{h}m' in d else pd.Series(False,index=d.index)
    every=pd.DataFrame({'date':day(d.next_formation_date),'exit':d.exit_date,'rolled':rolled}).dropna(subset=['date','exit'])
    exits=every.loc[~every.rolled].groupby('date').exit.agg(['min','max'])
    if exits['min'].ne(exits['max']).any():raise ValueError('Saídas diferentes para a mesma data de formação')
    moved=every.loc[every.rolled]
    if moved.exit.gt(moved.date.map(exits['min'])).any():raise ValueError('Saída recuada depois da saída da janela')
    formation=_date(d.formation_date);previous=day(d.formation_date).map(exits['min'])
    d['return_known_date']=d.exit_date
    d['previous_window_exit_date']=previous
    d['previous_window_known_at_formation']=previous.le(formation).astype('boolean').mask(previous.isna())
    d['formation_is_trading_day']=previous.eq(formation).astype('boolean').mask(previous.isna())


def formation_known_dates(sample,cfg):
    """v17 (AI1, ``formation_known_date``): the day every return behind the bounds of the winsorized target is known, the latest
    return_known_date among the sample rows of the same date. The bounds of a return column come from the sample, not from the panel
    or the formation-eligible rows (``winsorize``), so an excluded row with a later exit does not count."""
    if 'return_known_date' not in sample:raise ValueError('formation_known_date requer return_timing_columns')
    w=cfg.get('winsorization');by=w.get('by') if w else 'formation_date'
    if not by:raise ValueError('formation_known_date requer limites por data (winsorization.by)')
    return sample.groupby(by).return_known_date.transform('max')


def bridge_rules(cfg):
    """The ttm_bridge checks (v17) of the regressors, those of the sensitivity scenarios included."""
    features=list(cfg['features'])+[f for _,patch in cfg.get('sensitivity_scenarios',[]) for f in patch.get('features',[])]
    return [rule for f in features for rule in f.get('checks',[]) if rule['operation']=='ttm_bridge']


def prior_fiscal_year(panel,source,column):
    """Value of ``column`` in the company's December DFP of the previous calendar year, on the ITR rows of March, June and September
    (a TTM is current YTD + previous fiscal year - comparative YTD only there), read from ``source`` (company_id, reference_date,
    document_type, column). Null on every other row and when that DFP is missing: a company whose fiscal year ends in another month
    has no December DFP, so it has no bridge."""
    day=_date(source.reference_date)
    dfp=source.loc[day.dt.month.eq(12)&source.document_type.eq('DFP')].assign(_year=day.dt.year).dropna(subset=[column])
    values=dfp.drop_duplicates(['company_id','_year'],keep='last').set_index(['company_id','_year'])[column]
    ref=_date(panel.reference_date)
    found=pd.to_numeric(values,errors='coerce').reindex(pd.MultiIndex.from_arrays([panel.company_id,ref.dt.year-1]))
    return pd.Series(found.to_numpy(dtype=float),index=panel.index).where(ref.dt.month.isin(BRIDGE_MONTHS)&panel.document_type.eq('ITR'))


def ttm_bridge_difference(frame,rule):
    """(TTM - bridge) / assets, a fraction of the assets: null when an operand is missing or the assets are not positive."""
    value=lambda column:pd.to_numeric(frame[column],errors='coerce')
    assets=value(rule['assets'])
    return (value(rule['target'])-(value(rule['current'])+value(rule['annual'])-value(rule['comparative'])))/assets.where(_finite(assets)&assets.gt(0))


def apply_sector_periods(panel,periods,signal_column):
    """v12.3 ``sector_periods``: sector of a company over a period of formation dates (``start``/``end``, both optional, inclusive),
    by the predominance of a segment in the documents; several periods per company, never overlapping, each with ``sector_evidence``.
    Applied after ``company_periods`` and before the macro-sector; rows are never removed."""
    if not periods:return
    day=pd.to_datetime(panel[signal_column]);seen={}
    for p in periods:
        if not p.get('company_id') or not p.get('sector') or not p.get('sector_evidence'):raise ValueError('sector_periods requer company_id, sector e sector_evidence')
        lo=pd.Timestamp(p['start']) if p.get('start') else pd.Timestamp.min;hi=pd.Timestamp(p['end']) if p.get('end') else pd.Timestamp.max
        if lo>hi:raise ValueError('sector_periods com início depois do fim: '+p['company_id'])
        for a,b in seen.get(p['company_id'],[]):
            if lo<=b and a<=hi:raise ValueError('sector_periods sobrepostos: '+p['company_id'])
        seen.setdefault(p['company_id'],[]).append((lo,hi))
        inside=panel.company_id.eq(p['company_id'])&day.ge(lo)&day.le(hi)
        panel.loc[inside,'sector']=p['sector']


def outside_company_period(d,periods):
    """Rows outside a company's reliable period: formation date before ``start`` or return window
    (exit; target when the exit is unknown; else the formation date) ending after ``end``."""
    if len(set(p.get('company_id') for p in periods))!=len(periods):raise ValueError('company_periods repete companhia')
    end=d.exit_date.fillna(d.target_date).fillna(d.signal_date);bad=pd.Series(False,index=d.index)
    for p in periods:
        if not p.get('company_id') or not (p.get('start') or p.get('end')):raise ValueError('company_periods requer company_id e start ou end')
        outside=pd.Series(False,index=d.index)
        if p.get('start'):outside|=d.signal_date.lt(pd.Timestamp(p['start']))
        if p.get('end'):outside|=end.gt(pd.Timestamp(p['end']))
        bad|=d.company_id.eq(p['company_id'])&outside
    return bad


def prepare_frame(panel, metadata, cfg):
    """Pure selection/transform function; deterministic, with every loss retained."""
    d=panel.copy().reset_index(drop=True)
    # One row per observation key; metadata stays keyed by the statement (company, reference),
    # which may serve more than one observation under common formation dates.
    observation_key=cfg.get('observation_key',KEY)
    if d.duplicated(observation_key).any():raise ValueError('Duplicate company/reference keys')
    if metadata.duplicated(KEY+['variable']).any():raise ValueError('Duplicate variable metadata keys')
    h=int(cfg['horizon_months']);features=cfg['features'];vars=[x['source'] for x in features]
    if len(set(x['name'] for x in features))!=len(features):raise ValueError('Duplicate feature output names')
    d['signal_date']=_date(d[cfg.get('signal_column','knowledge_date')]);ref=_date(d.reference_date)
    d['signal_period']=d.signal_date.dt.to_period('Q').astype('string')
    d['signal_period_id']=d.signal_date.dt.year*4+d.signal_date.dt.quarter-1
    d['accounting_year']=ref.dt.year;d['signal_year']=d.signal_date.dt.year
    d['non_civil_accounting_end']=~ref.dt.is_quarter_end
    d['statement_age_days']=(d.signal_date-ref).dt.days
    for out,src in [('entry_date',f'entry_{h}m'),('target_date',f'target_{h}m'),('exit_date',f'exit_{h}m')]:d[out]=_date(d[src])
    d['return_raw']=d[f'return_yahoo_adj_{h}m']
    d['return_future_pct']=d.return_raw*100
    bench=cfg.get('benchmark')
    if bench:
        # Index return over the same entry/exit dates; the excess return is an alternative dependent variable.
        d['benchmark_symbol']=bench['symbol']
        d['benchmark_return_pct']=pd.to_numeric(d[f"{bench['return_column']}_{h}m"],errors='coerce')*100
        d['excess_return_pct']=d.return_future_pct-d.benchmark_return_pct
        d['benchmark_available']=_finite(d.benchmark_return_pct)
    # Alternative returns carried by the panel (e.g. another share of the same company), in percent;
    # they never select rows: the sample is defined by the main return.
    for alt in cfg.get('alternative_returns',[]):
        d[alt['name']]=pd.to_numeric(d[f"{alt['column']}_{h}m"],errors='coerce')*100
    d['entry_adjusted_close']=d[f'entry_adjusted_{h}m'];d['exit_adjusted_close']=d[f'exit_adjusted_{h}m']
    endpoints=cfg.get('endpoint_observed_columns')
    if endpoints:d['endpoints_observed']=d[endpoints[0]].eq(True)&d[endpoints[1]].eq(True)
    else:d['b3_both_endpoints']=d[f'entry_b3_business_observed_{h}m'].eq(True)&d[f'exit_b3_business_observed_{h}m'].eq(True)
    d['return_source']='Yahoo Adjusted Close; cash distributions not added again'
    if f'entry_price_source_{h}m' in d.columns:
        # Panels with supplementary series (B3 total return for instruments without a provider series).
        d['price_source']=d[f'entry_price_source_{h}m']
        for source,label in RETURN_SOURCES.items():d.loc[d.price_source.eq(source),'return_source']=label
    d['return_direction']='future'
    d['horizon_months']=h
    d['return_available']=_finite(d.return_raw)&d[f'technical_available_{h}m'].eq(True)
    end=pd.Timestamp(cfg['market_coverage_end']);asof=pd.Timestamp(cfg['assessment_date'])
    d['horizon_state']='missing_within_coverage_or_unresolved'
    d.loc[d.target_date.isna(),'horizon_state']='dates_unavailable_to_assess'
    d.loc[d.target_date.gt(end)&d.target_date.le(asof),'horizon_state']='target_elapsed_outside_market_coverage'
    d.loc[d.target_date.gt(asof),'horizon_state']='horizon_not_matured'
    d.loc[d.return_available,'horizon_state']='observed_window'
    if cfg.get('return_timing_columns'):return_timing(d,h)
    missing=pd.Series(False,index=d.index);late=missing.copy();mixed=missing.copy()
    dates=[];inconsistent=missing.copy()
    lookup=pd.MultiIndex.from_frame(d[KEY]);metadata_cache={}
    if 'scope_equivalence_b3' in metadata:d['escopo_equivalente_b3']=False
    market=cfg.get('market_columns') or {}
    for v in dict.fromkeys(v for f in features for v in lineage_dependencies(f,cfg)):
        m=metadata.loc[metadata.variable.eq(v)].set_index(KEY).reindex(lookup).reset_index(drop=True)
        raw=pd.to_numeric(d[v],errors='coerce')
        if not np.isclose(raw,m.value,rtol=1e-12,atol=1e-8,equal_nan=True).all():raise ValueError('Panel/metadata mismatch: '+v)
        metadata_cache[v]=m
    # v11: "available_by_signal" drops the mark taken at the statement's own cutoff (deferred values and later
    # vintages enter when every component was available by the signal date); the old mark and the routes stay.
    knowledge_rule=cfg.get('feature_knowledge') or 'cutoff_and_signal'
    if knowledge_rule not in KNOWLEDGE_RULES:raise ValueError('feature_knowledge desconhecida: '+str(knowledge_rule))
    for f in features:
        v=f['source'];name=f['name'];operation=f['transform'];raw=pd.to_numeric(d[v],errors='coerce')
        if operation=='log_positive':d[name]=np.log(raw.where(raw>0))
        elif operation=='percent':d[name]=raw*100
        elif operation=='identity':d[name]=raw
        elif operation=='ratio_percent':
            denominator=pd.to_numeric(d[f['denominator']],errors='coerce')
            d[name]=100*raw.where(_finite(raw))/denominator.where(_finite(denominator)&denominator.gt(0))
        elif operation=='ratio':  # v12 (e.g. book-to-market)
            denominator=pd.to_numeric(d[f['denominator']],errors='coerce')
            numerator=raw.where(_finite(raw)&raw.gt(0)) if f.get('positive_numerator') else raw.where(_finite(raw))  # v12.3
            d[name]=numerator/denominator.where(_finite(denominator)&denominator.gt(0))
        elif operation=='log_ratio':  # v17 (ln_bm): both positive
            denominator=pd.to_numeric(d[f['denominator']],errors='coerce')
            d[name]=np.log(raw.where(_finite(raw)&raw.gt(0))/denominator.where(_finite(denominator)&denominator.gt(0)))
        else:raise ValueError('Unknown feature transform: '+operation)
        available=[];known=pd.Series(True,index=d.index);absent=~_finite(d[name]);scope_sets=[set() for _ in d.index]
        mark=pd.Series(True,index=d.index);routes=[set() for _ in d.index]
        for dep in feature_dependencies(f):
            if dep in market:  # v12: measured on the market at formation, known by its own date (or by construction)
                av=_date(d[market[dep]]) if market[dep] else d.signal_date
                av=av.where(_finite(d[dep]))
                available.append(av);known &= av.notna()&av.le(d.signal_date);absent |= ~_finite(d[dep])
                continue
            m=metadata_cache[dep];av=_date(m.result_available_from);available.append(av)
            mark &= m.result_known_at_observation_cutoff.eq(True)
            known &= (m.result_known_at_observation_cutoff.eq(True) if knowledge_rule=='cutoff_and_signal' else True)&av.notna()&av.le(d.signal_date)
            absent |= ~_finite(d[dep])
            # v15 B3 (inputs.scope_equivalence): a variable mixing both scopes whose quarters were proven equal across them counts
            # in the scope of its observation in the mixed-scope test, and the row is marked; a variable read in a single scope is untouched
            equivalent=m['scope_equivalence_b3'].fillna(False).astype(bool).to_numpy() if 'scope_equivalence_b3' in m else None
            own=list(m['consolidated']) if 'consolidated' in m else None
            for i,scope in enumerate(_scope_column(m)):
                if equivalent is not None and equivalent[i] and {'True','False'}<=scope:
                    scope={str(own[i] is not False) if own is not None and own[i] is not None and own[i]==own[i] else 'True'}
                    d.loc[d.index[i],'escopo_equivalente_b3']=True
                scope_sets[i].update(scope)
            if knowledge_rule!='cutoff_and_signal' and 'calculation_route' in m:
                for i,r in enumerate(m.calculation_route):
                    if isinstance(r,str):routes[i].add(r)
        d[name+'_available_from']=pd.concat(available,axis=1).max(axis=1)
        d[name+'_known_at_signal']=known
        if knowledge_rule!='cutoff_and_signal':
            d[name+'_cutoff_mark']=mark;d[name+'_routes']=[';'.join(sorted(r)) or None for r in routes]
        d[name+'_mixed_scope']=[len(s)>1 for s in scope_sets]
        bad=pd.Series(False,index=d.index)
        for component,unit in f.get('component_units',{}).items():
            if component in market:continue
            m=metadata_cache[component]
            bad |= _finite(d[component])&~m['unit'].eq(unit)
        for rule in f.get('checks',[]):
            if rule['operation']=='ttm_bridge':  # v17 (D2): the difference stays in a column; a missing operand never reaches the tolerance
                if rule['annual'] not in d:raise ValueError(f"features.{name}.checks: coluna {rule['annual']} ausente no painel")
                d[rule['difference']]=ttm_bridge_difference(d,rule)
                divergent=d[rule['difference']].abs().gt(rule['tolerance'])
                if rule.get('flag'):d[rule['flag']]=divergent
                bad |= divergent
                continue
            if rule['operation']=='ratio':expected=d[rule['numerator']]/d[rule['denominator']].where(d[rule['denominator']].gt(0))
            elif rule['operation']=='mean':expected=(d[rule['left']]+d[rule['right']])/2
            else:raise ValueError('Unknown component check')
            # Missing operands stay missing, never interpreted as a disagreement or zero.
            present=_finite(d[rule['target']])&_finite(expected)
            bad |= present&~np.isclose(d[rule['target']],expected,rtol=rule.get('rtol',1e-10),atol=rule.get('atol',1e-10),equal_nan=False)
        for flag in f.get('inconsistent_flags',[]):  # v15.5: alert columns that make the value inconsistent (revenue_growth_period_irregular)
            if flag not in d:raise ValueError(f'features.{name}.inconsistent_flags: coluna {flag} ausente no painel')
            bad |= _finite(d[name])&d[flag].eq(True)
        d[name+'_components_consistent']=~bad
        if f.get('required',True):
            missing |= absent;late |= ~known;mixed |= d[name+'_mixed_scope'];inconsistent |= bad
            dates.append(d[name+'_available_from'])
    # Internal ("sandwich") gaps of configured panel variables: always flagged
    # with their mapped cause; optionally a dedicated, earlier exclusion step.
    gap=pd.Series(False,index=d.index);policy=cfg.get('internal_gap_policy')
    if policy:
        if policy.get('mode') not in GAP_MODES or not policy.get('variables'):raise ValueError('internal_gap_policy requer mode flag/exclude e variables')
        causes=[[] for _ in d.index]
        for v in policy['variables']:
            state,cause=v+'__gap',v+'__gap_cause'
            if state not in d or cause not in d:raise ValueError('Painel sem sinalização de lacuna para '+v)
            flag=d[state].eq('internal').fillna(False);d[v+'__internal_gap']=flag;gap|=flag
            for i in d.index[flag]:causes[i].append(v+':'+str(d.at[i,cause]))
        d['feature_internal_gap']=gap;d['feature_internal_gap_causes']=[';'.join(c) for c in causes]
    d['model_available_from']=pd.concat(dates,axis=1).max(axis=1)
    d['model_all_known_at_signal']=~late;d['model_any_mixed_scope']=mixed
    # Named feature sets (e.g. basic/expanded): a row is complete for a set when every
    # feature is finite, known at the signal and consistent, whether required or not.
    for label,names in cfg.get('feature_sets',{}).items():
        unknown=[n for n in names if n not in {f['name'] for f in features}]
        if unknown:raise ValueError('feature_sets cita regressoras não configuradas: '+', '.join(unknown))
        complete=pd.Series(True,index=d.index)
        for n in names:
            complete &= _finite(d[n])&d[n+'_known_at_signal']&d[n+'_components_consistent']
            if cfg['exclude_mixed_scope_features']:complete &= ~d[n+'_mixed_scope']
        d['complete_'+label]=complete
    if cfg.get('evaluation_split'):
        d['split']=np.where(d.signal_date.le(pd.Timestamp(cfg['evaluation_split']['construction_end'])),'construction','test')
    denom=pd.Series(False,index=d.index)
    for col in cfg.get('positive_denominators',[]):denom |= ~_finite(d[col])|d[col].le(0)
    # Relative size is only a warning; never an outcome-selected filter.
    for col in cfg.get('small_denominator_fields',[]):
        if cfg.get('revenue_growth_period') and col=='revenue_ttm':continue  # replaced by revenue_growth_small_base
        d[col+'_small_warning']=d[col].gt(0)&(d[col]/d.assets).lt(cfg.get('small_denominator_assets_fraction',.001))
    validprices=(_finite(d.entry_adjusted_close)&d.entry_adjusted_close.gt(0)&_finite(d.exit_adjusted_close)&d.exit_adjusted_close.gt(0))
    # v15 endpoint roll (B2): an exit without a trade moved back to the last traded session (the formation bounds the move) may fall
    # before the target session; it must still come after the entry
    rolled=pd.to_numeric(d[f'exit_roll_sessions_{h}m'],errors='coerce').fillna(0).gt(0) if f'exit_roll_sessions_{h}m' in d else pd.Series(False,index=d.index)
    validtimes=d.entry_date.gt(d.signal_date)&(d.exit_date.ge(d.target_date)|rolled&d.exit_date.gt(d.entry_date))&d.target_date.gt(d.entry_date)
    if cfg.get('horizon_mode','calendar_months')=='next_formation_date':
        validtimes &= d.target_date.eq(_date(d.next_formation_date))  # contiguous calendar quarters
    else:
        exact_target=d.entry_date.map(lambda t:t+pd.DateOffset(months=h) if pd.notna(t) else pd.NaT)
        validtimes &= d.target_date.eq(exact_target)
    inside=d.entry_date.ge(_date(d.occurrence_start))&d.exit_date.le(_date(d.occurrence_end))
    if 'price_source' in d:inside |= d.entry_date.ge(_date(d.occurrence_start))&d.price_source.eq('opa_cash_exit')  # paid after the last session
    if 'price_source' in d:inside |= d.entry_date.ge(_date(d.occurrence_start))&d.price_source.eq('documental_code_succession')  # exit on the successor code
    identity=d.instrument_id.notna()&d.provider_symbol.notna()&d.selection_status.eq('selected')
    recomputed=d.exit_adjusted_close/d.entry_adjusted_close-1
    numericmatch=np.isclose(d.return_raw,recomputed,rtol=1e-10,atol=1e-10,equal_nan=False)
    invalid=~(validprices&validtimes&inside&identity&numericmatch)
    if cfg.get('maximum_statement_age_days') is None:stale=pd.Series(False,index=d.index)
    else:stale=d.statement_age_days.gt(cfg['maximum_statement_age_days'])
    liquidity=~(d.presence.ge(cfg['minimum_presence'])&d.coverage_fraction.ge(cfg['minimum_liquidity_coverage'])&d.full_history.eq(True)&d.calculable.eq(True))
    ambiguous=set((x['company_id'],x['reference_date']) for x in cfg.get('ambiguous_references',[]))
    d['ambiguous_reference']=[tuple(x) in ambiguous for x in d[KEY].itertuples(index=False,name=None)]
    checks=[('outside_reference_period',~ref.between(pd.Timestamp(cfg['reference_start']),pd.Timestamp(cfg['reference_end']))),
      ('invalid_signal_date',d.signal_date.isna()|ref.isna()|d.statement_age_days.lt(0)),
      ('ambiguous_reference',d.ambiguous_reference)]
    active=pd.Series(True,index=d.index);losses=[];reasons=[[] for _ in range(len(d))]
    # Optional row exclusions by panel flags (e.g. a growth whose prior year was restated):
    # a row is removed when any listed column holds one of `values` (default: True).
    flags=cfg.get('exclusion_flags',[])
    for flag in flags:
        if not flag.get('column') or not flag.get('code') or not flag.get('explanation'):raise ValueError('exclusion_flags requer column, code e explanation')
        if flag['code'] in LABELS:raise ValueError('Código de exclusão já existe: '+flag['code'])
        for column in ([flag['column']] if isinstance(flag['column'],str) else flag['column']):
            if column not in d:raise ValueError('Coluna de exclusão ausente no painel: '+column)
    if len(set(f['code'] for f in flags))!=len(flags):raise ValueError('Códigos de exclusão repetidos')
    labels={**LABELS,**(V12_4_LABELS if cfg.get('diagnostic_labels') in ('v12.4','v13','v14') else {}),**(V13_LABELS if cfg.get('diagnostic_labels') in ('v13','v14') else {}),
            **{f['code']:f['explanation'] for f in flags}}
    def flagged(flag):
        hit=pd.Series(False,index=d.index)
        for column in ([flag['column']] if isinstance(flag['column'],str) else flag['column']):
            hit |= d[column].isin(flag.get('values',[True])).fillna(False).astype(bool)
        return hit
    def apply(code,bad):
        nonlocal active
        bad=pd.Series(bad,index=d.index).fillna(True).astype(bool)
        for i in d.index[bad]:reasons[i].append(code)
        removed=active&bad;active &= ~bad
        losses.append(dict(step=code,explanation=labels[code],removed=int(removed.sum()),remaining=int(active.sum()),companies=int(d.loc[active,'company_id'].nunique())))
    for code,bad in checks:apply(code,bad)
    if cfg.get('company_periods'):apply('fora_do_periodo_confiavel_da_companhia',outside_company_period(d,cfg['company_periods']))
    # Deduplicate first: missing features never make an older release replace a newer one.
    candidates=d.loc[active].sort_values(['reference_date','signal_date','filing_version','observation_document'],ascending=[False]*4,kind='stable')
    window=candidates.loc[candidates.entry_date.notna()&candidates.exit_date.notna()]
    duplicated=window.duplicated(['company_id','entry_date','exit_date'],keep='first')
    bad=pd.Series(False,index=d.index);bad.loc[window.index]=duplicated
    apply('repeated_investment_window',bad)
    candidates=d.loc[active].sort_values(['signal_date','reference_date','filing_version','observation_document'],ascending=[False]*4,kind='stable')
    bad=pd.Series(False,index=d.index);bad.loc[candidates.index]=candidates.duplicated(['company_id','signal_period'],keep='first')
    apply('another_signal_in_quarter',bad)
    apply('stale_statement',stale)
    if cfg.get('diagnostic_labels') in ('v12.4','v13','v14') and 'selection_reason' in d:  # v12.4: same rows, the right label
        unlisted=d.selection_reason.eq('no_listed_candidate').fillna(False)
        apply('no_listed_candidate',unlisted)
        if 'window_end' in d:apply('invalid_liquidity_timing',~unlisted&(_date(d.window_end).isna()|_date(d.window_end).ge(d.signal_date)))
    elif 'window_end' in d:apply('invalid_liquidity_timing',_date(d.window_end).isna()|_date(d.window_end).ge(d.signal_date))
    if cfg.get('diagnostic_labels') in ('v13','v14'):  # v13: the liquidity step by its cause (same rows)
        reason=d.selection_reason if 'selection_reason' in d else pd.Series(None,index=d.index,dtype=object)
        unavailable=liquidity&reason.eq('no_yahoo_series').fillna(False)
        # v14: the history label follows the formation's selection reason (the measures are those of the best candidate, which may
        # lack history while another class with history failed only on presence: below_threshold)
        incomplete=liquidity&~unavailable&(reason.eq('history_incomplete').fillna(False) if cfg.get('diagnostic_labels')=='v14' and 'selection_reason' in d
                                           else ~d.full_history.eq(True))
        apply('no_provider_price_series',unavailable)
        apply('liquidity_history_incomplete',incomplete)
        apply('liquidity_below_threshold',liquidity&~unavailable&~incomplete)
    else:apply('liquidity_unavailable_or_below_threshold',liquidity)
    if f'return_suspension_{h}m' in d:apply('return_suspended',d[f'return_suspension_{h}m'].notna())
    apply('instrument_or_return_unavailable',~d.return_available)
    if bench and bench.get('require'):apply('benchmark_unavailable',~d.benchmark_available)
    apply('invalid_prices_or_dates',invalid)
    if endpoints:apply('endpoint_not_observed',~d.endpoints_observed if cfg.get('require_endpoints_observed',True) else pd.Series(False,index=d.index))
    else:apply('b3_endpoint_not_observed',~d.b3_both_endpoints if cfg['require_b3_endpoints'] else pd.Series(False,index=d.index))
    if policy and policy['mode']=='exclude':apply('core_internal_gap_in_feature',gap)
    apply('missing_or_invalid_feature',missing)
    apply('feature_not_known_at_signal',late)
    apply('mixed_scope_feature',mixed if cfg['exclude_mixed_scope_features'] else pd.Series(False,index=d.index))
    for flag in flags:apply(flag['code'],flagged(flag))
    apply('invalid_denominator',denom)
    if any(f.get('checks') or f.get('component_units') for f in features):apply('inconsistent_feature_components',inconsistent)
    # Last step, past-only: a company enters a date after N earlier usable observations.
    # Ranks count rows active before this step, so removing early rows never shifts later ones.
    minimum=cfg.get('minimum_prior_usable_quarters');basis=cfg.get('maturity_basis') or 'usable_rows'
    if basis not in MATURITY_BASES:raise ValueError('maturity_basis desconhecida: '+str(basis))
    steps=return_steps(cfg)
    pool=pd.Series([not set(r)-steps for r in reasons],index=d.index,dtype=bool)
    # Earlier dates on which the company already passed every formation-information filter, whether or
    # not their return was later observed: nothing known after the formation date.
    mature=_prior_count(d,pool,pool).ge(minimum) if minimum and needs_formation_mask(cfg) else pool
    via=None
    # v12.1: a successor's maturity also counts its predecessor issuer's formation dates; only under the formation_eligible rule
    # (a scenario with another maturity rule, e.g. maturacao_v8, keeps that rule as it was)
    if cfg.get('maturity_predecessors') and minimum and basis=='formation_eligible':
        via=predecessor_maturity(d,pool,mature,minimum,cfg['maturity_predecessors'])
        mature=mature|via
    if minimum and basis=='formation_eligible':apply('insufficient_prior_history',pool&~mature)
    elif minimum:
        prior=d.loc[active].groupby('company_id').signal_date.rank(method='first')-1
        bad=pd.Series(False,index=d.index);bad.loc[prior.index]=prior.lt(minimum)
        apply('insufficient_prior_history',bad)
    # Rows eligible on formation-time information, maturity included. The mask never depends on realized
    # returns: its maturity is the formation-eligible count whatever maturity_basis selects for the sample.
    if needs_formation_mask(cfg):d['formation_eligible']=pool&mature
    if via is not None:d['maturity_via_predecessor']=via
    elif cfg.get('maturity_predecessors') and not minimum:d['maturity_via_predecessor']=False  # v14: no maturity rule, no row matures that way
    if cfg.get('prior_eligible_count'):d['prior_eligible_formations']=prior_eligible_formations(d,pool,cfg.get('maturity_predecessors'))  # v12.2
    d['exclusion_reasons']=reasons;d['primary_exclusion']=[a[0] if a else 'included' for a in reasons]
    d['included_main']=active
    d['estimation_id']=d.company_id+'|'+d.signal_period.fillna('unknown')
    out=d.loc[active].sort_values(['company_id','signal_period']).copy()
    for label in cfg.get('feature_sets',{}):out['complete_'+label]=out['complete_'+label].astype(bool)
    for col in ['signal_period_id','signal_year','accounting_year']:out[col]=out[col].astype('int64')
    if cfg.get('formation_known_date'):out['formation_known_date']=formation_known_dates(out,cfg)  # v17
    columns=['return_future_pct']+[f['name'] for f in features if f.get('required',True)]
    if out.duplicated(['company_id','signal_period']).any():raise ValueError('Duplicate estimation key')
    if len(out) and not np.isfinite(out[columns].to_numpy()).all():raise ValueError('Invalid estimation values')
    if not out.model_all_known_at_signal.all():raise ValueError('Future information in selected features')
    return d,out,pd.DataFrame(losses)


def sample_gaps(audit,sample):
    """Signal quarters missing inside each company's selected span, with the reason."""
    rows=[]
    audit=audit.sort_values(['signal_date','reference_date'],ascending=False,kind='stable')
    for company,group in sample.groupby('company_id'):
        present=set(group.signal_period_id.astype(int))
        candidates=audit.loc[audit.company_id.eq(company)]
        for p in range(min(present),max(present)+1):
            if p in present:continue
            found=candidates.loc[candidates.signal_period_id.eq(p)]
            first=found.iloc[0] if len(found) else None
            # inside the span a statement was already known, so a quarter without a formation row means that statement
            # passed the age limit with nothing newer known (v15; it was labelled no_disclosure_in_signal_quarter before)
            rows.append(dict(company_id=company,signal_period_id=p,signal_period=f'{p//4}Q{p%4+1}',
                reason=first.primary_exclusion if first is not None else 'latest_statement_older_than_limit',
                reference_date=first.reference_date if first is not None else None,
                feature_internal_gap_causes=first.get('feature_internal_gap_causes') if first is not None else None))
    return pd.DataFrame(rows,columns=['company_id','signal_period_id','signal_period','reason','reference_date','feature_internal_gap_causes'])


def _vifs(x,xs,label,n,extra=None):
    out=[]
    for v in xs:
        y=x[v].to_numpy();others=x[[k for k in xs if k!=v]].to_numpy()
        design=np.column_stack([np.ones(len(x)),others]);beta=np.linalg.lstsq(design,y,rcond=None)[0]
        sst=float(((y-y.mean())**2).sum());sse=float(((y-design@beta)**2).sum())
        out.append(dict(variable=v,transformation=label,vif=sst/sse if sst>0 and sse>1e-20 else None,n=n,**(extra or {})))
    return out


def descriptive_tables(sample,features,names=None,collinearity_sets=None):
    """Descriptive statistics, correlations, within-company variation and variance inflation factors. ``collinearity_sets`` (v15.5,
    {set: [columns]}): one VIF table per regressor set, on the rows complete in that set (complete_<set> when present), with a ``set``
    column; without it, the VIFs of every column after the first in ``names`` on their complete cases (dependents included, as before)."""
    names=names or ['return_future_pct']+[f['name'] for f in features]
    stats=sample[names].describe(percentiles=[.01,.05,.5,.95,.99]).T.reset_index(names='variable')
    corr=sample[names].corr().rename_axis('variable').reset_index()
    within=[];vifs=[]
    for name in names:
        by=sample.groupby('company_id')[name].agg(['count','std','nunique'])
        within.append(dict(variable=name,companies=len(by),single_observation_companies=int(by['count'].eq(1).sum()),
          no_within_variation_companies=int((by['count'].gt(1)&by['nunique'].le(1)).sum())))
    groups=collinearity_sets.items() if collinearity_sets else [(None,names[1:])]
    for group,xs in groups:
        # Optional features may be missing; collinearity uses complete cases (n is reported).
        rows=sample['complete_'+group].astype(bool) if group and 'complete_'+group in sample else pd.Series(True,index=sample.index)
        complete=sample.loc[rows].dropna(subset=xs)
        demean=lambda by:complete[xs]-complete.groupby(by)[xs].transform('mean')
        # the table of earlier versions keeps its two transformations; the sets add the within-date one
        steps=[('levels',complete[xs])]+([('demeaned_date',demean('signal_date'))] if group else [])+[('demeaned_company',demean('company_id'))]
        for label,x in steps:
            vifs+=_vifs(x,xs,label,len(x),dict(set=group) if group else None)
    return stats,corr,pd.DataFrame(within),pd.DataFrame(vifs)


def sector_groups(sectors,spec):
    """Explicit grouping of sector labels (e.g. CVM activity sectors into macro-sectors); unmapped labels fail."""
    mapping=spec['mapping']
    unmapped=sorted(set(sectors.dropna())-set(mapping))
    if unmapped and spec.get('unmapped','error')=='error':raise ValueError('Setores sem grupo: '+'; '.join(unmapped))
    return sectors.map(mapping)


def return_columns(cfg):
    """Winsorized columns measured over the return window (known only at the exit)."""
    w=cfg.get('winsorization') or {}
    if 'return_columns' in w:return set(w['return_columns'])
    return {'return_future_pct','excess_return_pct','benchmark_return_pct'}|{a['name'] for a in cfg.get('alternative_returns',[])}


def admissible(frame,name,cfg):
    """A regressor value usable for estimation: finite, known at the signal, consistent with its components and,
    when mixed scopes are excluded, not mixing individual and consolidated statements (the complete_* rule)."""
    ok=pd.Series(_finite(frame[name]),index=frame.index)
    for suffix in ['_known_at_signal','_components_consistent']:
        if name+suffix in frame:ok &= frame[name+suffix].eq(True)
    if cfg.get('exclude_mixed_scope_features') and name+'_mixed_scope' in frame:ok &= ~frame[name+'_mixed_scope'].eq(True)
    return ok


def winsorize(sample,cfg,names,suffix='_winsor',population=None):
    """Clip configured columns in place; returns the bounds table rows and dictionary notes.

    With ``population`` (rows eligible on formation-time information, ``winsorization.population``)
    the bounds of the indicator columns come from that population; return columns keep their bounds
    on the sample, whose returns are realized. With ``winsorization.admissible_only`` (v11) the bounds
    of an indicator use only its admissible values (``admissible``); with ``na_inadmissible`` its
    winsorized copy is NA where the value is not admissible, and ``<name>_admissible`` records it."""
    bounds=[];winsor_notes=[]
    if cfg.get('winsorization'):
        lo,hi=cfg['winsorization']['quantiles'];by=cfg['winsorization'].get('by')
        returns=return_columns(cfg) if population is not None else set()
        mask=bool(cfg['winsorization'].get('admissible_only'));na=bool(cfg['winsorization'].get('na_inadmissible'))
        for name in cfg['winsorization'].get('columns',names):
            feature=mask and name+'_known_at_signal' in sample and name not in return_columns(cfg)
            ok=admissible(sample,name,cfg) if feature else None
            if population is not None and name not in returns:
                view=population.assign(**{name:population[name].where(admissible(population,name,cfg))}) if feature else population
                _winsorize_on_population(sample,view,name,lo,hi,by,suffix,bounds,winsor_notes)
            else:
                _winsorize_on_sample(sample,name,lo,hi,by,suffix,bounds,winsor_notes,valid=ok)
            if feature:
                if na:sample.loc[~ok,name+suffix]=np.nan
                sample[name+'_admissible']=ok
                winsor_notes[-1]['limitation']+=(' Limites só com valores admissíveis (finitos, conhecidos na formação, consistentes e sem escopo misto).'
                                                 +(' Valores não admissíveis ficam NA na cópia winsorizada.' if na else ''))
        if population is not None:
            for b in bounds:b.setdefault('population','realized_returns')
            for w in winsor_notes:
                if w['variable'] in returns:w['limitation']+=' Retorno: limites nas linhas com retorno realizado, conhecido só na saída da janela.'
    return bounds,winsor_notes


def _winsorize_on_sample(sample,name,lo,hi,by,suffix,bounds,winsor_notes,valid=None):
    """Bounds from the sample itself (per ``by`` date when given); with ``valid``, only those values set the bounds."""
    values=sample[name] if valid is None else sample[name].where(valid)
    if by:
        # Cross-sectional bounds inside each signal date: nothing from later dates.
        groups=values.groupby(sample[by])
        sample[name+suffix]=sample[name].clip(groups.transform(lambda s:s.quantile(lo)),groups.transform(lambda s:s.quantile(hi)))
        changed=sample[name].ne(sample[name+suffix])&sample[name].notna()
        for key,g in values.groupby(sample[by]):
            bounds.append({'variable':name,by:str(key)[:10],'lower':float(g.quantile(lo)),'upper':float(g.quantile(hi)),'n':int(g.notna().sum()),'changed':int(changed.loc[g.index].sum()),'scope':f'cross-section at each {by}; past-only'})
        winsor_notes.append(dict(variable=name,suffix=suffix,formula=f'min(max(original, p{lo*100:g}(t)), p{hi*100:g}(t)) dentro de cada {by}',limitation=f'Limites calculados só com as observações da mesma data ({by}); com poucas companhias por data, os percentis cortam cerca de uma observação por lado. Original preservado.'))
        return
    a,b=values.quantile([lo,hi]);sample[name+suffix]=sample[name].clip(a,b)
    bounds.append(dict(variable=name,lower=float(a),upper=float(b),changed=int(sample[name].ne(sample[name+suffix]).sum()),scope='full retrospective estimation sample; not out-of-sample'))
    winsor_notes.append(dict(variable=name,suffix=suffix,formula=f"min(max(original, {float(a)}), {float(b)})",limitation='Percentis calculados retrospectivamente na amostra final. Original preservado; não é validação preditiva fora da amostra.'))


def _winsorize_on_population(sample,population,name,lo,hi,by,suffix,bounds,notes):
    """Bounds of an indicator from the formation-eligible population (per ``by`` date when given), applied to the sample."""
    changed=lambda:sample[name].ne(sample[name+suffix])&sample[name].notna()
    if not by:
        a,b=population[name].quantile([lo,hi]);sample[name+suffix]=sample[name].clip(a,b)
        bounds.append(dict(variable=name,lower=float(a),upper=float(b),n=int(population[name].notna().sum()),n_sample=int(sample[name].notna().sum()),
                           changed=int(changed().sum()),scope='full formation-eligible population',population='formation_eligible'))
        notes.append(dict(variable=name,suffix=suffix,formula=f"min(max(original, {float(a)}), {float(b)})",
                          limitation='Percentis na população elegível na formação (todas as datas). Original preservado.'))
        return
    groups=population.groupby(by)[name]
    lower=groups.agg(lambda s:s.quantile(lo));upper=groups.agg(lambda s:s.quantile(hi))
    sample[name+suffix]=sample[name].clip(sample[by].map(lower),sample[by].map(upper))
    flag=changed()
    for key,g in population.groupby(by):
        at=sample[by].eq(key)
        bounds.append({'variable':name,by:str(key)[:10],'lower':float(lower[key]),'upper':float(upper[key]),'n':int(g[name].notna().sum()),
                       'n_sample':int(sample.loc[at,name].notna().sum()),'changed':int(flag[at].sum()),
                       'scope':f'cross-section of formation-eligible rows at each {by}; known at formation','population':'formation_eligible'})
    notes.append(dict(variable=name,suffix=suffix,formula=f'min(max(original, p{lo*100:g}(t)), p{hi*100:g}(t)) dentro de cada {by}, percentis da população elegível na formação',
                      limitation=f'Limites calculados, em cada data ({by}), sobre as linhas que passam em todos os filtros de informação da formação, inclusive a maturação, sem exigir retorno observado. Original preservado.'))


def winsorization_changes(sample,cfg,names,population):
    """Bounds and winsorized values under the formation-eligible population against the v8 rule
    (bounds on the final sample), by variable, date and winsorization variant."""
    w=cfg['winsorization'];by=w.get('by');rows=[]
    for suffix,q in [('_winsor',w['quantiles'])]+[('_winsor_'+a['label'],a['quantiles']) for a in cfg.get('winsorization_alternatives',[])]:
        c={**cfg,'winsorization':{**w,'quantiles':q}};old=sample.copy();new=sample.copy()
        previous={(b['variable'],b.get(by)):b for b in winsorize(old,c,names,suffix=suffix)[0]}
        day=sample[by].astype(str).str[:10] if by else None
        for b in winsorize(new,c,names,suffix=suffix,population=population)[0]:
            name=b['variable'];o=previous.get((name,b.get(by)),{})
            at=day.eq(b[by]) if by else pd.Series(True,index=sample.index)
            diff=(new.loc[at,name+suffix]-old.loc[at,name+suffix]).abs()
            rows.append(dict(variable=name,suffix=suffix,date=b.get(by),population=b['population'],old_lower=o.get('lower'),old_upper=o.get('upper'),
                             new_lower=b['lower'],new_upper=b['upper'],n_population=b.get('n'),n_sample=b.get('n_sample',b.get('n')),
                             values_changed=int(diff.gt(0).sum()),max_abs_change=float(diff.max()) if diff.notna().any() else 0.0))
    return pd.DataFrame(rows)


def _is_boolean(s):
    if pd.api.types.is_bool_dtype(s.dtype):return True
    values=s.dropna()
    return s.dtype==object and len(values)>0 and values.map(lambda x:isinstance(x,(bool,np.bool_))).all()


def _day(values):
    return _date(values).dt.strftime('%Y-%m-%d')


def join_window_alerts(panel,alerts,spec=None,flag_name='janela_com_alerta'):
    """Per-window alerts keyed by (company_id, formation_date) joined to the panel. Boolean alerts absent
    from the table are False; text alerts stay null. ``janela_com_alerta`` (or ``flag_name``): any boolean
    alert, or any text alert outside ``neutral_values`` (default: concordante); numeric columns never flag."""
    spec=spec or {}
    if not {'company_id','formation_date'}<=set(alerts):raise ValueError('Alertas de janela requerem company_id e formation_date')
    a=alerts.copy();a['_day']=_day(a.formation_date);a=a.drop(columns='formation_date')
    if a.duplicated(['company_id','_day']).any():raise ValueError('Alertas de janela repetidos para a mesma companhia e data')
    columns=[c for c in a if c not in ('company_id','_day')]
    clash=[c for c in columns+[flag_name] if c in panel]
    if clash:raise ValueError('Colunas de alerta já existem no painel: '+', '.join(clash))
    keys=panel[['company_id']].assign(_day=_day(panel.formation_date))
    lost=a.merge(keys,on=['company_id','_day'],how='left',indicator=True).query("_merge=='left_only'")
    if len(lost):raise ValueError('Alertas de janela sem linha no painel: '+str(lost[['company_id','_day']].head(5).values.tolist()))
    booleans=[c for c in columns if _is_boolean(a[c])]
    joined=keys.merge(a,on=['company_id','_day'],how='left',validate='one_to_one')
    out=panel.copy()
    for c in columns:out[c]=joined[c].fillna(False).astype(bool).to_numpy() if c in booleans else joined[c].to_numpy()
    neutral=set(spec.get('neutral_values',['concordante']))
    flag=pd.Series(False,index=out.index)
    for c in spec.get('flag_columns',[c for c in columns if c in booleans or not pd.api.types.is_numeric_dtype(a[c])]):
        flag|=out[c].astype(bool) if c in booleans else out[c].notna()&~out[c].isin(neutral)
    out[flag_name]=flag
    return out,columns


def join_row_flags(panel,flags):
    """Boolean marks per row (v11.1, inputs.row_flags) keyed by (company_id, formation_date); rows absent from the
    table are False. They only feed scenario_flags and the Gretl export, never the main sample."""
    columns=[c for c in flags if c not in ('company_id','formation_date')]
    if not columns or any(not _is_boolean(flags[c]) for c in columns):raise ValueError('Marcas por linha devem ser booleanas')
    out,columns=join_window_alerts(panel,flags,{'flag_columns':[]},flag_name='_row_flag')
    return out.drop(columns='_row_flag'),columns


VALUE_CORRECTION_COLUMNS=['company_id','reference_date','variable','action','reason','evidence']


def apply_value_corrections(panel,metadata,corrections):
    """Documented corrections of panel values (v11), keyed by statement (company, reference) and variable.

    ``action`` = ``na``: the value becomes missing in the panel (every formation row of that statement) and in
    the lineage, with the reason appended; nothing is ever imputed. ``action`` = ``documented_value`` (v17): the
    value becomes ``new_value``, read from documents known at the formation (the same-document bridge of the
    FCO after a cash flow reclassification, D2), with the same trail. ``value_corrections`` lists
    ``variable:reason`` per row. Every correction must hit at least one panel row."""
    missing=[c for c in VALUE_CORRECTION_COLUMNS if c not in corrections]
    if missing:raise ValueError('Correções de valor sem as colunas: '+', '.join(missing))
    bad=corrections.loc[~corrections.action.isin(['na','documented_value'])]
    if len(bad):raise ValueError('Correção de valor só admite action=na ou documented_value (sem imputação): '+str(bad[['company_id','reference_date','variable']].head(3).values.tolist()))
    documented=corrections.action.eq('documented_value')
    if documented.any():
        values=pd.to_numeric(corrections['new_value'],errors='coerce') if 'new_value' in corrections else pd.Series(np.nan,index=corrections.index)
        if not np.isfinite(values[documented]).all():raise ValueError('Correção documented_value sem new_value numérico')
    if corrections.evidence.fillna('').str.strip().eq('').any():raise ValueError('Correção de valor sem evidência')
    p=panel.copy();meta=metadata.copy();notes=[[] for _ in range(len(p))]
    pday=_day(p.reference_date);mday=_day(meta.reference_date)
    for c in corrections.itertuples(index=False):
        if c.variable not in p:raise ValueError('Correção de valor para variável ausente no painel: '+c.variable)
        hit=p.company_id.eq(c.company_id)&pday.eq(_day(pd.Series([c.reference_date])).iloc[0])
        if not hit.any():raise ValueError(f'Correção de valor sem linha no painel: {c.company_id} {c.reference_date} {c.variable}')
        new=float(c.new_value) if c.action=='documented_value' else np.nan
        p.loc[hit,c.variable]=new
        for i in np.flatnonzero(hit.to_numpy()):notes[i].append(f'{c.variable}:{c.reason}')
        rows=meta.company_id.eq(c.company_id)&mday.eq(_day(pd.Series([c.reference_date])).iloc[0])&meta.variable.eq(c.variable)
        meta.loc[rows,'value']=new
        label='correcao_documental_valor:' if c.action=='documented_value' else 'correcao_documental_na:'
        if 'reasons' in meta:meta.loc[rows,'reasons']=meta.loc[rows,'reasons'].map(lambda x:list(x if x is not None else [])+[label+c.reason])
    p['value_corrections']=[';'.join(n) if n else None for n in notes]
    return p,meta


def recovered_flags(panel,universe,column='recovered'):
    """Company-level flag from a universe file (e.g. round14/universo_v9.parquet); absent companies are False."""
    if universe.company_id.duplicated().any():raise ValueError('Universo com companhia repetida')
    if column not in universe:raise ValueError('Universo sem a coluna '+column)
    return panel.company_id.map(universe.set_index('company_id')[column].astype(bool)).fillna(False).astype(bool)


def _fiscal_start(end,month):
    first=month%12+1
    return pd.Timestamp(end.year if end.month>=first else end.year-1,first,1)


def _months(start,end):
    return float(np.rint(((end-start).days+1)/30.4375)) if pd.notna(start) and pd.notna(end) else np.nan


def revenue_growth_period(panel,documents,metadata,spec=None):
    """Compared periods and alerts of the year-to-date revenue growth (no exclusions).

    Document: the one that supplied the current year-to-date revenue in the lineage, else the
    observation's. Expected months: from the fiscal year start given by the month of the company's
    latest DFP reference on or before the row's reference (as ``KnowledgeQuarters.fiscal_year_end_month``,
    so a change of fiscal year end is followed); without an earlier DFP, its most frequent DFP month,
    else December. Compared months: from the
    document's economic periods, the earliest start in the twelve months up to the reference date
    (current) and, for the comparative, the earliest start and the latest end in the twelve months
    before. A reported zero current revenue is an alert; a zero that the lineage does not report
    (another route or reasons) is an absence: the growth is nulled in panel and lineage, documented in
    ``revenue_growth_correction``. Returns the panel and the lineage, both copies."""
    s={**GROWTH_DEFAULTS,**(spec if isinstance(spec,dict) else {})}
    if not {'formation_date','next_formation_date','observation_document'}<=set(panel):raise ValueError('revenue_growth_period requer datas de formação comuns e observation_document')
    p=panel.copy();meta=metadata.copy()
    docs=documents.copy();docs['_starts']=docs.economic_starts.map(lambda x:tuple(sorted(x)) if x is not None else ());docs['_ends']=docs.economic_ends.map(lambda x:tuple(sorted(x)) if x is not None else ())
    conflict=docs.drop_duplicates(['document_key','_starts','_ends']).document_key.duplicated()
    if conflict.any():raise ValueError('Documento com períodos econômicos diferentes entre tabelas: '+str(docs.drop_duplicates(['document_key','_starts','_ends']).document_key[conflict].iloc[0]))
    docs=docs.drop_duplicates('document_key',keep='last').set_index('document_key')
    dfp=docs.loc[docs.document_type.eq('DFP'),['company_id','reference_date']].assign(reference_date=lambda x:_date(x.reference_date)).dropna()
    modal=dfp.groupby('company_id').reference_date.agg(lambda r:int(r.dt.month.mode().iloc[0]))
    closes={c:np.sort(g.reference_date.to_numpy()) for c,g in dfp.groupby('company_id')}
    def year_end(company,ref):
        i=np.searchsorted(closes[company],ref.to_datetime64(),side='right') if company in closes else 0
        return pd.Timestamp(closes[company][i-1]).month if i else int(modal.get(company,12))
    review=bool(s['review_starts']);day=pd.Timedelta(days=1);one_year=pd.DateOffset(years=1)
    itr_periods,itr_ytd={},{}
    if review:  # v17 (D10): the ITRs of each company and their year-to-date revenue, also of the statements no formation date used
        for company,g in docs.loc[docs.document_type.eq('ITR')].groupby('company_id'):
            itr_periods[company]=[(pd.Timestamp(r),{pd.Timestamp(x) for x in st}) for r,st in zip(g.reference_date,g._starts)]
        ytd=meta.loc[meta.variable.eq(s['current'])]
        itr_ytd=dict(zip(zip(ytd.company_id,_day(ytd.reference_date)),pd.to_numeric(ytd.value,errors='coerce')))
    def itr_confirms(company,fiscal,end,value):
        """The last ITR before ``end`` of the fiscal year started at ``fiscal`` has that start and a positive year-to-date revenue not above ``value``."""
        inside=[(r,st) for r,st in itr_periods.get(company,[]) if fiscal<r<end]
        if not inside:return False
        last=max(r for r,_ in inside);starts=set().union(*(st for r,st in inside if r==last))
        return bool(starts&{fiscal,fiscal-day}) and 0<itr_ytd.get((company,last.strftime('%Y-%m-%d')),np.nan)<=value
    current=meta.loc[meta.variable.eq(s['current'])].set_index(KEY).reindex(pd.MultiIndex.from_frame(p[KEY]))
    # A key without a lineage row reindexes to NaN (a float), not to a list.
    lineage_doc=current.component_documents.map(lambda x:x[0] if isinstance(x,(list,tuple,np.ndarray)) and len(x) else None).to_numpy() if 'component_documents' in current else [None]*len(p)
    p['revenue_growth_document']=[a if isinstance(a,str) else b for a,b in zip(lineage_doc,p.observation_document)]
    months,comparative,expected,reviewed=[],[],[],[]
    values=zip(pd.to_numeric(p[s['current']],errors='coerce'),pd.to_numeric(p[s['prior']],errors='coerce'))
    for doc,ref,company,(now_value,prior_value) in zip(p.revenue_growth_document,_date(p.reference_date),p.company_id,values):
        expected.append(_months(_fiscal_start(ref,year_end(company,ref)),ref) if pd.notna(ref) else np.nan)
        if doc not in docs.index or pd.isna(ref):months.append(np.nan);comparative.append(np.nan);reviewed.append(False);continue
        starts=[pd.Timestamp(x) for x in docs.at[doc,'_starts']];ends=[pd.Timestamp(x) for x in docs.at[doc,'_ends']]
        changed=False
        if review:  # v17: a start on the eve of the fiscal year, or of the comparative one, is that year's first day
            fiscal=_fiscal_start(ref,year_end(company,ref));eve={fiscal-day,fiscal-one_year-day}
            changed=bool(eve&set(starts));starts=[x+day if x in eve else x for x in starts]
        year=ref-pd.DateOffset(months=12)+pd.offsets.MonthEnd(0);two=year-pd.DateOffset(months=12)+pd.offsets.MonthEnd(0)
        now=[x for x in starts if year<x<=ref];before=[x for x in starts if two<x<=year];last=[x for x in ends if two<x<=year]
        current_months=_months(min(now),ref) if now else np.nan
        comparative_months=_months(min(before),max(last)) if before and last else np.nan
        if review and docs.at[doc,'document_type']=='DFP':  # v17: the typed start of a DFP against the ITRs of the same fiscal year
            if current_months!=expected[-1] and itr_confirms(company,fiscal,ref,now_value):current_months=expected[-1];changed=True
            if comparative_months!=expected[-1] and itr_confirms(company,fiscal-one_year,fiscal,prior_value):comparative_months=expected[-1];changed=True
        months.append(current_months);comparative.append(comparative_months);reviewed.append(changed)
    p['revenue_growth_months']=months;p['revenue_growth_comparative_months']=comparative;p['revenue_growth_expected_months']=expected
    if review:p['revenue_growth_start_reviewed']=reviewed
    growth=pd.to_numeric(p[s['growth']],errors='coerce');now=pd.to_numeric(p[s['current']],errors='coerce');prior=pd.to_numeric(p[s['prior']],errors='coerce')
    regular=p.revenue_growth_months.isin([3,6,9,12])&p.revenue_growth_months.eq(p.revenue_growth_comparative_months)&p.revenue_growth_months.eq(p.revenue_growth_expected_months)
    p['revenue_growth_period_irregular']=_finite(growth)&~regular
    assets=pd.to_numeric(p[s['assets']],errors='coerce')
    p['revenue_growth_prior_base_assets_pct']=100*prior*12/p.revenue_growth_comparative_months/assets.where(assets.gt(0))
    p['revenue_growth_small_base']=_finite(p.revenue_growth_prior_base_assets_pct)&p.revenue_growth_prior_base_assets_pct.lt(s['small_base_annual_pct'])
    p['revenue_current_zero']=now.eq(0)
    route=current.calculation_route.to_numpy() if 'calculation_route' in current else ['reported']*len(p)
    why=current.reasons.map(lambda x:len(x) if isinstance(x,(list,np.ndarray)) else 0).to_numpy() if 'reasons' in current else [0]*len(p)
    traced=current.variable.notna().to_numpy()
    absent=p.revenue_current_zero&pd.Series([t and (r!='reported' or n>0) for t,r,n in zip(traced,route,why)],index=p.index)
    p['revenue_growth_correction']=np.where(absent,'receita_atual_zero_por_ausencia',None)
    if absent.any():
        p.loc[absent,s['growth']]=np.nan
        hit=set(map(tuple,p.loc[absent,KEY].values));rows=meta.variable.eq(s['growth'])&pd.Series([k in hit for k in map(tuple,meta[KEY].values)],index=meta.index)
        meta.loc[rows,'value']=np.nan
        if 'reasons' in meta:meta.loc[rows,'reasons']=meta.loc[rows,'reasons'].map(lambda x:list(x if x is not None else [])+['correcao_receita_zero_por_ausencia'])
    # Previous formation date of the same company (its next formation date is this one).
    prev=p[['company_id','observation_document']].assign(_day=_day(p.next_formation_date)).rename(columns={'observation_document':'_previous'})
    p['same_statement_as_previous_date']=(p[['company_id']].assign(_day=_day(p.formation_date)).merge(prev,on=['company_id','_day'],how='left',validate='one_to_one')
                                          ._previous.eq(p.observation_document.to_numpy()).to_numpy())
    return p,meta


def growth_extremes(sample,spec=None):
    """Growth above the high cut or below the low cut, classified by the first mechanical cause."""
    s={**GROWTH_DEFAULTS,**(spec if isinstance(spec,dict) else {})};g=sample[s['feature']]
    x=sample.loc[g.gt(s['extreme_high_pct'])|g.lt(s['extreme_low_pct'])].copy()
    x['classification']=np.select([x.revenue_current_zero.eq(True),x.revenue_growth_period_irregular.eq(True),x.revenue_growth_small_base.eq(True)],
                                  ['receita_atual_zero','periodo_irregular','base_anterior_pequena'],'sem_causa_mecanica')
    keep=['estimation_id','company_id','name','formation_date','reference_date','revenue_growth_document',s['current'],s['prior'],s['feature'],
          'revenue_growth_months','revenue_growth_comparative_months','revenue_growth_expected_months','revenue_growth_prior_base_assets_pct',
          'revenue_growth_small_base','revenue_growth_period_irregular','revenue_current_zero','same_statement_as_previous_date','classification']
    return x[[c for c in keep if c in x]].sort_values(s['feature'])


def company_coverage(audit,universe,cfg):
    """Descriptive coverage per company and per company x formation date; nothing is filtered.

    Stages per date (cumulative): statement known; accounting usable (every formation-information filter
    except liquidity and maturity); security eligible (liquidity); formation eligible (maturity too);
    return observed (security eligible and every return step); final row."""
    spec=cfg['company_coverage'] if isinstance(cfg['company_coverage'],dict) else {}
    steps=return_steps(cfg);h=cfg['horizon_months'];status=f'return_status_{h}m'
    a=audit.copy();r=a.exclusion_reasons.map(set)
    a['accounting_usable']=r.map(lambda x:not x-LIQUIDITY_STEPS-steps-{MATURITY_STEP})
    a['security_eligible']=a.accounting_usable&r.map(lambda x:not x&LIQUIDITY_STEPS)
    a['return_observed']=a.security_eligible&r.map(lambda x:not x&steps)
    if 'formation_eligible' not in a:a['formation_eligible']=a.security_eligible&r.map(lambda x:MATURITY_STEP not in x)
    stage=['has_statement','accounting_usable','security_eligible','formation_eligible','return_observed','included_main']
    a['has_statement']=True
    extra=[c for c in ['reference_date','selection_reason',status] if c in a]
    companies=pd.Index(list(dict.fromkeys(list(universe.company_id)+list(a.company_id))),name='company_id')
    dates=pd.Index(sorted(a.signal_date.dropna().unique()),name='formation_date')
    grid=pd.MultiIndex.from_product([companies,dates]).to_frame(index=False)
    state=grid.merge(a[['company_id','signal_date']+stage+['primary_exclusion']+extra].rename(columns={'signal_date':'formation_date'}),
                     on=['company_id','formation_date'],how='left',validate='one_to_one')
    for c in stage:state[c]=state[c].fillna(False).astype(bool)
    # no formation row: before the company's first statement there is none (sem_demonstracao); after it, the latest known
    # statement passed the age limit with nothing newer known (demonstracao_defasada, v15)
    seen=state.groupby('company_id').has_statement.cummax().groupby(state.company_id).shift(fill_value=False).astype(bool)
    state['primary_exclusion']=state.primary_exclusion.where(state.primary_exclusion.notna(),
                                                             np.where(seen,'demonstracao_defasada','sem_demonstracao'))
    order={d:i for i,d in enumerate(dates)}
    rows=[]
    for company,g in state.groupby('company_id',sort=False):
        final=sorted(order[d] for d in g.loc[g.included_main,'formation_date'])
        runs=[];run=0
        for i,k in enumerate(final):
            run=run+1 if i and k==final[i-1]+1 else 1;runs.append(run)
        known=g.loc[g.has_statement,'formation_date'];chosen=g.loc[g.included_main,'formation_date']
        lost=g.loc[g.has_statement&~g.included_main]
        row=dict(company_id=company,in_panel=bool(g.has_statement.any()),statement_dates=int(g.has_statement.sum()),accounting_usable_dates=int(g.accounting_usable.sum()),
                 security_eligible_dates=int(g.security_eligible.sum()),formation_eligible_dates=int(g.formation_eligible.sum()),
                 return_observed_dates=int(g.return_observed.sum()),final_rows=len(final),first_statement_date=known.min(),last_statement_date=known.max(),
                 first_date=chosen.min(),last_date=chosen.max(),longest_run=max(runs,default=0),segments=sum(1 for x in runs if x==1),
                 losses_delisting=int(lost[status].eq('adjusted_close_missing_at_endpoint').sum()) if status in lost else 0,
                 losses_b3_break=int(lost[status].eq('adjustment_break_in_window').sum()) if status in lost else 0)
        row.update({'losses_'+k:int(v) for k,v in lost.primary_exclusion.value_counts().items()})
        rows.append(row)
    cov=pd.DataFrame(rows)
    codes=[c for c in cov if c.startswith('losses_') and c not in ('losses_delisting','losses_b3_break')]
    cov[codes]=cov[codes].fillna(0).astype('int64')
    for k in spec.get('short_series_thresholds',[4,8,12]):cov[f'short_series_lt_{k}']=cov.final_rows.lt(k)
    u=universe.drop_duplicates('company_id').set_index('company_id')
    cov['in_universe']=cov.company_id.isin(u.index)
    for c in ['name','included','review_class','review_decision','review_reason','recovered']:
        if c in u:cov[c]=cov.company_id.map(u[c])
    if 'reasons' in u:cov['universe_reasons']=cov.company_id.map(u.reasons.map(lambda x:';'.join(x) if x is not None and len(x) else None))
    return cov,state


def auto_scenarios(cfg,labels):
    """Sensitivity scenarios implied by the new keys, unless the configuration already names them."""
    flags=cfg.get('exclusion_flags',[]);out=[]
    # v14: without a maturity rule (minimum_prior_usable_quarters null) the other basis changes nothing, so no scenario
    if cfg.get('maturity_basis')=='formation_eligible' and cfg.get('minimum_prior_usable_quarters'):out.append(('maturacao_v8',{'maturity_basis':'usable_rows'}))
    if 'window_alerts' in cfg['inputs']:
        out.append(('sem_janelas_com_alerta',{'exclusion_flags':flags+[dict(column='janela_com_alerta',code='janela_com_alerta',return_dependent=True,
                    explanation='Janela de retorno com alerta de fonte ou de provento')]}))
    if cfg.get('revenue_growth_period'):
        out.append(('crescimento_sem_base_pequena',{'exclusion_flags':flags+[dict(column='revenue_growth_small_base',code='revenue_growth_small_base',
                    explanation='Crescimento da receita sobre base do ano anterior pequena')]}))
    if cfg.get('recovered_company'):
        out.append(('sem_recuperadas',{'exclusion_flags':flags+[dict(column='recovered_company',code='recovered_company',
                    explanation='Companhia recuperada na revisão do universo (round14)')]}))
    if 'comparability_alerts' in cfg['inputs']:
        out.append(('sem_quebra_comparabilidade',{'exclusion_flags':flags+[dict(column='quebra_comparabilidade',code='quebra_comparabilidade',
                    explanation='Indicador com quebra de comparabilidade por evento societário')]}))
    for s in cfg.get('company_flags',[]):
        out.append((s.get('scenario','sem_'+s['name']),{'exclusion_flags':flags+[dict(column=s['name'],code=s['name'],explanation=s.get('explanation',s['name']))]}))
    for label,column,text in (cfg.get('scenario_flags') or []):
        out.append((label,{'exclusion_flags':flags+[dict(column=column,code=column,explanation=text)]}))
    return [(label,patch) for label,patch in out if label not in labels]


def quality_scenarios(cfg,labels):
    """Scenarios sem_<flag> of the v11.4 quality flags; computed after every older scenario, so their lines go at the end."""
    flags=cfg.get('exclusion_flags',[])
    return [(f.get('scenario','sem_'+f['name']),{'exclusion_flags':flags+[dict(column=f['name'],code=f['name'],explanation=f.get('explanation',f['name']))]})
            for f in (cfg.get('quality_flags') or {}).get('flags',[]) if f.get('scenario','sem_'+f['name']) not in labels]


def extra_row_scenarios(spec,audit,sample,state,bounds,cfg,inputs,groups=None):
    """Rows added to the main sample by each scenario (v11.4) and their lines of sensibilidade (counts of the main sample plus the
    added rows, the added rows and the mean return). The added rows keep their formation-time regressors, winsorized with the base's
    bounds; their return is the scenario's assumption."""
    features=[f['name'] for f in cfg['features']];by=(cfg.get('winsorization') or {}).get('by')
    keep=['estimation_id','company_id','name','sector']+([groups['column']] if groups else [])+['formation_date','reference_date','signal_period','signal_period_id',
          'firm_id','cvm_code','observation_document','provider_symbol','entry_date','exit_date','primary_exclusion']+['complete_'+k for k in cfg.get('feature_sets',{})]
    tables,lines=[],[]
    def add(label,rows,returns,note):
        t=qf.extra_rows_table(rows,label,np.asarray(returns,dtype=float),bounds,by,features,lambda frame,name:admissible(frame,name,cfg),keep)
        t['scenario_note']=note;tables.append(t)
        companies=set(sample.company_id)|set(t.company_id);refs=pd.concat([sample.reference_date.astype(str),t.reference_date.astype(str)])
        lines.append(dict(scenario=label,observations=len(sample)+len(t),companies=len(companies),reference_first=refs.min(),reference_last=refs.max(),
                          added_rows=len(t),mean_return_pct=float(np.mean(np.concatenate([sample.return_future_pct.to_numpy(dtype=float),np.asarray(returns,dtype=float)])))))
    if spec.get('delisting'):
        if state is None:raise ValueError('extra_row_scenarios.delisting requer company_coverage')
        rows=qf.delisting_rows(state,audit)
        for r in (spec['delisting'] if isinstance(spec['delisting'],dict) else {}).get('returns_pct',[-30,-100]):
            add(f"deslistagem_{'menos_' if r<0 else ''}{abs(int(r))}",rows,[float(r)]*len(rows),f'retorno de {r:g}% atribuído à janela do fim da negociação')
    if spec.get('e10_bounds'):
        reconstructions=pl.read_csv(inputs['e10_reconstructions'],infer_schema_length=0).to_pandas()
        rows=qf.e10_rows(audit,reconstructions,cfg['horizon_months'],return_steps(cfg))
        both=rows.loc[rows.e10_lower_pct.notna()&rows.e10_upper_pct.notna()]
        add('e10_limite_inferior',both,both.e10_lower_pct.to_numpy(),'subscrição do E10 suspensa: direitos sem valor (retorno_sem_direito)')
        add('e10_limite_superior',both,both.e10_upper_pct.to_numpy(),'subscrição do E10 suspensa: direitos pelo preço observado ou a um tique (retorno_reconstruido)')
    for fixed in spec.get('fixed_rows') or []:  # v12: documented observations with the scenario's return
        keys=pd.DataFrame(fixed['rows'])[['company_id','formation_date','return_pct']]
        keys['_fd']=pd.to_datetime(keys.pop('formation_date'))
        rows=audit.assign(_fd=pd.to_datetime(audit.formation_date)).merge(keys,on=['company_id','_fd'],how='inner',validate='one_to_one')
        if len(rows)!=len(keys):raise ValueError(f"extra_row_scenarios.fixed_rows {fixed['label']}: observação ausente da auditoria")
        main=sample[['company_id']].assign(_fd=pd.to_datetime(sample.formation_date))
        if len(rows.merge(main,on=['company_id','_fd'])):raise ValueError(f"extra_row_scenarios.fixed_rows {fixed['label']}: observação já na amostra principal")
        add(fixed['label'],rows.drop(columns=['_fd']),rows.return_pct.to_numpy(dtype=float),fixed.get('note',''))
    for fixed in spec.get('replaced_rows') or []:  # v17: a documented alternative return for rows that stay in the main sample
        keys=pd.DataFrame(fixed['rows'])[['company_id','formation_date','return_pct']].rename(columns={'return_pct':'_alternative'})
        keys['_fd']=pd.to_datetime(keys.pop('formation_date'))
        main=sample.assign(_fd=pd.to_datetime(sample.formation_date)).merge(keys,on=['company_id','_fd'],how='left',validate='one_to_one')
        if main._alternative.notna().sum()!=len(keys):raise ValueError(f"extra_row_scenarios.replaced_rows {fixed['label']}: observação fora da amostra principal")
        rows=audit.assign(_fd=pd.to_datetime(audit.formation_date)).merge(keys,on=['company_id','_fd'],how='inner',validate='one_to_one')
        if len(rows)!=len(keys):raise ValueError(f"extra_row_scenarios.replaced_rows {fixed['label']}: observação ausente da auditoria")
        t=qf.extra_rows_table(rows.drop(columns=['_fd']),fixed['label'],rows._alternative.to_numpy(dtype=float),bounds,by,features,lambda frame,name:admissible(frame,name,cfg),keep)
        t['scenario_note']=fixed.get('note','');t['replaces_main_row']=True;tables.append(t)
        refs=sample.reference_date.astype(str)
        lines.append(dict(scenario=fixed['label'],observations=len(sample),companies=sample.company_id.nunique(),reference_first=refs.min(),reference_last=refs.max(),
                          added_rows=0,replaced_rows=len(t),mean_return_pct=float(main._alternative.fillna(main.return_future_pct).mean())))
    return (pd.concat(tables,ignore_index=True) if tables else pd.DataFrame(columns=['scenario'])),lines


def gretl_restrictions(aliases,extra=None,note=None):
    """Ready restriction lines (one block per scenario) for the exported Gretl columns; ``extra`` (v11) adds
    (label, Gretl condition kept, text) blocks; ``note`` (v11.2, ``gretl_restrictions_note``) adds comment lines."""
    lines=['# Restrições prontas para os cenários; executar depois de abrir base_gretl.csv e definir o painel.']+['# '+x for x in (note or [])]
    for column,label,text in [('revenue_growth_small_base','crescimento_sem_base_pequena','retira o crescimento sobre base do ano anterior pequena'),
                              ('janela_com_alerta','sem_janelas_com_alerta','retira as janelas com alerta de fonte ou de provento'),
                              ('recovered_company','sem_recuperadas','retira as companhias recuperadas na round14')]:
        if column in aliases:lines+=[f'# Cenário {label}: {text}.',f'smpl {aliases[column]} == 0 --restrict','smpl full']
    for label,condition,text in (extra or []):lines+=[f'# Cenário {label}: {text}.',f'smpl {condition} --restrict','smpl full']
    return '\n'.join(lines)+'\n' if len(lines)>1 else None


FALLBACK_RULES={'R1':{'feature_not_known_at_signal'},
                'R2':{'feature_not_known_at_signal','missing_or_invalid_feature','mixed_scope_feature','invalid_denominator',
                      'inconsistent_feature_components','core_internal_gap_in_feature'}}


def fallback_panel(panel,meta,cfg,previous,rule,audit,reprocess):
    """Panel where rows whose latest statement fails a statement-level step of ``rule`` take the previous
    statement known at the same formation date (``demonstracoes_anteriores`` of the formation), with the
    same instrument and return window. R1: only when a component was not yet available by the formation date;
    R2: any statement-level failure. ``reprocess`` redoes the panel-level derivations (growth period, value
    corrections) on the substituted rows. Returns the panel, the lineage and the substituted keys."""
    if rule not in FALLBACK_RULES:raise ValueError('statement_fallback: regra desconhecida '+str(rule))
    okey=cfg.get('observation_key',KEY);steps=FALLBACK_RULES[rule]
    failing=audit.loc[audit.exclusion_reasons.map(lambda r:bool(set(r)&steps)),okey]
    prev=previous.copy();prev['_day']=_day(prev.formation_date)
    keys=failing.assign(_day=_day(failing.formation_date)).merge(prev[['company_id','_day']],on=['company_id','_day'])
    p=panel.copy();p['_day']=_day(p.formation_date)
    hit=p.set_index(['company_id','_day']).index.isin(keys.set_index(['company_id','_day']).index)
    columns=[c for c in prev if c not in ('company_id','formation_date','_day') and c in p]
    replacement=p.loc[hit,['company_id','_day']].merge(prev,on=['company_id','_day'],how='left',validate='one_to_one')
    for c in columns:
        values=replacement[c].to_numpy()
        if p[c].dtype!=object and replacement[c].dtype==object:p[c]=p[c].astype(object)
        p.loc[hit,c]=values
    p['statement_fallback_used']=hit
    p,m=reprocess(p.drop(columns='_day'),meta)
    return p,m,int(hit.sum())


def statement_fallback_rows(panel,meta,cfg,previous,audit,reprocess):
    """Sensitivity rows of the fallback rules (R1, R2) listed in ``statement_fallback.scenarios``."""
    spec=cfg.get('statement_fallback') or {};rows=[]
    for rule in spec.get('scenarios',[]):
        p,m,n=fallback_panel(panel,meta,cfg,previous,rule,audit,reprocess)
        _,s,_=prepare_frame(p,m,cfg)
        rows.append(dict(scenario='demonstracao_anterior_'+rule,observations=len(s),companies=s.company_id.nunique(),reference_first=s.reference_date.min(),
                         reference_last=s.reference_date.max(),substituted_rows=n,rows_with_fallback=int(s.statement_fallback_used.sum())))
    return rows


def minimum_observation_scenarios(sample,spec):
    """Counts per company in the final sample (ex post) and the sample kept by each threshold, in the main
    sample and, with ``common_set``, in the common sample counted on its own rows; nothing is filtered."""
    sets=spec.get('common_set');n=sample.groupby('company_id').company_id.transform('size')
    sample['company_rows_main']=n.astype('int64');rows=[];extra=[]
    if sets:
        common=sample['complete_'+sets].astype(bool)
        sample['company_rows_common']=sample.company_id.map(sample.loc[common].groupby('company_id').size()).fillna(0).astype('int64')
    for k in spec['thresholds']:
        keep=sample.company_rows_main.ge(k)
        rows.append(dict(scenario=f'minimo_{k}_obs',observations=int(keep.sum()),companies=int(sample.loc[keep,'company_id'].nunique()),
                         reference_first=sample.loc[keep,'reference_date'].min(),reference_last=sample.loc[keep,'reference_date'].max()))
        extra.append((f'minimo_{k}_obs',f'n_firm_main >= {k}',f'mantém as companhias com pelo menos {k} linhas na amostra principal (contagem ex post)'))
        if sets and spec.get('gretl_common'):  # v11.2: both ways of counting inside the common sample, ready for Gretl
            extra.append((f'minimo_{k}_obs_principal_na_comum',f'complete_common == 1 && n_firm_main >= {k}',
                          f'amostra comum das companhias com pelo menos {k} linhas na principal (contagem na principal, depois o recorte da comum)'))
            extra.append((f'minimo_{k}_obs_comum',f'complete_common == 1 && n_firm_common >= {k}',
                          f'amostra comum das companhias com pelo menos {k} linhas dentro da própria amostra comum (cenário minimo_{k}_obs_comum)'))
        if sets:
            keep=common&sample.company_rows_common.ge(k)
            rows.append(dict(scenario=f'minimo_{k}_obs_comum',observations=int(keep.sum()),companies=int(sample.loc[keep,'company_id'].nunique()),
                             reference_first=sample.loc[keep,'reference_date'].min(),reference_last=sample.loc[keep,'reference_date'].max()))
    return rows,extra


def execute(config_path):
    config_path=Path(config_path).resolve();cfg=load_config_file(config_path);resolve=lambda p:(config_path.parent/p).resolve()
    inputs={k:([resolve(x) for x in v] if isinstance(v,list) else resolve(v)) for k,v in cfg['inputs'].items()}
    files=[p for v in inputs.values() for p in (v if isinstance(v,list) else [v])]
    hashes={str(p):compute_file_sha256(p) for p in files}
    code_hash=code_signature('marketdata.services.estimation_preparation');config_hash=compute_text_sha256(config_path)  # import closure, not only this file; v15.5: config hash with LF line endings
    signature=hashlib.sha256(json.dumps(dict(cfg=cfg,inputs=hashes,code=code_hash),sort_keys=True).encode()).hexdigest()
    out=resolve(cfg['output']);manifest=out/'manifest.json'
    if manifest.exists():
        old=json.loads(manifest.read_text('utf8'))
        if old['signature']!=signature:raise ValueError('Changed configuration/code/inputs; choose a new output directory')
        if all((out/p).exists() and compute_file_sha256(out/p)==v for p,v in old['outputs'].items()):
            print('Verified existing delivery; no duplication');return old
        raise ValueError('Existing delivery changed; choose a new output directory')
    if out in files:raise ValueError('Output collides with input')
    population_rule=(cfg.get('winsorization') or {}).get('population')
    if population_rule not in (None,'sample','formation_eligible'):raise ValueError('winsorization.population desconhecida: '+str(population_rule))
    final=out;out=begin_output(final);manifest=out/'manifest.json'  # written in <out>.partial, published at the end
    parquet_only=set((cfg.get('csv_outputs') or {}).get('parquet_only',[]))  # v11.4: large audit tables only in Parquet
    def save(name,df):table(out,name,pl.from_pandas(df) if isinstance(df,pd.DataFrame) else df,csv=name not in parquet_only)
    panel=pl.read_parquet(inputs['panel']).to_pandas()
    variables=list(dict.fromkeys(v for f in cfg['features'] for v in lineage_dependencies(f,cfg)))
    # Scenario feature sets need their own lineage; the main sample uses only its features.
    scenario_features=[f for _,patch in cfg.get('sensitivity_scenarios',[]) for f in patch.get('features',[])]
    lineage_variables=list(dict.fromkeys(variables+[v for f in scenario_features for v in lineage_dependencies(f,cfg)]))
    growth_spec=cfg.get('revenue_growth_period')
    if growth_spec:
        gs={**GROWTH_DEFAULTS,**(growth_spec if isinstance(growth_spec,dict) else {})}
        lineage_variables=list(dict.fromkeys(lineage_variables+[gs['current'],gs['growth']]))
    lineage=pl.scan_parquet(inputs['lineage'])
    meta= lineage.filter(pl.col('variable').is_in(lineage_variables)).select(KEY+['variable','value','result_available_from','result_known_at_observation_cutoff','accepted_series_source_scopes']+[c for c in ['unit','consolidated','source_consolidated','component_documents','calculation_route','reasons'] if c in lineage.collect_schema()]).collect().to_pandas()
    universe=pl.read_parquet(inputs['universe']).to_pandas()
    registry=pl.read_parquet(inputs['registry']).select(pl.col('internal_company_id').alias('company_id'),pl.col('setor_atividade_cvm').alias('sector'),pl.col('codigo_cvm').alias('cvm_code'),'cnpj_digits').to_pandas()
    registry=registry.drop_duplicates('company_id')
    panel=panel.merge(registry,on='company_id',validate='many_to_one',how='left')
    for p in cfg.get('company_periods') or []:  # v11: documented sector of the period (FCA in force) instead of the current registry sector
        if p.get('sector'):
            day=pd.to_datetime(panel[cfg['signal_column']]);inside=panel.company_id.eq(p['company_id'])
            if p.get('start'):inside&=day.ge(pd.Timestamp(p['start']))
            if p.get('end'):inside&=day.le(pd.Timestamp(p['end']))
            panel.loc[inside,'sector']=p['sector']
    apply_sector_periods(panel,cfg.get('sector_periods'),cfg['signal_column'])
    groups=cfg.get('sector_groups')
    if groups:panel[groups['column']]=sector_groups(panel.sector,groups)
    if cfg.get('gretl_export'):
        ids=registry.loc[registry.company_id.isin(panel.company_id),['company_id','cvm_code']].copy()
        codes=pd.to_numeric(ids.cvm_code,errors='coerce')
        valid=codes.notna().all() and codes.gt(0).all() and codes.mod(1).eq(0).all() and codes.nunique()==len(ids)
        if not valid:raise ValueError('CVM codes are not unique numeric company identifiers; supply an explicit stable mapping')
        panel['firm_id']=pd.to_numeric(panel.cvm_code).astype('int64')
        save('identificadores_empresas',ids.assign(firm_id=codes.astype('int64')))
    market=pl.read_parquet(inputs['returns']).filter(pl.col('horizon_months')==cfg['horizon_months']).to_pandas()
    okey=cfg.get('observation_key',KEY)
    mcols=okey+['instrument_id','provider_symbol','entry','exit','return_yahoo_adj','entry_snapshot','exit_snapshot','entry_chart_sha256','exit_chart_sha256','entry_price_source','exit_price_source']
    market=market[mcols].rename(columns={c:'source_'+c for c in mcols if c not in okey})
    panel=panel.merge(market,on=okey,validate='one_to_one',how='left')
    h=cfg['horizon_months'];available=panel[f'return_yahoo_adj_{h}m'].notna()
    for a,b in [(f'return_yahoo_adj_{h}m','source_return_yahoo_adj'),('instrument_id','source_instrument_id'),('provider_symbol','source_provider_symbol')]:
        if not panel.loc[available,a].eq(panel.loc[available,b]).all():raise ValueError('Frozen market join mismatch: '+a)
    for a,b in [(f'entry_{h}m','source_entry'),(f'exit_{h}m','source_exit')]:
        if not _date(panel.loc[available,a]).eq(_date(panel.loc[available,b])).all():raise ValueError('Frozen date join mismatch')
    # Optional v9 columns (each behind its own key); absent keys leave the panel untouched.
    new_columns=[];alert_columns=[]
    if cfg.get('return_timing_columns'):new_columns+=TIMING_COLUMNS
    if 'window_alerts' in inputs:
        path=inputs['window_alerts']
        panel,alert_columns=join_window_alerts(panel,(pl.read_csv(path) if path.suffix.lower()=='.csv' else pl.read_parquet(path)).to_pandas(),cfg.get('window_alerts'))
        alert_columns+=['janela_com_alerta'];new_columns+=alert_columns
    if cfg.get('recovered_company'):
        spec=cfg['recovered_company'] if isinstance(cfg['recovered_company'],dict) else {}
        source=universe if spec.get('input','universe')=='universe' else pl.read_parquet(inputs[spec['input']]).to_pandas()
        panel['recovered_company']=recovered_flags(panel,source,spec.get('column','recovered'));new_columns+=['recovered_company']
    for spec in cfg.get('company_flags',[]):  # v11: other company-level marks of the universe (e.g. companies new in v11)
        source=universe if spec.get('input','universe')=='universe' else pl.read_parquet(inputs[spec['input']]).to_pandas()
        panel[spec['name']]=recovered_flags(panel,source,spec['column']);new_columns+=[spec['name']]
    row_flag_columns=[]
    if 'row_flags' in inputs:
        path=inputs['row_flags'];panel,row_flag_columns=join_row_flags(panel,(pl.read_csv(path) if path.suffix.lower()=='.csv' else pl.read_parquet(path)).to_pandas())
        new_columns+=row_flag_columns
    comparability_columns=[]
    if 'comparability_alerts' in inputs:
        path=inputs['comparability_alerts'];table_=(pl.read_csv(path,try_parse_dates=False) if path.suffix.lower()=='.csv' else pl.read_parquet(path)).to_pandas()
        flags_=[c for c in COMPARABILITY_COLUMNS if c in table_]
        panel,comparability_columns=join_window_alerts(panel,table_,{'flag_columns':flags_,'neutral_values':[]},flag_name='quebra_comparabilidade')
        comparability_columns+=['quebra_comparabilidade'];new_columns+=comparability_columns
    documents=vc=None
    if growth_spec:
        documents=pd.concat([pl.read_parquet(p).select('document_key','company_id','document_type','reference_date','economic_starts','economic_ends').to_pandas()
                             for p in (inputs['documents'] if isinstance(inputs['documents'],list) else [inputs['documents']])],ignore_index=True)
        panel,meta=revenue_growth_period(panel,documents,meta,growth_spec);new_columns+=GROWTH_COLUMNS
        if gs['review_starts']:new_columns+=['revenue_growth_start_reviewed']  # v17
    if 'value_corrections' in inputs:
        path=inputs['value_corrections'];vc=(pl.read_csv(path,infer_schema_length=0) if path.suffix.lower()=='.csv' else pl.read_parquet(path)).to_pandas()
        panel,meta=apply_value_corrections(panel,meta,vc);new_columns+=['value_corrections']
    quality=cfg.get('quality_flags') or {}
    quality_columns=[]
    if quality.get('flags'):  # v11.4: marks only; scenarios sem_<name> exclude them
        scale_panel=pl.read_parquet(inputs['scale_panel'],columns=['company_id','reference_date','assets']) if 'scale_panel' in inputs else None
        panel=qf.flag_columns(panel,quality['flags'],cfg['horizon_months'],scale_panel)
        quality_columns+=[f['name'] for f in quality['flags']]
    if quality.get('fca_sector'):
        mapping={**((cfg.get('sector_groups') or {}).get('mapping',{})),**(quality['fca_sector'].get('mapping_extra') or {})}
        archives=inputs['fca_archives'] if isinstance(inputs['fca_archives'],list) else [inputs['fca_archives']]
        panel=qf.fca_sector_columns(panel,archives,mapping,cfg.get('signal_column','formation_date'),registry_fallback=quality['fca_sector'].get('registry_fallback') or ())
        quality_columns+=['setor_fca_na_data','macrossetor_fca_na_data']
    if quality.get('dividend_test_state'):
        panel=qf.dividend_test_state(panel,cfg['horizon_months'],pl.read_parquet(inputs['v9_window_alerts']).to_pandas(),pl.read_parquet(inputs['v9_returns']).to_pandas())
        quality_columns+=['provento_repetido_estado']
    annual_tables={}  # v17: the previous fiscal year of the ttm_bridge checks, by input and column
    def bridge_operands(p):
        for rule in bridge_rules(cfg):
            key=(rule.get('annual_input'),rule['current'])
            if key[0] and key not in annual_tables:
                annual_tables[key]=pl.read_parquet(inputs[key[0]],columns=['company_id','reference_date','document_type',key[1]]).to_pandas()
            p[rule['annual']]=prior_fiscal_year(p,annual_tables[key] if key[0] else p,key[1])
        return p
    panel=bridge_operands(panel)
    def reprocess(p,m):
        if growth_spec:p,m=revenue_growth_period(p,documents,m,growth_spec)
        if vc is not None:p,m=apply_value_corrections(p,m,vc)
        return bridge_operands(p),m
    if f"return_suspension_{cfg['horizon_months']}m" in panel:new_columns+=[f"return_suspension_{cfg['horizon_months']}m"]
    if 'scope_equivalence' in inputs:  # v15 B3: catalog (company_id, reference_date, variable) of mixed-scope variables proven equivalent
        path=inputs['scope_equivalence'];e=(pl.read_csv(path,infer_schema_length=0) if path.suffix.lower()=='.csv' else pl.read_parquet(path)).to_pandas()
        e=e[KEY+['variable']].drop_duplicates().assign(scope_equivalence_b3=True)
        e['reference_date']=_date(e.reference_date).dt.strftime('%Y-%m-%d');ref_text=_date(meta.reference_date).dt.strftime('%Y-%m-%d')
        meta=meta.assign(_ref=ref_text).merge(e.rename(columns={'reference_date':'_ref'}),on=['company_id','_ref','variable'],how='left').drop(columns='_ref')
        meta['scope_equivalence_b3']=meta.scope_equivalence_b3.fillna(False).astype(bool);new_columns+=['escopo_equivalente_b3']
    for c in ('entry_roll_sessions','exit_roll_sessions'):  # v15 endpoint roll (B2): the mark of the rule in the base
        if f"{c}_{cfg['horizon_months']}m" in panel:
            panel[c]=pd.to_numeric(panel[f"{c}_{cfg['horizon_months']}m"],errors='coerce').fillna(0).astype('int64');new_columns+=[c]
    fallback=cfg.get('statement_fallback');previous=None
    if fallback:
        previous=pl.read_parquet(inputs['fallback_panel']).to_pandas()
        if fallback.get('apply'):
            first,_,_=prepare_frame(panel,meta,cfg)
            panel,meta,_=fallback_panel(panel,meta,cfg,previous,fallback['apply'],first,reprocess)
            new_columns+=['statement_fallback_used']
        else:panel['statement_fallback_used']=False
    audit,sample,losses=prepare_frame(panel,meta,cfg)
    if cfg.get('maturity_predecessors'):new_columns+=['maturity_via_predecessor']  # v12.1
    if cfg.get('prior_eligible_count'):new_columns+=['prior_eligible_formations']  # v12.2
    if cfg.get('formation_known_date'):new_columns+=['formation_known_date']  # v17
    names=['return_future_pct']+[f['name'] for f in cfg['features']]
    population=audit.loc[audit.formation_eligible] if population_rule=='formation_eligible' else None
    bounds,winsor_notes=winsorize(sample,cfg,names,population=population)
    alternatives={}
    for alt in cfg.get('winsorization_alternatives',[]):
        b,n=winsorize(sample,{**cfg,'winsorization':{**cfg['winsorization'],'quantiles':alt['quantiles']}},names,suffix='_winsor_'+alt['label'],population=population)
        alternatives[alt['label']]=b;winsor_notes+=n
    if population is not None:save('mudancas_winsorizacao',winsorization_changes(sample,cfg,names,population))
    if growth_spec:extremes=growth_extremes(sample,growth_spec);save('crescimento_extremos',extremes)
    sample['return_extreme_review']=sample.return_raw.abs().gt(cfg['extreme_return_abs_flag'])
    minimum_rows,minimum_restrictions=[],[]
    if cfg.get('minimum_observation_scenarios'):
        minimum_rows,minimum_restrictions=minimum_observation_scenarios(sample,cfg['minimum_observation_scenarios'])
        new_columns+=[c for c in ['company_rows_main','company_rows_common'] if c in sample]
    new_columns+=quality_columns  # v11.4: after every older column, so the earlier column order is kept
    cols=['estimation_id','company_id','name','cvm_code','cnpj_digits','sector','signal_period','signal_period_id','signal_year','accounting_year','reference_date','signal_date','model_available_from','statement_age_days','non_civil_accounting_end','observation_document','document_type','filing_version','first_version_missing_alert','source_scope_label','scope_inherited','comparability_policy','instrument_id','ticker','isin','provider_symbol','occurrence_start','occurrence_end','entry_date','target_date','exit_date','entry_adjusted_close','exit_adjusted_close','horizon_months','return_source','return_direction','return_raw','return_future_pct','return_extreme_review','b3_both_endpoints','presence','expected_sessions','covered_sessions','traded_sessions','window_start','window_end','coverage_fraction','full_history','mean_daily_volume']
    cols+=list(dict.fromkeys(variables+[f['name'] for f in cfg['features']]+cfg.get('positive_denominators',[])+cfg.get('export_columns',[])))
    cols+=[c for c in sample if c.endswith(('_available_from','_known_at_signal','_mixed_scope','_small_warning','_winsor','_components_consistent','_admissible','_cutoff_mark','_routes')) or c.startswith(('source_entry_','source_exit_')) or '_winsor_' in c]
    cols+=['model_all_known_at_signal','model_any_mixed_scope',f'quality_alerts_{h}m',f'off_calendar_rows_in_path_{h}m','feature_internal_gap','feature_internal_gap_causes',
           'formation_date','next_formation_date','instrument_carried_from','endpoints_observed','split']+['complete_'+k for k in cfg.get('feature_sets',{})]
    if cfg.get('benchmark'):cols+=['benchmark_symbol','benchmark_return_pct','excess_return_pct','benchmark_available']
    cols+=[a['name'] for a in cfg.get('alternative_returns',[])]
    if groups:cols+=[groups['column']]
    cols+=new_columns
    cols=list(dict.fromkeys(c for c in cols if c in sample));sample=sample[cols]
    save('base_principal',sample);save('observacoes_auditadas',audit);save('filtros_perdas',losses)
    gretl_aliases=cfg.get('gretl_export',{}).get('columns',{});gretl_na={}
    if cfg.get('gretl_export'):
        import re
        # New columns go to Gretl under short names unless configured; booleans as 0/1.
        added={c:GRETL_NAMES.get(c,c) for c in new_columns if c in sample and c not in gretl_aliases and (c in GRETL_NAMES or c in alert_columns)}
        added|={s['name']:s['gretl'] for s in cfg.get('company_flags',[]) if s.get('gretl') and s['name'] in sample}
        added|={f['name']:f['gretl'] for f in quality.get('flags',[]) if f.get('gretl') and f['name'] in sample}
        if (quality.get('fca_sector') or {}).get('gretl') and 'macrossetor_fca_na_data' in sample:added['macrossetor_fca_na_data']=quality['fca_sector']['gretl']
        # v11: admissibility of each winsorized regressor, next to its Gretl name (<alias>_ok).
        added|={f['name']+'_admissible':gretl_aliases[f['name']][:28]+'_ok' for f in cfg['features']
                if f['name']+'_admissible' in sample and f['name'] in gretl_aliases}
        added|={c:GRETL_NAMES.get(c,c) for c in row_flag_columns if c in sample and c not in gretl_aliases}
        aliases=gretl_aliases={**gretl_aliases,**added}
        if len(set(aliases.values()))!=len(aliases) or any(not re.fullmatch(r'[A-Za-z][A-Za-z0-9_]{0,30}',x) for x in aliases.values()):
            from collections import Counter
            raise ValueError('Invalid or duplicate Gretl variable names: '+str(sorted({x for x,n in Counter(aliases.values()).items() if n>1}|{x for x in aliases.values() if not re.fullmatch(r'[A-Za-z][A-Za-z0-9_]{0,30}',x)})))
        g=sample[list(aliases)].rename(columns=aliases)
        if cfg['gretl_export'].get('inadmissible_originals_as_na'):
            # v11.1: an original regressor value that is not admissible (its winsorized copy is NA) is NA in Gretl too.
            for f in cfg['features']:
                if f['name'] in aliases and f['name']+'_admissible' in sample:
                    bad=~sample[f['name']+'_admissible'].eq(True)&sample[f['name']].notna()
                    g.loc[bad.to_numpy(),aliases[f['name']]]=np.nan;gretl_na[f['name']]=int(bad.sum())
        for column,feature in (cfg['gretl_export'].get('source_columns_as_na') or {}).items():
            # v15.5: a raw source column exported next to a regressor is NA in Gretl where that regressor is not known at the signal
            if column not in aliases or feature+'_known_at_signal' not in sample:
                raise ValueError(f'gretl_export.source_columns_as_na: {column} fora do Gretl ou {feature} sem _known_at_signal')
            bad=~sample[feature+'_known_at_signal'].eq(True)&sample[column].notna()
            g.loc[bad.to_numpy(),aliases[column]]=np.nan;gretl_na[column]=int(bad.sum())
        if cfg['gretl_export'].get('booleans_as_integers'):  # Gretl codes text booleans as 1/2; export 0/1
            for c in g.columns:
                if g[c].dtype==bool:g[c]=g[c].astype('int64')
        for c in new_columns:
            if c in aliases and pd.api.types.is_bool_dtype(g[aliases[c]].dtype):g[aliases[c]]=g[aliases[c]].astype('Int64')
        if g.duplicated([aliases['firm_id'],aliases['signal_period_id']]).any():raise ValueError('Duplicate numeric panel keys')
        save('base_gretl',g)
        extra=[]
        if 'quebra_comparabilidade' in aliases:extra.append(('sem_quebra_comparabilidade',f"{aliases['quebra_comparabilidade']} == 0",'retira os indicadores com quebra de comparabilidade por evento societário'))
        if cfg.get('statement_reuse_scenario') and 'same_statement_as_previous_date' in aliases:
            extra.append(('sem_demonstracao_repetida',f"{aliases['same_statement_as_previous_date']} == 0",'retira as linhas que repetem a demonstração da data anterior'))
        for s in cfg.get('company_flags',[]):
            if s.get('gretl') and s['name'] in aliases:extra.append((s.get('scenario','sem_'+s['name']),f"{aliases[s['name']]} == 0",s.get('explanation','')))
        sets=(cfg.get('minimum_observation_scenarios') or {}).get('common_set')
        if 'company_rows_main' in aliases:
            common_ok='company_rows_common' in aliases and sets and 'complete_'+sets in aliases
            extra+=[(l,c.replace('n_firm_main',aliases['company_rows_main']).replace('n_firm_common',aliases.get('company_rows_common','n_firm_common'))
                     .replace('complete_common',aliases.get('complete_'+(sets or ''),'complete_common')),t) for l,c,t in minimum_restrictions if common_ok or 'complete_common' not in c]
        for label,column,text in (cfg.get('scenario_flags') or []):
            if column in row_flag_columns and column in aliases:extra.append((label,f"{aliases[column]} == 0",text))
        for f in quality.get('flags',[]):
            if f['name'] in aliases:extra.append((f.get('scenario','sem_'+f['name']),f"{aliases[f['name']]} == 0",f.get('explanation',f['name'])))
        restrictions=gretl_restrictions({c:aliases[c] for c in new_columns if c in aliases},extra,cfg.get('gretl_restrictions_note'))
        if restrictions:(out/'restricoes_gretl.inp').write_text(restrictions,'utf8')
    save('metadados_regressoras',meta);save('limites_winsorizacao',pd.DataFrame(bounds))
    for label,b in alternatives.items():save('limites_winsorizacao_'+label,pd.DataFrame(b))
    coverage=[]
    for f in cfg['features']:
        coverage.append(dict(variable=f['source'],observations=len(audit),available=int(_finite(audit[f['name']]).sum()),known_and_present=int((_finite(audit[f['name']])&audit[f['name']+'_known_at_signal']).sum()),selected=int(_finite(sample[f['name']]).sum())))
    save('cobertura_variaveis',pd.DataFrame(coverage))
    save('descritivas_originais',descriptive_tables(sample,cfg['features'])[0])
    for name,df in zip(['descritivas','correlacoes','variacao_interna','colinearidade'],descriptive_tables(sample,cfg['features'],cfg.get('estimation_columns'),cfg.get('collinearity_sets'))):save(name,df)
    for label in alternatives:
        if cfg.get('estimation_columns'):
            alt_cols=[c+'_'+label if c.endswith('_winsor') else c for c in cfg['estimation_columns']]
            save('descritivas_'+label,descriptive_tables(sample,cfg['features'],alt_cols)[0])
    save('por_ano',sample.groupby('accounting_year').agg(observations=('company_id','size'),companies=('company_id','nunique')).reset_index())
    save('por_ano_sinal',sample.groupby('signal_year').agg(observations=('company_id','size'),companies=('company_id','nunique')).reset_index())
    by=sample.groupby(['company_id','name'],dropna=False).agg(observations=('signal_period_id','size'),first_reference=('reference_date','min'),last_reference=('reference_date','max'),first_signal_period=('signal_period_id','min'),last_signal_period=('signal_period_id','max')).reset_index()
    by['possible_signal_quarters']=by.last_signal_period-by.first_signal_period+1;by['within_span_density']=by.observations/by.possible_signal_quarters
    save('por_empresa',by)
    sectors=universe.merge(registry,on='company_id',validate='one_to_one',how='left').groupby('sector',dropna=False).agg(original_companies=('company_id','size'),previously_released=('included','sum')).reset_index()
    sectors=sectors.merge(sample.groupby('sector',dropna=False).agg(selected_companies=('company_id','nunique'),selected_observations=('company_id','size')).reset_index(),on='sector',how='left').fillna({'selected_companies':0,'selected_observations':0})
    save('composicao_setorial',sectors)
    if groups:
        save('composicao_macrossetor',sample.groupby(groups['column'],dropna=False).agg(companies=('company_id','nunique'),observations=('company_id','size'),
             sectors=('sector','nunique')).reset_index())
    repeated=audit.loc[audit.primary_exclusion.isin(['repeated_investment_window','another_signal_in_quarter'])]
    save('janelas_removidas',repeated[KEY+['signal_date','signal_period','entry_date','exit_date','primary_exclusion']])
    overlap=sample.sort_values(['company_id','entry_date']).copy()
    overlap['previous_max_exit']=overlap.groupby('company_id').exit_date.transform(lambda s:s.cummax().shift())
    overlap['overlaps_previous_return']=overlap.entry_date.le(overlap.previous_max_exit)
    overlap_columns=['estimation_id','company_id','entry_date','exit_date','previous_max_exit','overlaps_previous_return']
    split_overlap=cfg.get('overlap_report')=='split'
    if cfg.get('overlap_report') not in (None,'split'):raise ValueError('overlap_report desconhecido: '+str(cfg.get('overlap_report')))
    if split_overlap:
        # v11.1: overlaps_previous_return counts an entry on the previous exit day; that is a shared endpoint, not an overlap.
        overlap['shares_previous_endpoint']=overlap.entry_date.eq(overlap.previous_max_exit)
        overlap['strict_overlap_previous_return']=overlap.entry_date.lt(overlap.previous_max_exit)
        overlap_columns+=['shares_previous_endpoint','strict_overlap_previous_return']
    save('sobreposicoes',overlap[overlap_columns])
    holes=sample_gaps(audit,sample);save('lacunas_amostra',holes)
    if cfg.get('company_coverage'):
        spec=cfg['company_coverage'] if isinstance(cfg['company_coverage'],dict) else {}
        source=universe if spec.get('input','universe')=='universe' else pl.read_parquet(inputs[spec['input']]).to_pandas()
        company_table,company_dates=company_coverage(audit,source,cfg)
        save('cobertura_empresas',company_table);save('estado_empresa_data',company_dates)
    # Alternatives are counts, not competing exported panels.
    sensitivity=[]
    default_scenarios=[('main',{}),('without_b3_endpoint_requirement',{'require_b3_endpoints':False}),('without_age_limit',{'maximum_statement_age_days':None}),('without_growth',{'features':[f for f in cfg['features'] if f['source'] not in {'revenue_ttm_yoy','revenue_ttm_yoy_panel'}],'positive_denominators':[x for x in cfg['positive_denominators'] if x!='revenue_ttm_prior_year_at_current_cutoff']}),('references_2012_2024',{'reference_start':'2012-01-01','reference_end':'2024-12-31'}),('references_2015_2024',{'reference_start':'2015-01-01','reference_end':'2024-12-31'})]
    scenarios=list(cfg.get('sensitivity_scenarios',default_scenarios))
    for label,patch in scenarios+auto_scenarios(cfg,{label for label,_ in scenarios}):
        _,s,_=prepare_frame(panel,meta,{**cfg,**patch});sensitivity.append(dict(scenario=label,observations=len(s),companies=s.company_id.nunique(),reference_first=s.reference_date.min(),reference_last=s.reference_date.max()))
    sensitivity+=minimum_rows
    if fallback and not fallback.get('apply'):sensitivity+=statement_fallback_rows(panel,meta,cfg,previous,audit,reprocess)
    for label,patch in quality_scenarios(cfg,{s['scenario'] for s in sensitivity}):  # v11.4: after the older lines
        _,s,_=prepare_frame(panel,meta,{**cfg,**patch});sensitivity.append(dict(scenario=label,observations=len(s),companies=s.company_id.nunique(),reference_first=s.reference_date.min(),reference_last=s.reference_date.max()))
    if cfg.get('extra_row_scenarios'):  # v11.4: windows added to the main sample in a scenario (the main sample does not change)
        extra_rows,extra_sensitivity=extra_row_scenarios(cfg['extra_row_scenarios'],audit,sample,company_dates if cfg.get('company_coverage') else None,
                                                         bounds,cfg,inputs,groups)
        save('cenarios_linhas_adicionais',extra_rows);sensitivity+=extra_sensitivity
    save('sensibilidade',pd.DataFrame(sensitivity))
    horizons=[]
    for horizon in cfg.get('horizon_alternatives',[3,6,12]):
        if f'entry_{horizon}m' not in panel:continue  # the panel carries only the configured windows
        a,s,_=prepare_frame(panel,meta,{**cfg,'horizon_months':horizon})
        save('estado_horizonte_'+str(horizon),a[KEY+['signal_date','entry_date','target_date','exit_date','horizon_state','included_main','primary_exclusion']])
        horizons.append(dict(horizon_months=horizon,available_returns=int(a.return_available.sum()),selected_rows=len(s),selected_companies=s.company_id.nunique()))
    save('cobertura_horizontes',pd.DataFrame(horizons))
    endpoint_column='endpoints_observed' if cfg.get('endpoint_observed_columns') else 'b3_both_endpoints'
    save('extremos_inspecao',audit.loc[audit.return_raw.notna()].assign(abs_return=lambda x:x.return_raw.abs()).nlargest(15,'abs_return')[KEY+['name','ticker','entry_date','exit_date','entry_adjusted_close','exit_adjusted_close','return_raw','included_main','primary_exclusion','exclusion_reasons',endpoint_column,'presence','source_entry_snapshot','source_exit_snapshot']])
    comparison=universe.merge(by[['company_id','observations']],on='company_id',how='left',validate='one_to_one');comparison['observations']=comparison.observations.fillna(0).astype(int)
    comparison['used_in_main']=comparison.observations.gt(0);save('universo_amostra',comparison)
    dictionary=[dict(variable='return_future_pct',definition='Retorno futuro percentual absoluto (não relativo a benchmark) com Adjusted Close Yahoo',formula='100 × (preço ajustado de saída / entrada − 1)',unit='pontos percentuais',limitation='Não é retorno total auditado nem garantia de execução'),
       dict(variable='signal_period_id',definition='Trimestre civil do recebimento CVM, usado como índice temporal da estimação; não altera referência fiscal',formula='ano do sinal × 4 + trimestre − 1',unit='inteiro',limitation='Sinais em dias diferentes do mesmo trimestre não têm janelas idênticas')]
    for f in cfg['features']:dictionary.append(dict(variable=f['name'],definition=f['definition'],formula=f['formula'],unit=f['unit'],limitation=f['limitation']))
    for w in winsor_notes:dictionary.append(dict(variable=w['variable']+w.get('suffix','_winsor'),definition='Versão tratada de '+w['variable'],formula=w['formula'],unit='pontos percentuais',limitation=w['limitation']))
    dictionary+=cfg.get('dictionary',[])
    defined={item['variable'] for item in dictionary}
    fixed=cfg.get('dictionary_fixes')  # v11.3.1: winsorized copies keep the original unit; company flags use their own explanation
    company_flag_text={s['name']:s.get('explanation','') for s in cfg.get('company_flags',[])}
    for c in new_columns:
        if c in sample and c not in defined:
            default=(('Marca por linha (tabela inputs.row_flags)','booleano','Não exclui; cenário em scenario_flags.') if c in row_flag_columns else
                     ('Alerta da janela de retorno (tabela inputs.window_alerts)','booleano' if c in sample and pd.api.types.is_bool_dtype(sample[c].dtype) else 'categoria',''))
            if fixed and c in company_flag_text:
                default=(company_flag_text[c] or 'Marca por companhia (company_flags)','booleano','Marca por companhia; não exclui. Cenário em company_flags.')
            quality_flag=next((f for f in quality.get('flags',[]) if f['name']==c),None)
            if quality_flag:
                default=(quality_flag.get('explanation',c),'booleano',f"Marca de qualidade; não exclui. Cenário {quality_flag.get('scenario','sem_'+c)}."+(' '+quality_flag['limitation'] if quality_flag.get('limitation') else ''))
            definition,unit,limitation=NEW_DICTIONARY.get(c,default)
            dictionary.append(dict(variable=c,definition=definition,formula='',unit=unit,limitation=limitation))
    if fixed:
        units={item['variable']:item['unit'] for item in dictionary}
        for item in dictionary:
            for w in winsor_notes:
                if item['variable']==w['variable']+w.get('suffix','_winsor') and units.get(w['variable']):
                    item['unit']=units[w['variable']]
    if cfg.get('dictionary_complete'):  # v11.4: every exported column documented (configuration entries plus suffix rules)
        defined={item['variable'] for item in dictionary}
        for c in list(sample.columns)+[c for c in gretl_aliases if c in sample]:
            entry=None if c in defined else suffix_dictionary_entry(c,defined)
            if entry:dictionary.append(entry);defined.add(c)
    overrides=cfg.get('dictionary_overrides') or {}  # v15.2: replace fields of an entry already defined
    if overrides:
        entries={item['variable']:item for item in dictionary}
        missing=sorted(set(overrides)-set(entries))
        if missing:raise ValueError(f'dictionary_overrides of undefined variables: {missing}')
        for variable,fields in overrides.items():
            unknown=sorted(set(fields)-{'definition','formula','unit','limitation'})
            if unknown:raise ValueError(f'dictionary_overrides of {variable}: unknown fields {unknown}')
            for item in dictionary:
                if item['variable']==variable:item.update(fields)
    aliases=gretl_aliases
    for item in dictionary:item['gretl_name']=aliases.get(item['variable'],'')
    save('dicionario',pd.DataFrame(dictionary))
    summary=dict(observations=len(sample),companies=sample.company_id.nunique(),reference_start=sample.reference_date.min(),reference_end=sample.reference_date.max(),signal_start=str(sample.signal_date.min().date()),signal_end=str(sample.signal_date.max().date()),original_companies=len(universe),operational_companies=panel.company_id.nunique(),additional_companies=0,operational_observations=len(panel),median_observations_per_company=float(by.observations.median()),min_observations_per_company=int(by.observations.min()),max_observations_per_company=int(by.observations.max()),single_observation_companies=int(by.observations.eq(1).sum()),overlapping_windows=int(overlap.overlaps_previous_return.sum()),inherited_individual=int(sample.scope_inherited.eq(True).sum()),first_version_missing=int(sample.first_version_missing_alert.eq(True).sum()),non_civil_references=int(sample.non_civil_accounting_end.sum()),sample_gap_companies=int(holes.company_id.nunique()),sample_gap_positions=len(holes),sample_gap_reasons=holes.reason.value_counts().to_dict(),internal_gap_policy=cfg.get('internal_gap_policy'),by_year=sample.groupby('accounting_year').size().to_dict(),sensitivity=sensitivity)
    if cfg.get('feature_sets'):summary['complete_by_feature_set']={k:int(sample['complete_'+k].sum()) for k in cfg['feature_sets']}
    if 'split' in sample:summary['split']=sample.split.value_counts().to_dict()
    if cfg.get('minimum_prior_usable_quarters'):summary['minimum_prior_usable_quarters']=cfg['minimum_prior_usable_quarters']
    if cfg.get('maturity_basis'):summary['maturity_basis']=cfg['maturity_basis']
    if population is not None:summary['winsorization_population']=population_rule
    if cfg.get('company_periods'):summary['company_periods_rows_outside']=int(audit.exclusion_reasons.map(lambda r:'fora_do_periodo_confiavel_da_companhia' in r).sum())
    if alert_columns:summary['window_alert_rows']=int(sample.janela_com_alerta.sum())
    if cfg.get('feature_knowledge'):summary['feature_knowledge']=cfg['feature_knowledge']
    if comparability_columns:summary['comparability_alert_rows']=int(sample.quebra_comparabilidade.sum())
    if split_overlap:summary['overlap_report']=dict(shared_endpoints=int(overlap.shares_previous_endpoint.sum()),strict_overlaps=int(overlap.strict_overlap_previous_return.sum()))
    if row_flag_columns:summary['row_flags']={c:int(sample[c].sum()) for c in row_flag_columns}
    if cfg.get('gretl_export',{}).get('inadmissible_originals_as_na'):summary['gretl_inadmissible_originals_na']=gretl_na
    if 'value_corrections' in inputs:summary['value_corrections_rows']=int(audit.value_corrections.notna().sum())
    if f"return_suspension_{h}m" in audit:summary['return_suspended_rows']=int(audit[f"return_suspension_{h}m"].notna().sum())
    if cfg.get('feature_knowledge') and 'price_source' in sample:summary['rows_by_price_source']=sample.price_source.value_counts().to_dict()
    for s in cfg.get('company_flags',[]):summary[s['name']]=dict(companies=int(sample.loc[sample[s['name']],'company_id'].nunique()),rows=int(sample[s['name']].sum()))
    if cfg.get('recovered_company'):summary['recovered']=dict(companies=int(sample.loc[sample.recovered_company,'company_id'].nunique()),rows=int(sample.recovered_company.sum()))
    if growth_spec:summary['revenue_growth']=dict(small_base=int(sample.revenue_growth_small_base.sum()),period_irregular=int(sample.revenue_growth_period_irregular.sum()),
                                                  current_zero=int(sample.revenue_current_zero.sum()),same_statement=int(sample.same_statement_as_previous_date.eq(True).sum()),
                                                  corrections=int(sample.revenue_growth_correction.notna().sum()),extremes=extremes.classification.value_counts().to_dict())
    if cfg.get('company_coverage'):summary['company_coverage']=dict(companies=len(company_table),without_rows=int(company_table.final_rows.eq(0).sum()))
    (out/'summary.json').write_text(json.dumps(summary,ensure_ascii=False,indent=2,default=str),'utf8')
    (out/'config_used.json').write_text(json.dumps(cfg,ensure_ascii=False,indent=2),'utf8')
    gate_result=None
    if cfg.get('quality_gate'):  # v11.4: checks of this delivery (and of the panel of inputs.scale_panel) in qualidade/
        from marketdata.validation.research_gate import run as run_gate
        g=run_gate(base=out,panel=Path(inputs['scale_panel']).parent if 'scale_panel' in inputs else None,output=out/'qualidade')
        gate_result={k:g[k] for k in ['situacao','falhas','alertas']}
        if isinstance(cfg['quality_gate'],dict) and cfg['quality_gate'].get('require') and g['situacao']=='falha':
            raise ValueError('Portão de qualidade falhou: '+', '.join(g['falhas']))
    for p,hsh in hashes.items():
        if compute_file_sha256(Path(p))!=hsh:raise ValueError('Protected input changed: '+p)
    if compute_text_sha256(config_path)!=config_hash or code_signature('marketdata.services.estimation_preparation',)!=code_hash:raise ValueError('Configuration or code changed during preparation')
    result=dict(signature=signature,inputs=hashes,configuration_sha256=config_hash,configuration_sha256_line_endings='lf',code_sha256=code_hash,summary=summary,
                outputs={p.relative_to(out).as_posix():compute_file_sha256(p) for p in sorted(out.rglob('*')) if p.is_file() and p!=manifest})
    if gate_result is not None:result['quality_gate']=gate_result
    manifest.write_text(json.dumps(result,ensure_ascii=False,indent=2,default=str),'utf8');publish_output(out,final);return result


def main():
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('config',type=Path)
    print(json.dumps(execute(parser.parse_args().config)['summary'],ensure_ascii=False,default=str))


if __name__=='__main__':main()
