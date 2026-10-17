"""Suplemento v12 do dicionário do painel de fundamentos: gera e valida dicionario_suplemento_v12.csv.

O que é
    Um suplemento que se acrescenta ao dicionário da v11.2 (data/exports/v11_2_20261005/dicionario.parquet, 163 entradas). Não o
    substitui nem o altera: cada linha documenta uma coluna do painel v11.2 (painel_fundamentos.parquet, 398 colunas) que o dicionário
    não cobre. As colunas são as do dicionário (variable, label, period, unit, definition, formula, restriction_note, alias_of).

Quais colunas
    As mesmas que a checagem "dicionario_painel" de marketdata/validation/research_gate.py (panel_checks) aponta: colunas do painel
    sem entrada própria nem regra de sufixo em research_gate.documented(..., wildcard_winsor=False), fora as de lacuna
    (V__gap, V__gap_cause, V__gap_operand), que a entrada-padrão "V__gap / V__gap_cause / V__gap_operand / V__route_class" do
    dicionário já descreve e que a checagem exclui pelo filtro '__gap'. São 189 colunas.

Como foi feito
    Cada texto foi escrito a partir do código que cria a coluna e da documentação, sem recalcular nada:
    - metadados da observação: marketdata/services/quarterly_research.py (observations), panel_release.py (OBSERVATION,
      observation_columns, refresh_observation_metadata, new_rows), analytics/scope_policy.py e analytics/comparability_policy.py;
    - disponibilidade e escopo da linha, rota e lacunas internas: services/panel_delivery.py (build_panel) e
      services/gap_diagnostics.py (route_class, panel_flags, CORE_VARIABLES), docs/pesquisa/LACUNAS_INTERNAS.md;
    - *_restated, ICPC 09, crescimento em base única e rótulos de hipótese: services/panel_release.py (RESTATED_VARS, agreement,
      growth_columns, HYPOTHESIS_RULES), docs/pesquisa/VARIANTES_PIT_RESTATED.md, LEIA_ME_V10C.md e LEIA_ME_V10D.md;
    - instrumento, liquidez e retorno da entrega v4: services/liquidity.py (LiquidityService.measure/select), docs/MARKET_PRODUCTS.md,
      o consumo em services/estimation_preparation.py e, onde o código produtor não existe mais, os valores observados na tabela que
      originou essas colunas (data/exports/mestrado_20260916_200025/painel_integrado_v1/retornos_por_horizonte.parquet). Nesses
      casos a definição começa por "Origem não localizada no código atual" e diz o que foi observado. Desde a formação v8, a
      liquidez e o retorno usados na base são medidos na formação (LEIA_ME_V10F.md; orientacoes.json da v11.2).
    As entradas *_restated herdam período, unidade e fórmula da variável PIT correspondente no dicionário da v11.2; as __route_class
    herdam o rótulo da variável.

Validação (falha com AssertionError)
    - exatamente as 189 colunas não documentadas, uma linha cada, na ordem do painel, sem repetição;
    - mesmo esquema do dicionário (8 colunas, na mesma ordem, todas texto);
    - nenhuma variável já presente no dicionário da v11.2;
    - com dicionário + suplemento, nenhuma coluna do painel fica sem documentação em research_gate.documented (mesmo filtro '__gap').

Executar da raiz do projeto (só lê o esquema do painel; não escreve fora desta pasta; -B evita .pyc no pacote):
    PYTHONUTF8=1 python -B data/audits/v12_20261016/painel/gerar_suplemento.py
"""
import sys

sys.dont_write_bytecode = True  # importing marketdata must not create __pycache__ inside the package

from pathlib import Path  # noqa: E402

import polars as pl  # noqa: E402

from marketdata.services.gap_diagnostics import CORE_VARIABLES  # noqa: E402
from marketdata.services.panel_release import GROWTH, HYPOTHESIS_RULES, RESTATED_VARS  # noqa: E402
from marketdata.validation import research_gate  # noqa: E402

O = Path(__file__).resolve().parent
ROOT = O.parents[3]
V11_2 = ROOT / "data/exports/v11_2_20261005"
DICTIONARY = V11_2 / "dicionario.parquet"
PANEL = V11_2 / "painel_fundamentos.parquet"
OUTPUT = O / "dicionario_suplemento_v12.csv"
COLUMNS = ["variable", "label", "period", "unit", "definition", "formula", "restriction_note", "alias_of"]
EXPECTED = 189

LINE = "Linha."
CELL = "Mesma célula da variável V."
WINDOW = "Janela de 12 meses anterior ao corte da observação."
NOT_FOUND = "Origem não localizada no código atual"
V4 = ("Coluna herdada da entrega v4 (277 companhias, 14.106 observações), carregada sem recálculo pelas entregas seguintes "
      "(panel_delivery.build_panel) e nula nas chaves acrescentadas a partir da v10f. Desde a formação v8, a liquidez e o retorno "
      "usados na base de estimação são medidos na formação por datas comuns (marketdata/services/formation_panel.py), não por "
      "esta coluna (LEIA_ME_V10F.md; orientacoes.json da v11.2).")
V4_NOTE = "Não usar como liquidez ou retorno da base de estimação; consultar a formação da versão."
V4_TABLE = "arquivo retornos_por_horizonte.parquet da entrega de 16/09/2026"
RETURN_HORIZON = {3: "Trimestre", 6: "Semestre", 12: "Ano"}

rows = []


def add(variable, label, period, unit, definition, formula="", note="", alias=""):
    rows.append(dict(variable=variable, label=label, period=period, unit=unit, definition=definition, formula=formula,
                     restriction_note=note, alias_of=alias))


def observation_metadata():
    add("company_id", "Identificador da companhia", LINE, "texto",
        "Identificador interno da companhia: BR_CVM_ seguido do código CVM com seis dígitos. Com reference_date forma a chave da linha.")
    add("reference_date", "Data de referência", LINE, "data",
        "Data de encerramento do período da demonstração (ITR ou DFP) da observação. Com company_id forma a chave da linha.")
    add("metadata_alternatives", "Alternativas de metadados da observação", LINE, "contagem",
        f"{NOT_FOUND}: a coluna vem de entregas anteriores à v10f, sem o código que a criou. Nas chaves novas o código de entrega fixa "
        "o valor em 1 (panel_release.new_rows); no painel v11.2 vale 1 em todas as linhas. Pelo nome, quantidade de alternativas de "
        "metadados (documento) para a observação; leitura não confirmada pelo código.",
        note="Constante no painel v11.2; sem uso analítico.")
    add("knowledge_date", "Recebimento CVM (corte da observação)", LINE, "data",
        "Data de recebimento pela CVM (DT_RECEB) do documento escolhido como observação: o documento original recebido mais cedo para "
        "a data de referência, na versão que sobreviveu nos dados abertos (QuarterlyResearch.observations). É o corte point-in-time "
        "da linha. Relida da linhagem PIT da rodada a cada entrega (panel_release.observation_columns).",
        "filing_date do documento da observação.",
        "A CVM guarda só a última versão de cada documento: o recebimento é o da versão sobrevivente, não necessariamente o da "
        "primeira divulgação.")
    add("observation_document", "Documento da observação", LINE, "texto",
        "Chave do documento usado como observação, relida da linhagem PIT.",
        "company_id | document_type | reference_date | filing_version | document_id, unidos por '|' (quarterly_research.py).")
    add("document_type", "Tipo de documento da observação", LINE, "texto",
        "ITR (informação trimestral) ou DFP (demonstrações financeiras anuais) do documento da observação.")
    add("filing_version", "Versão do documento da observação", LINE, "número inteiro",
        "Versão do documento da observação nos dados abertos da CVM. Como a CVM guarda só a última versão, é a versão sobrevivente.")
    add("selection_knowledge_date", "Corte da seleção do instrumento (v4)", LINE, "data",
        f"{NOT_FOUND}. Observado: igual a knowledge_date em todas as 14.106 linhas preenchidas (as da v4) e nula nas demais. Pelo "
        f"nome, o corte usado na seleção do instrumento da v4. {V4}", note=V4_NOTE)


def instrument_and_liquidity():
    select = "seleção de liquidez da v4 (LiquidityService.select, marketdata/services/liquidity.py)"
    measure = "medida de liquidez da v4 (LiquidityService.measure, marketdata/services/liquidity.py)"
    add("instrument_id", "Ocorrência de instrumento selecionada (v4)", LINE, "texto",
        f"Identificador da ocorrência de instrumento (ticker com vigência) escolhida para a observação pela {select}: entre os "
        f"candidatos que passam a política, vence a maior soma de volume; empates por negócios, pregões negociados e instrument_id. {V4}",
        note=V4_NOTE)
    add("ticker", "Ticker B3 (v4)", LINE, "texto", f"Ticker da ocorrência selecionada pela {select}. {V4}", note=V4_NOTE)
    add("isin", "ISIN (v4)", LINE, "texto", f"Código ISIN da ocorrência selecionada pela {select}. {V4}", note=V4_NOTE)
    add("selection_status", "Situação da seleção do instrumento (v4)", LINE, "texto",
        f"selected quando algum candidato passa a política de liquidez; unavailable quando nenhum passa ({select}). {V4}", note=V4_NOTE)
    add("selection_reason", "Motivo da seleção do instrumento (v4)", LINE, "texto",
        f"volume_then_trades_then_presence_then_stable_id (critério de desempate aplicado) ou no_comparable_candidate_passing_policy "
        f"({select}). {V4}", note=V4_NOTE)
    add("calculable_candidates", "Candidatos com liquidez calculável (v4)", LINE, "contagem",
        f"Número de ocorrências candidatas da companhia com janela integralmente calculável no corte ({select}). {V4}",
        "Soma de calculable entre os candidatos.", V4_NOTE)
    add("candidate_count", "Candidatos avaliados (v4)", LINE, "contagem",
        f"Número de ocorrências de instrumento da companhia avaliadas no corte ({select}). {V4}", note=V4_NOTE)
    add("presence", "Presença anterior em pregões (v4)", WINDOW, "fração",
        f"Fração dos pregões da bolsa na janela com negócio no instrumento selecionado; nula se a janela não é calculável ({measure}). {V4}",
        "traded_sessions ÷ pregões da bolsa na janela.", V4_NOTE)
    add("calculable", "Liquidez calculável (v4)", WINDOW, "booleano",
        "Janela integralmente calculável: instrumento vigente no corte, calendário e fonte completos na janela, histórico completo, "
        f"todos os pregões cobertos pela fonte e associação validada ({measure}). {V4}", note=V4_NOTE)
    add("full_history", "Histórico completo do instrumento (v4)", WINDOW, "booleano",
        f"A vigência conhecida do instrumento cobre a janela inteira: começa até window_start e termina no corte ou depois ({measure}). {V4}",
        note=V4_NOTE)
    add("coverage_fraction", "Cobertura da fonte na janela (v4)", WINDOW, "fração",
        f"Fração dos pregões da janela com registro válido da fonte ou ausência de negócio comprovada ({measure}). {V4}",
        "covered_sessions ÷ pregões da janela.", V4_NOTE)
    add("mean_daily_volume", "Volume financeiro médio diário (v4)", WINDOW, "reais (R$)",
        "Média diária do volume financeiro do COTAHIST na janela, com zero nos pregões sem negócio comprovados; nula se a janela não "
        f"é calculável ({measure}). {V4}", "total_volume ÷ pregões da janela.", V4_NOTE)
    add("effective_calendar_days", "Dias corridos efetivos da janela (v4)", WINDOW, "dias corridos",
        f"Dias corridos da interseção da janela com a vigência do instrumento, inclusive os extremos; zero sem pregões ({measure}). {V4}",
        note=V4_NOTE)
    add("max_no_trade_run", "Maior sequência sem negócio (v4)", WINDOW, "contagem (pregões)",
        f"Maior sequência de pregões consecutivos sem negócio na janela; nula se a janela não é calculável ({measure}). {V4}",
        note=V4_NOTE)
    add("total_volume", "Volume financeiro total (v4)", WINDOW, "reais (R$)",
        f"Soma do volume financeiro do COTAHIST na janela; nula se a janela não é calculável ({measure}). {V4}", note=V4_NOTE)
    add("total_trades", "Negócios totais (v4)", WINDOW, "contagem",
        f"Soma do número de negócios na janela; nula se a janela não é calculável ({measure}). {V4}", note=V4_NOTE)
    add("cutoff", "Corte da liquidez (v4)", LINE, "data",
        "Corte da medida de liquidez do instrumento selecionado: o knowledge_date da observação, que a seleção usa como corte; a "
        f"janela termina na véspera ({select}). {V4}", note=V4_NOTE)


def observation_alerts():
    add("first_version_missing_alert", "Primeira versão do documento ausente", LINE, "booleano",
        "Verdadeiro quando a versão sobrevivente do documento da observação não é a 1: a primeira divulgação não está nos dados "
        "abertos da CVM. Relida da linhagem PIT a cada entrega.", "filing_version ≠ 1 (quarterly_research.py: first_version_missing).",
        "Os valores da linha refletem a versão sobrevivente, não a primeira divulgação.")
    add("version_flag_known", "Marca de versão conhecida", LINE, "booleano",
        f"{NOT_FOUND}: a coluna vem de entregas anteriores à v10f, sem o código que a criou. O código de entrega fixa verdadeiro nas "
        "chaves novas (panel_release.new_rows) e no painel v11.2 ela é verdadeira em todas as linhas. Pelo nome, indica que a marca "
        "first_version_missing_alert é conhecida para a observação; leitura não confirmada pelo código.",
        note="Constante no painel v11.2; sem uso analítico.")
    add("same_day_multiple_documents_alert", "Vários documentos no mesmo dia", LINE, "booleano",
        "Verdadeiro quando outro documento da companhia foi recebido pela CVM na mesma data do documento da observação "
        "(quarterly_research.py: same_day_multiple_documents). Na entrega, verdadeiro se algum valor da linha traz a marca na linhagem "
        "PIT (panel_release.refresh_observation_metadata).", note="A ordem de recebimento dentro do dia não é inferida.")
    for t in (50, 80, 95):
        extra = (" A entrega usa esta coluna no cenário 'Presença anterior de 95%' da cobertura (panel_release.coverage); a regra "
                 "equivalente da formação atual é liquidity_95 em formation_panel.py.") if t == 95 else ""
        add(f"liquidity_{t}", f"Cenário presença {t}% (v4)", WINDOW, "booleano",
            f"{NOT_FOUND} (criada na entrega v4). Observado no painel e no {V4_TABLE}: verdadeiro exatamente quando calculable é "
            f"verdadeiro, coverage_fraction ≥ 1 e presence ≥ {t}%; nulo sem instrumento selecionado.{extra} {V4}",
            f"calculable ∧ coverage_fraction ≥ 1 ∧ presence ≥ 0,{t:02d} (regra observada).", V4_NOTE)
    add("provider_symbol", "Símbolo do instrumento no Yahoo (v4)", LINE, "texto",
        "Símbolo do instrumento selecionado no provedor de preços (Yahoo) usado nos retornos da v4; a preparação exige instrument_id, "
        f"provider_symbol e selection_status = selected para aceitar o retorno (estimation_preparation.py). {V4}", note=V4_NOTE)
    add("occurrence_start", "Início da vigência da ocorrência (v4)", LINE, "data",
        "Início da vigência da ocorrência do instrumento; a preparação exige entrada na vigência (entrada ≥ início, "
        f"estimation_preparation.py). {V4}", note=V4_NOTE)
    add("occurrence_end", "Fim da vigência da ocorrência (v4)", LINE, "data",
        "Fim da vigência da ocorrência do instrumento; a preparação exige saída na vigência (saída ≤ fim, "
        f"estimation_preparation.py). {V4}", note=V4_NOTE)


def returns(h):
    period = f"Da entrada (pregão após o corte) à saída, horizonte de {h} meses."
    days = {3: "89 a 92", 6: "181 a 184", 12: "365 a 366"}[h]
    add(f"return_yahoo_adj_{h}m", f"Retorno Yahoo ajustado — {h} meses (v4)", period, "fração",
        "Retorno futuro do instrumento selecionado pelo fechamento ajustado do Yahoo (Adjusted Close; proventos não somados de novo), "
        "da entrada à saída; nulo quando technical_available é falso. A preparação da v4 o lia como retorno bruto "
        f"(estimation_preparation.py). {V4}", f"exit_adjusted_{h}m ÷ entry_adjusted_{h}m − 1 (conferido no painel).",
        "Preço do provedor, não evidência de execução. " + V4_NOTE)
    add(f"entry_{h}m", f"Data de entrada — {h} meses (v4)", period, "data",
        "Data de entrada do retorno: pregão posterior ao corte (knowledge_date); observado entre 1 e 5 dias corridos depois. A "
        f"preparação exige entrada posterior ao sinal (estimation_preparation.py). {V4}", note=V4_NOTE)
    add(f"target_{h}m", f"Data-alvo — {h} meses (v4)", period, "data",
        f"Data-alvo do horizonte: entrada mais {h} meses (observado: {days} dias corridos após a entrada). A preparação exige "
        f"alvo posterior à entrada (estimation_preparation.py). {V4}", note=V4_NOTE)
    add(f"exit_{h}m", f"Data de saída — {h} meses (v4)", period, "data",
        "Data de saída: pregão na data-alvo ou logo depois (observado: 0 a 4 dias corridos após o alvo); a preparação exige saída ≥ "
        f"alvo (estimation_preparation.py). {V4}", note=V4_NOTE)
    add(f"entry_adjusted_{h}m", f"Preço ajustado na entrada — {h} meses (v4)", period, "reais (R$) por ação",
        "Fechamento ajustado do Yahoo na data de entrada (fonte 'Yahoo chart adjusted_close' na tabela da v4). A preparação o usa como "
        f"entry_adjusted_close (estimation_preparation.py). {V4}", note=V4_NOTE)
    add(f"exit_adjusted_{h}m", f"Preço ajustado na saída — {h} meses (v4)", period, "reais (R$) por ação",
        "Fechamento ajustado do Yahoo na data de saída (fonte 'Yahoo chart adjusted_close' na tabela da v4). A preparação o usa como "
        f"exit_adjusted_close (estimation_preparation.py). {V4}", note=V4_NOTE)
    add(f"return_status_{h}m", f"Situação do retorno — {h} meses (v4)", period, "texto",
        f"{NOT_FOUND}. Observado no {V4_TABLE}: calculated_yahoo_adjusted quando technical_available é verdadeiro e unavailable nos "
        f"demais casos. {V4}", note=V4_NOTE)
    add(f"elapsed_calendar_days_{h}m", f"Dias corridos do retorno — {h} meses (v4)", period, "dias corridos",
        f"{NOT_FOUND}. Observado no {V4_TABLE}: igual a exit_{h}m − entry_{h}m em dias corridos em todas as linhas com saída. {V4}",
        f"exit_{h}m − entry_{h}m (regra observada).", V4_NOTE)
    add(f"return_extreme_review_{h}m", f"Retorno extremo para revisão — {h} meses (v4)", period, "booleano",
        f"{NOT_FOUND}. Observado no {V4_TABLE}: verdadeiro exatamente quando o retorno é ≥ +200% ou ≤ −80% (limites assimétricos); "
        f"nulo sem retorno. Não é a marca extreme_return_abs_flag da preparação, que tem limite próprio na configuração. {V4}",
        f"return_yahoo_adj_{h}m ≥ 2 ou ≤ −0,8 (regra observada).", V4_NOTE)
    add(f"quality_alerts_{h}m", f"Alertas de qualidade do retorno — {h} meses (v4)", period, "lista de textos",
        f"{NOT_FOUND}. Vocabulário observado: Yahoo_price_not_execution_evidence e provider_adjustments_not_independently_audited "
        "(em todas as linhas), entry_no_B3_business_observed, exit_no_B3_business_observed, "
        "Yahoo_dates_outside_B3_calendar_inside_window, first_document_version_missing e same_day_multiple_documents. "
        f"No CSV, itens unidos por ';'. {V4}", note=V4_NOTE)
    add(f"reasons_{h}m", f"Restrições do retorno — {h} meses (v4)", period, "lista de textos",
        f"{NOT_FOUND}. Todos os motivos de indisponibilidade do retorno. Vocabulário observado: instrumento_indisponivel, "
        "yahoo_indisponivel, entrada_ausente_invalida, saida_ausente_invalida, horizonte_fora_cobertura, mudanca_instrumento e "
        f"fundamento_indisponivel; vazio quando o retorno está disponível. No CSV, itens unidos por ';'. {V4}", note=V4_NOTE)
    add(f"price_primary_{h}m", f"Motivo principal do lado do preço — {h} meses (v4)", period, "texto",
        f"{NOT_FOUND}. Observado: tecnicamente_disponivel quando há retorno; senão o motivo principal do lado do preço "
        "(instrumento_indisponivel, yahoo_indisponivel, horizonte_fora_cobertura, mudanca_instrumento, entrada_ausente_invalida, "
        f"saida_ausente_invalida). Não considera a disponibilidade dos fundamentos. {V4}", note=V4_NOTE)
    add(f"primary_{h}m", f"Motivo principal — {h} meses (v4)", period, "texto",
        f"{NOT_FOUND}. Observado no {V4_TABLE}: igual a price_primary_{h}m, exceto fundamento_indisponivel quando a observação não "
        f"tinha nenhum fundamento disponível (any_fundamental_available falso naquela tabela). {V4}", note=V4_NOTE)
    add(f"technical_available_{h}m", f"Retorno tecnicamente disponível — {h} meses (v4)", period, "booleano",
        "Verdadeiro quando há preços ajustados válidos para calcular o retorno do horizonte; coincide com return_yahoo_adj não nulo. "
        f"A preparação só aceita retorno com esta marca verdadeira (estimation_preparation.py: return_available). {V4}", note=V4_NOTE)
    add(f"off_calendar_rows_in_path_{h}m", f"Linhas fora do calendário B3 no caminho — {h} meses (v4)", period, "contagem",
        f"{NOT_FOUND}. Observado: maior que zero exatamente nas linhas com o alerta Yahoo_dates_outside_B3_calendar_inside_window. "
        f"Pelo nome, número de linhas de preço do Yahoo com data fora do calendário da B3 entre a entrada e a saída. {V4}", note=V4_NOTE)
    add(f"entry_b3_business_observed_{h}m", f"Negócio B3 observado na entrada — {h} meses (v4)", period, "booleano",
        "Verdadeiro quando há negócio do instrumento na B3 (COTAHIST) observado no pregão de entrada; falso corresponde ao alerta "
        f"entry_no_B3_business_observed. A preparação combina entrada e saída em b3_both_endpoints (estimation_preparation.py). {V4}",
        note=V4_NOTE)
    add(f"exit_b3_business_observed_{h}m", f"Negócio B3 observado na saída — {h} meses (v4)", period, "booleano",
        "Verdadeiro quando há negócio do instrumento na B3 (COTAHIST) observado no pregão de saída; falso corresponde ao alerta "
        f"exit_no_B3_business_observed. A preparação combina entrada e saída em b3_both_endpoints (estimation_preparation.py). {V4}",
        note=V4_NOTE)


def window_and_policies():
    measure = "LiquidityService.measure, marketdata/services/liquidity.py; docs/MARKET_PRODUCTS.md"
    add("name", "Companhia", LINE, "texto",
        "Nome da companhia, da seleção do universo da versão (nas chaves novas, panel_release.new_rows lê o nome da seleção).")
    add("window_start", "Início da janela de liquidez (v4)", WINDOW, "data",
        f"Mesma data do ano anterior ao corte (29/02 vira 28/02 quando preciso) ({measure}). {V4}", "liquidity.year_before(cutoff).", V4_NOTE)
    add("window_end", "Fim da janela de liquidez (v4)", WINDOW, "data",
        f"Véspera do corte (knowledge_date − 1 dia) ({measure}). {V4}", "cutoff − 1 dia.", V4_NOTE)
    add("effective_start", "Primeiro pregão efetivo da janela (v4)", WINDOW, "data",
        f"Primeiro pregão da bolsa na interseção da janela com a vigência do instrumento ({measure}). {V4}", note=V4_NOTE)
    add("effective_end", "Último pregão efetivo da janela (v4)", WINDOW, "data",
        f"Último pregão da bolsa na interseção da janela com a vigência do instrumento ({measure}). {V4}", note=V4_NOTE)
    add("expected_sessions", "Pregões esperados na janela (v4)", WINDOW, "contagem (pregões)",
        "Pregões da bolsa na janela (calendário do mercado, não do papel); nulo quando calendário ou histórico não cobrem a janela "
        f"({measure}). {V4}", note=V4_NOTE)
    add("covered_sessions", "Pregões cobertos pela fonte (v4)", WINDOW, "contagem (pregões)",
        f"Pregões da janela com registro diário válido da fonte ou ausência de negócio comprovada ({measure}). {V4}", note=V4_NOTE)
    add("traded_sessions", "Pregões com negócio (v4)", WINDOW, "contagem (pregões)",
        f"Pregões da janela com pelo menos um negócio no instrumento ({measure}). {V4}", note=V4_NOTE)
    lineage = "Relida da linhagem PIT da rodada a cada entrega (panel_release.observation_columns / refresh_observation_metadata)."
    add("comparability_policy", "Política de comparabilidade", LINE, "texto",
        f"Identificador da política de comparabilidade usada pela rodada contábil (B no painel v11.2; docs/COMPARABILITY_POLICIES.md). {lineage}")
    add("comparability_policy_version", "Versão da política de comparabilidade", LINE, "texto",
        f"Versão declarada da política de comparabilidade usada pela rodada. {lineage}")
    add("comparability_policy_sha256", "SHA-256 da política de comparabilidade", LINE, "texto",
        f"Impressão digital da configuração da política de comparabilidade usada pela rodada. {lineage}",
        "SHA-256 do JSON da política com chaves ordenadas (analytics/comparability_policy.py).")
    add("scope_policy_version", "Versão da política de escopo", LINE, "texto",
        f"Versão da política de escopo (consolidado ou individual herdado; docs/pesquisa/heranca_de_escopo.md). {lineage}")
    add("scope_policy_sha256", "SHA-256 da política de escopo", LINE, "texto",
        f"Impressão digital da configuração da política de escopo usada pela rodada. {lineage}",
        "SHA-256 do JSON da política com chaves ordenadas (analytics/scope_policy.py).")
    add("requested_consolidated", "Escopo pedido: consolidado", LINE, "booleano",
        f"Escopo pedido pela rodada; verdadeiro = consolidado (verdadeiro em todas as linhas do painel v11.2). {lineage}")
    add("source_consolidated", "Escopo usado: consolidado", LINE, "booleano",
        f"Escopo efetivamente usado na observação: verdadeiro = consolidado; falso = individual herdado (analytics/scope_policy.py). {lineage}",
        note="Individual não é reclassificado como consolidado.")
    add("scope_inherited", "Individual herdado por hipótese", LINE, "booleano",
        f"Verdadeiro quando a observação usa o escopo individual por herança, na falta de consolidado (analytics/scope_policy.py). {lineage}")
    add("scope_reason", "Motivo do escopo", LINE, "texto",
        "Motivo da resolução de escopo: consolidated_present_at_period, no_consolidated_in_known_inventory_individual_inherited ou "
        f"documented_consolidated_absence_individual_inherited (valores do painel v11.2). {lineage}")
    add("source_scope_label", "Escopo efetivamente utilizado", LINE, "texto",
        "Rótulo legível do escopo usado: Consolidado ou Individual herdado.",
        "Consolidado se source_consolidated, senão Individual herdado (panel_release.observation_columns).")
    add("variables_known_later", "Variáveis conhecidas só após o corte", LINE, "lista de textos",
        "Variáveis da linha com valor cujo resultado não era conhecido no corte da observação (result_known_at_observation_cutoff "
        "falso na linhagem), em ordem alfabética; lista vazia quando não há (panel_delivery.build_panel). No CSV, unidas por ';'.",
        note="Para estudos de retorno, essas variáveis não estavam disponíveis na data da observação.")
    add("last_component_available_from", "Disponibilidade mais tardia dos componentes", LINE, "data",
        "Maior result_available_from entre os valores da linha não conhecidos no corte; nula quando todos eram conhecidos "
        "(panel_delivery.build_panel).", "max(result_available_from) dos valores com result_known_at_observation_cutoff falso.")
    add("has_values_known_after_cutoff", "Há valores conhecidos após o corte?", LINE, "booleano",
        "Verdadeiro quando algum valor da linha só ficou disponível depois do corte da observação (panel_delivery.build_panel).",
        "last_component_available_from não nulo.")
    add("variables_mixed_scope", "Variáveis com janelas de escopos diferentes", LINE, "lista de textos",
        "Variáveis cujo valor soma janelas de escopos diferentes (accepted_series_source_scopes da linhagem contém consolidado e "
        "individual), em ordem alfabética; nula quando não há (panel_delivery.build_panel). No CSV, unidas por ';'.",
        note="Transições de escopo não são emendadas automaticamente; conferir a linhagem.")
    add("has_mixed_scope_rolling_values", "Há janela somando escopos diferentes?", LINE, "booleano",
        "Verdadeiro quando alguma variável da linha soma janelas de escopos diferentes (panel_delivery.build_panel).",
        "variables_mixed_scope não nula.")


def route_classes(labels):
    vocabulary = ("reported, same_cutoff_derivation, continuity_hypothesis, accepted_vintages, deferred_knowledge, "
                  "externally_reported, estimate, scope_hypothesis ou unknown")
    for v in CORE_VARIABLES:
        add(f"{v}__route_class", f"Família da rota — {labels[v]}", CELL, "texto",
            f"Família da rota do valor de {v} na célula, nula quando a célula não tem valor (gap_state diferente de available). "
            f"Valores: {vocabulary} (gap_diagnostics.route_class; docs/pesquisa/LACUNAS_INTERNAS.md).",
            "deferred_knowledge se a hipótese operand_surviving_version_filed_after_cutoff está presente; accepted_vintages se a rota é "
            "sum_four_accepted_observation_quarters; senão pela evidence_class da linhagem.",
            "Diagnóstico; nenhum valor é preenchido.")
    add("core_internal_gap_count", "Lacunas internas da linha", LINE, "contagem",
        "Número de variáveis diagnosticadas da linha com lacuna interna: nula com valor antes e depois na série da companhia "
        "(gap_diagnostics.panel_flags; docs/pesquisa/LACUNAS_INTERNAS.md). Zero quando não há.",
        "Contagem das células com gap_state = internal na linha.", "Diagnóstico; nenhum valor é preenchido.")
    add("core_internal_gap_variables", "Variáveis com lacuna interna", LINE, "lista de textos",
        "Variáveis diagnosticadas da linha com lacuna interna, em ordem alfabética; nula quando não há (gap_diagnostics.panel_flags). "
        "No CSV, unidas por ';'.", note="Diagnóstico; nenhum valor é preenchido.")


def restated(parents):
    for v in RESTATED_VARS:
        p = parents[v]
        add(f"{v}_restated", f"{p['label']} — reapresentado", p["period"] or "Mesma janela da variável PIT.", p["unit"] or "",
            f"Mesma variável que {v}, lida no painel reapresentado (as-restated): para cada janela exata vence o demonstrativo mais "
            "recente que a publica, com corte fixo em 24/08/2026; mesmos controles do PIT (docs/pesquisa/VARIANTES_PIT_RESTATED.md). "
            "Vem de analytical_wide da rodada reapresentada (panel_release.RESTATED_VARS).",
            p["formula"] or "", "Nunca para prever retornos: o valor pode ter sido publicado anos depois; ver result_available_from na linhagem.")


def icpc09():
    for w, window, period in [("quarter", "trimestre", "Trimestre isolado, sem anualização."),
                              ("ttm", "TTM", "Doze meses exatos encerrados na referência.")]:
        add(f"net_income_owners_icpc09_{w}", f"Lucro da controladora pelo individual (ICPC 09) — {window} (R$)", period, "reais (R$)",
            f"Lucro líquido do escopo individual (DRE 3.11) da rodada ICPC 09, que pelo ICPC 09 deve igualar o lucro consolidado "
            f"atribuído aos controladores (LEIA_ME_V10C.md; dictionary_icpc09_individual.json). Coluna net_income_total_{w} da rodada "
            "ICPC 09 renomeada na entrega (panel_release.deliver).",
            f"net_income_total_{w} da rodada ICPC 09 (escopo individual).",
            "Não preenche a coluna oficial net_income_owners_*; usar só como sensibilidade.")
    for w, window, period in [("quarter", "trimestre", "Trimestre isolado, sem anualização."),
                              ("ttm", "TTM", "Doze meses exatos encerrados na referência.")]:
        add(f"icpc09_agreement_{w}", f"Concordância ICPC 09 × lucro da controladora — {window}", period, "texto",
            f"Compara net_income_owners_icpc09_{w} com a coluna oficial net_income_owners_{w}: concorda (diferença de até R$ 4 mil), "
            "diverge, sem_oficial (oficial nula) ou sem_icpc09 (ICPC 09 nulo) (panel_release.agreement).",
            "sem_icpc09 se ICPC 09 nulo; sem_oficial se oficial nula; concorda se |ICPC 09 − oficial| ≤ 4.000; senão diverge.")


def growth(labels):
    for v in GROWTH:
        panel = f"{v}_ttm_yoy_panel"
        add(f"{panel}__prior_restated", f"Ano anterior reapresentado — {labels[panel]}", "Doze meses exatos em t−4 trimestres.",
            "booleano",
            f"Verdadeiro quando o TTM de t−4 trimestres usado em {panel} foi reapresentado depois: o TTM reapresentado dessa data difere "
            "do TTM PIT em mais de R$ 4 mil. Nulo quando o crescimento do painel ou um dos dois TTM é nulo (panel_release.growth_columns).",
            f"|{v}_ttm reapresentado em t−4 − {v}_ttm PIT em t−4| > 4.000.",
            "Quando verdadeiro, o crescimento do painel pode misturar bases.")
    for v in GROWTH:
        panel = f"{v}_ttm_yoy_panel"
        add(f"{panel}__prior_restatement_pct", f"Tamanho da reapresentação do ano anterior — {labels[panel]}",
            "Doze meses exatos em t−4 trimestres.", "fração",
            f"Diferença relativa entre o TTM reapresentado e o TTM PIT de t−4 trimestres usado em {panel}; zero quando "
            "__prior_restated é falso; nula quando é nulo ou o PIT é zero (panel_release.growth_columns).",
            f"({v}_ttm reapresentado em t−4 − {v}_ttm PIT em t−4) ÷ |{v}_ttm PIT em t−4|.",
            "Quando diferente de zero, o crescimento do painel pode misturar bases.")
    for v in GROWTH:
        panel, single = f"{v}_ttm_yoy_panel", f"{v}_ttm_yoy_single_basis"
        add(f"{panel}_restated__basis_alert", f"Motivo da base não verificada — {labels[panel]} reapresentado", "Linha.", "texto",
            f"Motivos (yoy_basis_alert da linhagem da rodada reapresentada, unidos por ';') pelos quais a base contábil comum de "
            f"{panel}_restated não foi verificada, como incompatible_comparative_accounting_basis ou "
            "accounting_basis_unproven_after_restatement (panel_release.growth_columns).", "",
            "Vazio = base verificada.")
        add(single, f"Crescimento TTM em base única — {labels[f'{v}_ttm_yoy']}",
            "Doze meses exatos encerrados na referência, contra os doze meses anteriores.", "razão adimensional (base 1)",
            f"Crescimento TTM que nunca divide níveis de bases diferentes: {v}_ttm_yoy_restated quando a base foi verificada e a "
            f"reapresentação não é tardia; senão {v}_ttm_yoy (no corte do PIT) (panel_release.growth_columns; "
            "docs/pesquisa/VARIANTES_PIT_RESTATED.md).",
            f"{v}_ttm_yoy_restated se disponível e sem conflito com documento reapresentado tardiamente; senão {v}_ttm_yoy.",
            "Pode combinar, na mesma coluna, valores reapresentados e no corte; conferir __basis.")
        add(f"{single}__basis", f"Base usada — {single}", "Linha.", "texto",
            f"Qual base foi usada em {single}: reapresentada ou original_no_corte; nula quando o crescimento é nulo "
            "(panel_release.growth_columns).")
        add(f"{single}__fallback_reason", f"Por que não o reapresentado — {single}", "Linha.", "texto",
            f"Motivo de {single} não usar o reapresentado: reapresentacao_tardia_do_documento (algum documento do crescimento "
            "reapresentado foi recebido depois do documento de mesmo tipo do ano seguinte e o valor difere do PIT) ou "
            "reapresentado_sem_base_verificada (o reapresentado é nulo). Nula quando se usou o reapresentado ou não há crescimento "
            "(panel_release.growth_columns).")


def hypotheses(labels):
    for variable, (suffix, marker, yes, no) in HYPOTHESIS_RULES.items():
        column = f"{variable}__{suffix}"
        if suffix == "dda_scope":
            add(column, f"Como o escopo do D&A foi validado — {labels[variable]}", CELL, "texto",
                f"Rótulo da hipótese do D&A de {variable}: {yes} quando a linhagem traz a hipótese {marker} (D&A da DVA igual ao da DFC, "
                f"aceito com receita de construção própria 7.01.03 não nula); {no} nos demais valores; nula sem valor "
                "(panel_release.hypothesis_labels; LEIA_ME_V10D.md).",
                f"{yes} se hypotheses_json contém {marker}; senão {no}.", "Hipótese rotulada; a fórmula do EBITDA não muda.")
        elif suffix == "intangible":
            add(column, f"Origem do intangível no Capex — {labels[variable]}", CELL, "texto",
                f"Rótulo da hipótese do intangível de {variable}: {yes} quando a linhagem traz a hipótese {marker} (nenhuma linha de "
                f"intangível no grupo de investimentos do documento, intangível tomado como zero); {no} nos demais valores; nula sem "
                "valor (panel_release.hypothesis_labels; LEIA_ME_V10D.md).",
                f"{yes} se hypotheses_json contém {marker}; senão {no}.", "Hipótese rotulada.")


def build(dictionary, panel_columns):
    labels = {r["variable"]: r["label"] for r in dictionary.iter_rows(named=True)}
    parents = {r["variable"]: r for r in dictionary.iter_rows(named=True)}
    observation_metadata()
    instrument_and_liquidity()
    observation_alerts()
    for h in (3, 6, 12):
        returns(h)
    window_and_policies()
    route_classes(labels)
    restated(parents)
    icpc09()
    growth(labels)
    hypotheses(labels)
    present = [c for c in panel_columns if any(r["variable"] == c for r in rows)]
    order = {c: i for i, c in enumerate(panel_columns)}
    frame = pl.DataFrame(rows, schema={c: pl.String for c in COLUMNS})
    return frame.filter(pl.col("variable").is_in(present)).sort(pl.col("variable").replace_strict(order, return_dtype=pl.Int64)), frame


def main():
    dictionary = pl.read_parquet(DICTIONARY)
    assert dictionary.columns == COLUMNS, dictionary.columns
    variables = set(dictionary["variable"].to_list())
    panel_columns = list(pl.read_parquet_schema(PANEL))
    undocumented = [c for c in panel_columns if "__gap" not in c and not research_gate.documented(c, variables, wildcard_winsor=False)]
    assert len(undocumented) == EXPECTED, f"{len(undocumented)} colunas não documentadas, esperado {EXPECTED}"
    supplement, everything = build(dictionary, panel_columns)
    extra = sorted(set(everything["variable"]) - set(undocumented))
    assert not extra, f"linhas para colunas que não estão na lista: {extra}"
    supplement.with_columns(pl.all().fill_null("")).write_csv(OUTPUT)

    back = pl.read_csv(OUTPUT, infer_schema=False)
    assert back.columns == COLUMNS, back.columns
    assert all(t == pl.String for t in back.schema.values())
    assert back.height == EXPECTED, back.height
    assert back["variable"].to_list() == undocumented, "a ordem ou o conjunto não coincide com a lista de não documentadas"
    assert back["variable"].n_unique() == back.height, "variável repetida no suplemento"
    repeated = sorted(set(back["variable"]) & variables)
    assert not repeated, f"variáveis já no dicionário da v11.2: {repeated}"
    for c in ["label", "period", "unit", "definition"]:
        empty = back.filter(pl.col(c).fill_null("") == "")["variable"].to_list()
        assert not empty, f"{c} vazio em {empty}"
    aliases = [a for a in back["alias_of"].fill_null("").to_list() if a]
    assert all(a in variables or a in set(back["variable"]) for a in aliases), aliases
    combined = variables | set(back["variable"].to_list())
    still = [c for c in panel_columns if "__gap" not in c and not research_gate.documented(c, combined, wildcard_winsor=False)]
    assert not still, f"colunas ainda sem documentação: {still}"
    unknown = back.filter(pl.col("definition").str.starts_with("Origem não localizada"))["variable"].to_list()
    print(f"suplemento: {back.height} linhas em {OUTPUT.relative_to(ROOT)}")
    print(f"dicionário v11.2: {len(variables)} entradas; painel: {len(panel_columns)} colunas; não documentadas com o suplemento: 0")
    print(f"origem não localizada no código atual: {len(unknown)} colunas: {', '.join(unknown)}")


if __name__ == "__main__":
    main()
