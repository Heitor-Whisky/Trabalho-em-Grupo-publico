"""Gera a configuração da base didática v11.4: as mesmas linhas da v11.3.1, com marcas de qualidade, cenários novos e o dicionário completo.

Executar da raiz: python data/audits/didatico_v11_4_20261016/gerar_config_v11_4.py
Saída: examples/prepare_didactic_panel_v11_4.json, que herda da v11.3.1 ("extends") e só acrescenta:
- quality_flags.flags: oito marcas por linha, cada uma com o cenário sem_<marca> e um nome no Gretl (regras em
  marketdata/services/quality_flags.py; números medidos na revisão de 16/10/2026 no LEIA_ME da pasta);
- quality_flags.fca_sector: setor e macrossetor do FCA vigente na data de formação; as etiquetas de holding que o mapa da v11.3.1 não
  tinha seguem a regra das outras holdings (o macrossetor do setor); "Cooperativas" (uma linha de 2011, BR_CVM_020770) não é setor de
  atividade: o macrossetor vem do setor do cadastro da linha (registry_fallback);
- quality_flags.dividend_test_state: estado do teste de provento repetido da v9 (coluna nova provento_repetido_estado);
- extra_row_scenarios: deslistagem a -30% e -100% e limites do E10 (linhas adicionadas só nesses cenários);
- dictionary_complete e as entradas do dicionário das colunas que a v11.3.1 exportava sem descrição;
- csv_outputs: observacoes_auditadas e estado_empresa_data só em Parquet (as tabelas grandes de auditoria);
- quality_gate com require: a entrega só é publicada se o portão de qualidade não tiver falha.
Os insumos novos: o painel de fundamentos v11.2 (escala), os FCA de 2010 a 2026, os alertas e retornos da v9 e as reconstruções do E10.
"""
import json
from pathlib import Path

import polars as pl

ROOT = Path.cwd()
BASE = ROOT / "examples/prepare_didactic_panel_v11_3_1.json"
TARGET = ROOT / "examples/prepare_didactic_panel_v11_4.json"
PANEL_DICTIONARY = ROOT / "data/exports/v11_2_20261005/dicionario.parquet"
rel = lambda p: "../" + Path(p).relative_to(ROOT).as_posix()

FLAGS = [
    dict(name="escala_suspeita", rule="scale", ratio=200, gretl="scale_alert",
         explanation="Ativo total da demonstração mais de 200 vezes acima ou abaixo da mediana da companhia no painel (erro de escala de cerca de 1000x)",
         limitation="Regra do portão de qualidade sobre o painel de fundamentos v11.2 (70 linhas de 21 empresas); nenhuma está na amostra principal: fica como trava."),
    dict(name="preco_abaixo_1", rule="below", column="entry_close_{h}m", threshold=1.0, gretl="price_lt_1",
         explanation="Fechamento bruto de entrada abaixo de R$ 1 (papel de centavos)",
         limitation="Preço do primeiro pregão da janela, já posterior à formação; o tique mínimo pesa no retorno."),
    dict(name="volume_baixo", rule="below", column="mean_daily_volume", threshold=100000, gretl="low_volume",
         explanation="Volume financeiro médio diário abaixo de R$ 100 mil na janela de liquidez"),
    dict(name="patrimonio_negativo", rule="below", column="equity_total", threshold=0, gretl="neg_equity",
         explanation="Patrimônio líquido total negativo (companhia em passivo a descoberto)",
         limitation="Razões sobre o PL perdem sentido; o ROA (sobre o ativo) não muda."),
    dict(name="salto_ativo", rule="ratio_jump", current="assets", prior="assets_prior_year_at_current_cutoff", ratio=3, unless="quebra_comparabilidade",
         gretl="asset_jump", explanation="Ativo mais de 3 vezes maior ou menor que o do ano anterior sem quebra de comparabilidade documentada",
         limitation="As 21 linhas com salto e evento societário documentado já estão em quebra_comparabilidade."),
    dict(name="entrega_atrasada", rule="age_above", days=180, unless="same_statement_as_previous_date", gretl="late_filing",
         explanation="Demonstração nova com mais de 180 dias entre a referência e a formação (entrega atrasada)",
         limitation="Linhas que só repetem a demonstração da data anterior ficam fora (a idade delas cresce por repetição, não por atraso)."),
    dict(name="receita_negativa", rule="below", column="revenue_ttm", threshold=0, gretl="neg_revenue",
         explanation="Receita líquida dos últimos 12 meses negativa (distratos em incorporadoras, estornos)",
         limitation="Admissível na amostra; o crescimento da receita sobre base negativa não tem leitura direta."),
    dict(name="primeira_versao_ausente", rule="column", column="first_version_missing_alert", gretl="first_missing",
         explanation="A primeira versão entregue do documento não está nos dados abertos (a CVM guarda só a versão sobrevivente)",
         limitation="O valor usado pode ser de uma reapresentação posterior à formação; cenário sem essas linhas."),
]
DICTIONARY = {  # columns the v11.3.1 exported without a description (portão de qualidade, dicionario_base / dicionario_gretl)
    "non_civil_accounting_end": ("Encerramento contábil fora de fim de trimestre civil", "booleano", "Referência fora de 31/03, 30/06, 30/09 e 31/12 (exercício social não civil)."),
    "observation_document": ("Chave do documento CVM da observação (companhia|tipo|referência|versão|identificador)", "texto", ""),
    "document_type": ("Tipo do documento da observação: DFP (anual) ou ITR (trimestral)", "categoria", ""),
    "filing_version": ("Versão do documento entregue à CVM usada na observação", "inteiro", "Os dados abertos guardam só a versão sobrevivente; ver primeira_versao_ausente."),
    "source_scope_label": ("Escopo das demonstrações usadas: Consolidado ou Individual herdado", "categoria", "Individual herdado: sem consolidado localizado, pela política de herança de escopo (individual_presumido, individual_documentado)."),
    "comparability_policy": ("Política de comparabilidade do motor contábil", "categoria", "B: continuidade entre documentos assumida, com a hipótese rotulada na linhagem."),
    "instrument_id": ("Identificador interno do papel usado no retorno", "texto", ""),
    "isin": ("Código ISIN do papel usado no retorno", "texto", ""),
    "occurrence_start": ("Primeiro dia da série de preços do papel na fonte", "data", ""),
    "occurrence_end": ("Último dia da série de preços do papel na fonte", "data", "O retorno só usa preços dentro desse intervalo."),
    "return_source": ("Fonte e método do retorno da janela", "texto", "Yahoo (fechamento ajustado), série de retorno total da B3 ou reconstrução documental."),
    "return_direction": ("Direção do retorno em relação ao sinal", "categoria", "future: janela que começa depois da formação."),
    "covered_sessions": ("Pregões da janela de liquidez cobertos pela série de negociação", "contagem", ""),
    "coverage_fraction": ("Fração dos pregões esperados da janela de liquidez cobertos pela série", "fração", "A amostra exige o mínimo de minimum_liquidity_coverage."),
    "full_history": ("A série de negociação cobre a janela de liquidez desde o início", "booleano", "Exigido na amostra."),
    "return_status_3m": ("Situação do retorno da janela de 3 meses no painel de formação", "categoria", "observed em toda a amostra principal."),
    "entry_adjusted_3m": ("Preço ajustado de entrada da janela de 3 meses no painel de formação", "reais (R$)", "Igual a entry_adjusted_close quando a fonte é o Yahoo."),
    "exit_adjusted_3m": ("Preço ajustado de saída da janela de 3 meses no painel de formação", "reais (R$)", ""),
    "candidate_count": ("Classes de ação da companhia candidatas na formação", "contagem", ""),
    "eligible_count": ("Classes candidatas que passam nos filtros de liquidez", "contagem", "A escolha segue ON > PN > Unit entre as elegíveis."),
    "best_other_class_ticker": ("Outra classe de ação da companhia com maior volume", "texto", "Nulo quando a companhia tem uma classe só."),
    "yahoo_first_bar": ("Primeira data com preço do papel no Yahoo", "data", ""),
    "v10d_ticker": ("Papel escolhido pela regra da v10d, para comparação", "texto", "Nulo nas companhias que não estavam na v10d."),
    "v10d_provider_symbol": ("Símbolo no Yahoo do papel escolhido pela regra da v10d", "texto", ""),
    "benchmark_entry_adjusted_3m": ("Nível do Ibovespa (^BVSP) na entrada da janela", "pontos", ""),
    "benchmark_exit_adjusted_3m": ("Nível do Ibovespa (^BVSP) na saída da janela", "pontos", ""),
    "alt_ticker": ("Papel alternativo pela regra de volume (o de maior volume entre as classes)", "texto", "Cenário papel_por_volume_disponivel."),
    "alt_share_class": ("Classe do papel alternativo pela regra de volume", "categoria", ""),
    "alt_provider_symbol": ("Símbolo no Yahoo do papel alternativo", "texto", ""),
    "alt_return_status_3m": ("Situação do retorno do papel alternativo na janela", "categoria", ""),
    "alt_entry_traded_3m": ("O papel alternativo negociou no pregão de entrada", "booleano", ""),
    "alt_exit_traded_3m": ("O papel alternativo negociou no pregão de saída", "booleano", ""),
    "last_component_available_from": ("Data de disponibilidade do componente mais tardio, quando posterior ao corte da demonstração", "data", "Conhecimento diferido: a regressora entra a partir dessa data."),
    "variables_mixed_scope": ("Variáveis da observação que misturam escopos individual e consolidado", "lista", ""),
    "feature_internal_gap": ("Alguma variável configurada está em lacuna interna da série", "booleano", "internal_gap_policy; com mode exclude, a linha sai da amostra."),
    "feature_internal_gap_causes": ("Causas das lacunas internas (variável:causa)", "texto", ""),
    "next_formation_date": ("Próxima data de formação (fim da janela de 3 meses)", "data", ""),
    "instrument_carried_from": ("Referência da demonstração de onde veio o papel, quando a atual não teve papel selecionado", "data", "Nulo quando o papel é o da própria demonstração."),
    "benchmark_symbol": ("Símbolo do índice de referência", "texto", "^BVSP."),
    "benchmark_available": ("Retorno do índice de referência disponível na mesma janela", "booleano", ""),
}
PANEL_COLUMNS = ["roa_ttm", "assets_prior_year_at_current_cutoff", "cfo_assets_ttm", "revenue_ytd_yoy_same_doc", "revenue_ytd_same_doc",
                 "revenue_ytd_same_doc_prior_year", "asset_turnover_ttm", "cfo_ttm", "revenue_ttm"]


def main():
    base = json.loads(BASE.read_text("utf8"))
    panel_dictionary = {r["variable"]: r for r in pl.read_parquet(PANEL_DICTIONARY).iter_rows(named=True)}
    entries = list(base.get("dictionary", []))
    have = {e["variable"] for e in entries}
    for v in PANEL_COLUMNS:
        r = panel_dictionary[v]
        entries.append(dict(variable=v, definition=r["definition"], formula=r.get("formula") or "", unit=r["unit"],
                            limitation="Do dicionário do painel de fundamentos v11.2."))
    for v, (definition, unit, limitation) in DICTIONARY.items():
        entries.append(dict(variable=v, definition=definition, formula="", unit=unit, limitation=limitation))
    if have & (set(DICTIONARY) | set(PANEL_COLUMNS)):
        raise SystemExit("entrada repetida no dicionário: " + ", ".join(sorted(have & (set(DICTIONARY) | set(PANEL_COLUMNS)))))
    archives = {}
    for p in sorted((ROOT / "data/audits").glob("*/**/fca_cia_aberta_20*.zip")):
        archives.setdefault(p.name, p)
    mapping = base["sector_groups"]["mapping"]
    extra = {}
    for label in ["Emp. Adm. Part. - Farmacêutico e Higiene", "Emp. Adm. Part. - Petroquímicos e Borracha", "Emp. Adm. Part. - Papel e Celulose"]:
        extra[label] = mapping[label.split(" - ", 1)[1]]  # a holding of a sector goes to the sector's macro-sector, as every other holding label
    cfg = {
        "extends": "prepare_didactic_panel_v11_3_1.json",
        "method_version": "didactic-panel-11.4-marcas-qualidade",
        "output": "../data/exports/mestrado_didatico_v11_4_20261016",
        "inputs": {
            "previous_sample": "../data/exports/mestrado_didatico_v11_3_1_20261016/base_principal.parquet",
            "scale_panel": "../data/exports/v11_2_20261005/painel_fundamentos.parquet",
            "fca_archives": [rel(p) for _, p in sorted(archives.items())],
            "v9_window_alerts": "../data/audits/revisao_v9_20261003/proventos/alertas_janela.parquet",
            "v9_returns": "../data/audits/formacao_v9_20261003/resultado/retornos_formacao.parquet",
            "e10_reconstructions": "../data/audits/revisao_v11_20261004/evidencias/E10_subscricoes_direitos/reconstrucoes.csv",
        },
        "quality_flags": {"flags": FLAGS, "fca_sector": {"mapping_extra": extra, "registry_fallback": ["Cooperativas"], "gretl": "macro_fca"},
                          "dividend_test_state": True},
        "extra_row_scenarios": {"delisting": {"returns_pct": [-30, -100]}, "e10_bounds": True},
        "dictionary_complete": True,
        "dictionary": entries,
        "csv_outputs": {"parquet_only": ["observacoes_auditadas", "estado_empresa_data"]},
        "quality_gate": {"require": True},
    }
    TARGET.write_text(json.dumps(cfg, ensure_ascii=False, indent=2), encoding="utf8")
    print("ok", TARGET.relative_to(ROOT), "FCA:", len(archives), "entradas novas no dicionário:", len(entries) - len(base.get("dictionary", [])), "mapa extra:", extra)


if __name__ == "__main__":
    main()
