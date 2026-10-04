"""Candidato de instrumento da BR_CVM_015423 (Atom Empreendimentos e Participações, ATOM3; depois Fictor Alimentos/FASA) para a
formação v11, pela regra das 277 e das 32 (fase 4 do plano v11), só no período recuperado pela verificação E12.

Executar da raiz (com PYTHONUTF8=1):
  python data/audits/formacao_v11_20261004/candidatos/fictor/preparar_candidatos_fictor.py base
      -> candidatos_brutos_fictor.csv, descartados_fictor.csv, sucessores_propostos_fictor.csv, fora_das_janelas_fictor.csv,
         codigos_isin_no_periodo_fictor.csv, candidatos_fictor_base.csv (sem fonte de preço) e resumo_base.json.
  python data/audits/formacao_v11_20261004/candidatos/fictor/preparar_candidatos_fictor.py final
      -> depois do Yahoo (data/research/precos_yahoo_fictor_v11_20261004), dos eventos (data/research/eventos_b3_fictor_v11_20261004)
         e da série B3 (data/research/serie_b3_fictor_v11_20261004): candidatos_fictor.csv, series_b3_fictor.parquet (fonte B3) ou
         precos_fictor.parquet e fontes_fictor.csv (fonte Yahoo), janelas_fictor.csv e resumo.json (com a proposta de correção documental em correcao_documental_proposta_fictor.csv).

Cópia adaptada de data/audits/formacao_v11_20261004/candidatos/preparar_candidatos_v11.py (as 32 companhias novas). Diferenças:
- companhia: só a BR_CVM_015423, recuperada por company_periods na E12
  (data/audits/revisao_v11_20261004/evidencias/E12_fictor_atom/company_periods.json: start 2020-06-30, end 2024-12-10);
- linhas da aba Tickers da companhia: INET3 (2011-01-03 a 2014-08-29), ATOM3 (2017-03-23 a 2024-12-18) e FICT3 (2024-12-19 a
  2025-12-30). normalize_candidates roda sobre as três, com as janelas da própria aba, a cobertura 2011-01-03 a 2025-12-30 e a
  tolerância de 5 dias (padrões, como nas 32). Fica só o ATOM3, o único papel negociado no período (os pregões necessários vão
  de 2019-06-28, um ano antes da primeira formação, a 2024-12-10). INET3 e FICT3 vão para descartados_fictor.csv
  (fora_do_periodo_da_companhia);
- sucessão da aba ATOM3 -> FICT3 (propose_successors: mesma classe, 1 dia entre as janelas) RECUSADA: a troca de código e de ISIN
  (BRATOMACNOR1 -> BRFICTACNOR3) é de 19/12/2024, depois do end de 10/12/2024, e o FICT3 é o regime Fictor, fora da continuidade
  (E12-06). Nenhuma linhagem com o ATED3 (Atom Educação, CVM 027677, outro emissor, nascido da cisão de 11/12/2024; E12-08);
- a validade do ATOM3 fica a da aba (2017-03-23 a 2024-12-18); quem corta o período é o company_periods (E12-04);
- conferência das janelas da aba: os pregões da COTAHIST (BDI da política v1) fora das janelas são só os do BDI 08 de 2014-2017
  (INET3 e ATOM3, recuperação judicial do grupo Inepar), antes do período; o script falha se algum cair entre 2019-06-28 e o
  último pregão do ATOM3;
- troca de código ou de ISIN no período: conferida na COTAHIST à vista (códigos com o ISIN do ATOM3 e ISINs do código ATOM3 de
  2019-06-28 a 2024-12-18; esperado: só ATOM3/BRATOMACNOR1);
- renomeação pelo Yahoo (passo renomeacoes das 32): não se aplica, porque a regra só busca candidatos negociados em 2025 e o
  último pregão do ATOM3 é 18/12/2024. O FICT3.SA entra no pedido do Yahoo só como diagnóstico (histórico migrado?), nunca como
  fonte;
- final: fonte de preço pela regra da v8 (Yahoo quando o ATOM3.SA tem barras; senão ATOM3.B3) e a tabela de janelas
  (presença no ano anterior e retorno de 3 meses de cada formação trimestral de 2020-06-30 a 2024-09-30), pelas funções de
  marketdata/services/formation_panel.py.

Nada fora desta pasta é gravado. Ordem: base -> gerar_pedido/extract/consolidar (precos_yahoo_fictor_v11_20261004) ->
coletar_eventos (eventos_b3_fictor_v11_20261004) -> construir (serie_b3_fictor_v11_20261004) -> final.
"""
import json
import math
import sys
from datetime import date
from pathlib import Path

import pandas as pd
import polars as pl

from marketdata.services.instrument_candidates import attach_ids, normalize_candidates, propose_successors
from marketdata.utils.files import compute_file_sha256

ROOT = Path.cwd()
O = Path(__file__).resolve().parent
CAND = O.parent
SHEET = ROOT / "Base_Referencia_B3_CVM_2011_2025_revisada.xlsx"
VISTA = ROOT / "data/research/cotahist_vista_v11_20261004"
POLICY_V1 = ROOT / "data/research/round5/research_policy_v1.json"
E12 = ROOT / "data/audits/revisao_v11_20261004/evidencias/E12_fictor_atom"
V11 = CAND / "candidatos_v11.csv"
V11_FORMATION = CAND / "candidatos_formacao_v11.csv"
COMPANY = "BR_CVM_015423"
TICKER = "ATOM3"
PERIOD_START, PERIOD_END = date(2020, 6, 30), date(2024, 12, 10)
NEEDED_FROM = date(2019, 6, 28)  # um ano antes da primeira formação (year_before(2020-06-30) = 2019-06-30), com folga
COVERAGE_START, COVERAGE_END = date(2011, 1, 3), date(2025, 12, 30)
DATA_CUTOFF = date(2026, 10, 1)
PERIOD_REASON = {
    "INET3": "INET3 (Inepar Telecom) negociado até 2014-08-29 no BDI 02 (2015-10-13 no BDI 08): anterior ao período da companhia "
             "(company_periods 2020-06-30 a 2024-12-10, E12-01)",
    "FICT3": "FICT3 (Fictor Alimentos, ISIN BRFICTACNOR3) negociado desde 2024-12-19: posterior ao end de 2024-12-10; regime Fictor/FASA "
             "fora da continuidade (E12-06)"}
REJECTED = {(COMPANY, "ATOM3", "FICT3"): (
    "troca de código e ISIN em 19/12/2024, depois do end do company_periods (2024-12-10); o FICT3 é o regime Fictor, fora da continuidade "
    "(E12-06); a janela da formação de 2024-09-30, a única que a atravessaria, já sai pelo end (E12-05)")}
E12_DOCS = [E12 / "company_periods.json", E12 / "verificacao.json", E12 / "LEIA_ME.md"]


def allowed_bdi():
    policy = json.loads(POLICY_V1.read_text("utf8"))["price_policy"]
    return policy["markets"], sorted(k for k, v in policy["bdi"].items() if v.get("decision") == "allow")


def sheet_company():
    sheet = pl.from_pandas(pd.read_excel(SHEET, sheet_name="Tickers", dtype=str))
    sheet = sheet.with_columns(("BR_CVM_" + pl.col("codigo_cvm").str.zfill(6)).alias("company_id"),
                               pl.col("ticker").str.strip_chars().str.to_uppercase(), pl.col("isin").str.strip_chars().str.to_uppercase())
    return sheet.filter(pl.col("company_id") == COMPANY)


def vista_quotes(tickers, all_bdi=False):
    """COTAHIST à vista (010) dos tickers, só os BDI da política v1 (salvo all_bdi), com a data como Date (scan + filtro)."""
    markets, bdi = allowed_bdi()
    q = pl.scan_parquet(VISTA / "anos" / "*.parquet").filter(pl.col("ticker").is_in(sorted(tickers)) & pl.col("market_type_code").is_in(markets))
    if not all_bdi:
        q = q.filter(pl.col("bdi_code").is_in(bdi))
    return q.select("ticker", "isin", pl.col("date").str.to_date(), "bdi_code", "close_per_unit", "short_name", "source_line").collect()


def evidence(pairs, sheet, quotes):
    """Evidência mecânica de cada sucessão proposta (a mesma função das 32, com a COTAHIST à vista e a política v1)."""
    sessions = sorted(pl.scan_parquet(VISTA / "anos" / "*.parquet").select(pl.col("date").str.to_date()).unique().collect()["date"].to_list())
    index = {d: i for i, d in enumerate(sessions)}
    cnpj = {(r["company_id"], r["ticker"]): r["cnpj_digits"] for r in sheet.select("company_id", "ticker", "cnpj_digits").unique().iter_rows(named=True)}
    rows = []
    for p in pairs.iter_rows(named=True):
        old = quotes.filter((pl.col("ticker") == p["old_ticker"]) & (pl.col("isin") == p["old_isin"])).sort("date")
        new = quotes.filter((pl.col("ticker") == p["new_ticker"]) & (pl.col("isin") == p["new_isin"])).sort("date")
        start = new["date"][0]
        before = old.filter(pl.col("date") < start)
        last_old = before.row(-1, named=True) if before.height else None
        first_new = new.row(0, named=True)
        jump = math.log(first_new["close_per_unit"] / last_old["close_per_unit"]) if last_old and last_old["close_per_unit"] and first_new["close_per_unit"] else None
        rows.append({**p, "old_last_trade": last_old["date"] if last_old else None, "new_first_trade": start,
                     "sessions_between": index[start] - index[last_old["date"]] if last_old else None,
                     "log_jump": round(jump, 4) if jump is not None else None,
                     "old_trades_after_new_start": old.filter(pl.col("date") >= start).height,
                     "same_cnpj_in_sheet": cnpj.get((p["company_id"], p["old_ticker"])) == cnpj.get((p["company_id"], p["new_ticker"])),
                     "junction_break_expected": jump is not None and abs(jump) > 0.3,
                     "old_name_cotahist": last_old["short_name"].strip() if last_old else None, "new_name_cotahist": first_new["short_name"].strip(),
                     "document": (E12 / "verificacao.json").relative_to(ROOT).as_posix(), "document_sha256": compute_file_sha256(E12 / "verificacao.json")})
    return pl.DataFrame(rows, infer_schema_length=None)


def outside_windows(sheet, quotes):
    """Pregões da COTAHIST (BDI v1) dentro da cobertura 2011-2025 fora de todas as janelas da aba do mesmo ticker e companhia,
    ou com ISIN diferente do da aba (a mesma função das 32)."""
    windows = sheet.select("company_id", "ticker", pl.col("isin").alias("sheet_isin"), pl.col("primeiro_pregao").str.slice(0, 10).str.to_date().alias("w_start"),
                           pl.col("ultimo_pregao").str.slice(0, 10).str.to_date().alias("w_end"))
    q = quotes.filter(pl.col("date").is_between(COVERAGE_START, COVERAGE_END)).join(windows, on="ticker", how="inner")
    inside = q.filter(pl.col("date").is_between(pl.col("w_start"), pl.col("w_end")) & (pl.col("isin") == pl.col("sheet_isin")))
    return (q.select("company_id", "ticker", "isin", "date", "bdi_code", "close_per_unit").unique()
            .join(inside.select("company_id", "ticker", "isin", "date").unique(), on=["company_id", "ticker", "isin", "date"], how="anti").sort("ticker", "date"))


def codes_in_period(candidate):
    """Códigos e ISINs ligados ao papel no período necessário (2019-06-28 ao último pregão do ATOM3), em qualquer BDI: os códigos
    com o ISIN do candidato e os ISINs do código do candidato; mais o primeiro pregão dos códigos que o sucedem pelo mesmo nome
    de pregão ou pelo mesmo emissor (registrados, fora do período)."""
    last = candidate["valid_to"]
    scan = pl.scan_parquet(VISTA / "anos" / "*.parquet").filter(pl.col("market_type_code") == "010").with_columns(pl.col("date").str.to_date())
    in_period = scan.filter(pl.col("date").is_between(NEEDED_FROM, last) & ((pl.col("isin") == candidate["isin"]) | (pl.col("ticker") == candidate["ticker"])))
    linked = (in_period.group_by("ticker", "isin", "bdi_code").agg(pl.len().alias("pregoes"), pl.col("date").min().alias("primeiro"), pl.col("date").max().alias("ultimo"),
                                                                    pl.col("short_name").str.strip_chars().unique().sort().str.join("|").alias("nomes"))
              .with_columns(pl.lit("no_periodo").alias("relacao")).collect())
    after = (scan.filter(pl.col("ticker").is_in(["FICT3", "FASA3", "ATED3"]))
             .group_by("ticker", "isin", "bdi_code").agg(pl.len().alias("pregoes"), pl.col("date").min().alias("primeiro"), pl.col("date").max().alias("ultimo"),
                                                         pl.col("short_name").str.strip_chars().unique().sort().str.join("|").alias("nomes"))
             .with_columns(pl.when(pl.col("ticker") == "ATED3").then(pl.lit("outro_emissor_cisao_sem_linhagem")).otherwise(pl.lit("depois_do_periodo_sem_linhagem")).alias("relacao"))
             .collect())
    return pl.concat([linked, after]).sort("primeiro", "ticker", "bdi_code")


def base():
    sheet = sheet_company()
    candidates_all, discarded = normalize_candidates(sheet, {COMPANY})
    candidates_all.write_csv(O / "candidatos_brutos_fictor.csv")
    quotes = vista_quotes(sheet["ticker"].unique().to_list())
    outside = outside_windows(sheet, quotes)
    outside.write_csv(O / "fora_das_janelas_fictor.csv")
    atom = candidates_all.filter(pl.col("ticker") == TICKER)
    if atom.height != 1:
        raise ValueError("o ATOM3 deveria ter exatamente um intervalo na aba")
    atom_row = atom.row(0, named=True)
    in_period = outside.filter(pl.col("date").is_between(NEEDED_FROM, atom_row["valid_to"]))
    if in_period.height:
        raise ValueError(f"{in_period.height} pregões da COTAHIST fora das janelas da aba dentro do período: ver fora_das_janelas_fictor.csv")
    pairs = propose_successors(candidates_all)
    ev = evidence(pairs, sheet, quotes)
    key = pl.concat_list("company_id", "old_ticker", "new_ticker").list.join("|")
    rejected = {"|".join(k): v for k, v in REJECTED.items()}
    ev = ev.with_columns(pl.when(key.is_in(list(rejected))).then(pl.lit("nao")).otherwise(pl.lit("sim")).alias("aceita"),
                         key.replace_strict(rejected, default="planilha_sucessao: mesma companhia e classe na aba, até 10 dias corridos").alias("motivo"))
    ev.write_csv(O / "sucessores_propostos_fictor.csv")
    if set(ev.select("company_id", "old_ticker", "new_ticker").iter_rows()) != set(REJECTED) or ev.filter(pl.col("aceita") == "sim").height:
        raise ValueError(f"sucessões diferentes das esperadas: {ev.select('old_ticker', 'new_ticker', 'aceita').to_dicts()}")
    # Only ATOM3 trades in the company's period; INET3 and FICT3 are recorded as discarded (outside the period).
    out_rows = candidates_all.filter(pl.col("ticker") != TICKER)
    if set(out_rows["ticker"].to_list()) != set(PERIOD_REASON):
        raise ValueError(f"linhas da aba diferentes das esperadas: {out_rows['ticker'].to_list()}")
    excluded = out_rows.with_columns(pl.lit("fora_do_periodo_da_companhia").alias("discard_reason"),
                                     pl.col("ticker").replace_strict(PERIOD_REASON).alias("note"))
    discarded_out = pl.concat([discarded.with_columns(pl.lit(None, pl.String).alias("note"), pl.col("valid_from").cast(pl.Date), pl.col("last_session").cast(pl.Date)),
                               excluded.select("company_id", "ticker", "isin", "share_class", "valid_from", pl.col("valid_to").alias("last_session"), "issuer_name",
                                               "discard_reason", "note")], how="diagonal_relaxed")
    discarded_out.write_csv(O / "descartados_fictor.csv")
    codes = codes_in_period(atom_row)
    codes.write_csv(O / "codigos_isin_no_periodo_fictor.csv")
    linked = codes.filter(pl.col("relacao") == "no_periodo")
    if set(linked.select("ticker", "isin").iter_rows()) != {(TICKER, atom_row["isin"])}:
        raise ValueError("troca de código ou de ISIN dentro do período: ver codigos_isin_no_periodo_fictor.csv")
    merged = attach_ids(atom).sort(["company_id", "ticker", "valid_from"])
    for path in [V11, V11_FORMATION]:
        used = pl.read_csv(path, infer_schema_length=0)
        for column in ["company_id", "ticker", "provider_symbol", "instrument_id"]:
            if set(merged[column].to_list()) & set(used[column].to_list()):
                raise ValueError(f"{column} da 015423 já existe em {path.name}")
    merged.write_csv(O / "candidatos_fictor_base.csv")
    summary = {"companhia": COMPANY, "periodo_company_periods": [str(PERIOD_START), str(PERIOD_END)], "pregoes_necessarios_desde": str(NEEDED_FROM),
               "linhas_da_aba": sheet.select("ticker", "isin", "classe_b3", pl.col("primeiro_pregao").str.slice(0, 10), pl.col("ultimo_pregao").str.slice(0, 10),
                                             "nome_emissor_b3").to_dicts(),
               "brutos": candidates_all.height, "candidatos": merged.height,
               "candidato": merged.drop("instrument_id").with_columns(pl.col("valid_from").cast(pl.String), pl.col("valid_to").cast(pl.String)).to_dicts(),
               "instrument_id": merged["instrument_id"].to_list(),
               "descartados_normalize": discarded.select("company_id", "ticker", "isin", "discard_reason").to_dicts(),
               "fora_do_periodo": excluded.select("ticker", "isin", "discard_reason", "note").to_dicts(),
               "sucessoes": ev.select("company_id", "old_ticker", "new_ticker", "old_last_trade", "new_first_trade", "sessions_between", "log_jump",
                                      "same_cnpj_in_sheet", "aceita", "motivo").to_dicts(),
               "pregoes_fora_das_janelas_da_aba_2011_2025": outside.height,
               "pregoes_fora_das_janelas_por_ticker_bdi": outside.group_by("ticker", "isin", "bdi_code").agg(
                   pl.len().alias("pregoes"), pl.col("date").min().cast(pl.String).alias("primeiro"), pl.col("date").max().cast(pl.String).alias("ultimo")).sort("primeiro").to_dicts(),
               "pregoes_fora_das_janelas_no_periodo": in_period.height,
               "codigos_isin_no_periodo": linked.select("ticker", "isin", "bdi_code", "pregoes", pl.col("primeiro").cast(pl.String), pl.col("ultimo").cast(pl.String)).to_dicts(),
               "codigos_depois_do_periodo": codes.filter(pl.col("relacao") != "no_periodo").select(
                   "ticker", "isin", "bdi_code", "pregoes", pl.col("primeiro").cast(pl.String), pl.col("ultimo").cast(pl.String), "relacao").to_dicts(),
               "politica_bdi_v1": allowed_bdi()[1],
               "inputs": {str(p.relative_to(ROOT)): compute_file_sha256(p) for p in
                          [SHEET, POLICY_V1, VISTA / "manifest.json", V11, V11_FORMATION, ROOT / "marketdata/services/instrument_candidates.py"] + E12_DOCS},
               "code_sha256": compute_file_sha256(Path(__file__)),
               "outputs": {p: compute_file_sha256(O / p) for p in ["candidatos_brutos_fictor.csv", "descartados_fictor.csv", "sucessores_propostos_fictor.csv",
                                                                   "fora_das_janelas_fictor.csv", "codigos_isin_no_periodo_fictor.csv", "candidatos_fictor_base.csv"]}}
    (O / "resumo_base.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2, default=str), encoding="utf8")
    print(json.dumps({k: v for k, v in summary.items() if k not in ("inputs", "outputs")}, ensure_ascii=False, indent=1, default=str))


YAHOO = ROOT / "data/research/precos_yahoo_fictor_v11_20261004"
SERIES_DIR = ROOT / "data/research/serie_b3_fictor_v11_20261004"
EVENTS_DIR = ROOT / "data/research/eventos_b3_fictor_v11_20261004"
CALENDAR_V9 = ROOT / "data/audits/formacao_v9_20261003/resultado/calendario.parquet"
CONFIG_V11A = CAND.parent / "formacao_v11a.json"
SUPPLEMENTARY_V11 = CAND / "series_b3_sem_yahoo_v11.parquet"
SUPPLEMENTARY_V11_FORMATION = CAND / "series_b3_formacao_v11.parquet"
YAHOO_V11 = ROOT / "data/research/precos_yahoo_v11_20261004"
CORRECTIONS_V11 = ROOT / "data/audits/revisao_v11_20261004/retornos/correcoes_v11.parquet"
USED_SERIES = [ROOT / "data/research/serie_b3_20261002/series_b3.parquet", ROOT / "data/research/serie_b3_recuperadas_20261003/series_b3.parquet",
               ROOT / "data/research/serie_b3_v11_20261004/series_b3.parquet", ROOT / "data/research/serie_b3_sucessoes_v11_20261004/series_b3.parquet"]
FIRST_FORMATION, LAST_FORMATION = date(2020, 6, 30), date(2024, 9, 30)
SUPPLEMENTARY_COLUMNS = ["provider_symbol", "date", "source_ticker", "isin", "close", "adjusted_close", "volume", "financial_volume", "trades",
                         "cash_per_share", "share_ratio", "events", "ex_marks", "break_reason", "adjustment_segment", "price_source"]
CORRECTION_COLUMNS = ["company_id", "formation_date", "entry", "exit", "entry_adjusted", "exit_adjusted", "entry_volume", "exit_volume", "entry_segment",
                      "exit_segment", "evidence", "return", "provider_symbol", "correction_type"]
FRE_2022 = E12 / "fontes/fre_2022_v5_doc125676.zip"
FRE_2022_TEXT = E12 / "textos/fre_2022_v5_doc125676.txt"
DECISIONS = [
    "Candidato único ATOM3 (BRATOMACNOR1, ON), com a validade da aba (2017-03-23 a 2024-12-18); o corte do período é o company_periods "
    "(2020-06-30 a 2024-12-10, E12-04), não a validade.",
    "INET3 e FICT3, as outras linhas da aba da 015423, ficam fora (descartados_fictor.csv): negociadas só antes ou só depois do período.",
    "Sucessão ATOM3 -> FICT3 (propose_successors, 1 pregão) recusada: troca de código e ISIN em 19/12/2024, depois do end; FICT3 é o regime "
    "Fictor (E12-06). Nenhuma linhagem com o ATED3 (Atom Educação, CVM 027677, cisão de 11/12/2024; E12-08).",
    "Nenhuma troca de código ou de ISIN no período: na COTAHIST à vista, de 2019-06-28 a 2024-12-18, só há ATOM3/BRATOMACNOR1 (BDI 02).",
    "Fonte de preço pela regra da v8: ATOM3.SA não existe no Yahoo (provider_symbol_not_found) -> série B3 ATOM3.B3. O FICT3.SA, pedido só "
    "como diagnóstico, tem 54 barras de 2026-07-17 a 2026-10-01 e nenhum evento: o Yahoo não migrou o histórico do ATOM3.",
    "Eventos da B3: código ATOM (sem cadastro hoje; consulta pelo nome da COTAHIST, ATOMPAR) e, como auxiliares do mesmo emissor, FICT e FASA "
    "(cadastro FASA, código CVM 15423). As três consultas devolvem os mesmos 3 dividendos (com 28/04/2021, 29/04/2022 e 24/04/2023), "
    "contados uma vez; nenhum evento em ações.",
    "A bonificação de 0,1390451617 (ex em 02/05/2022) não está na B3; pela regra da série (como o PORT3 em 2022 nas 32) vira quebra "
    "unrecorded_stock_event e a janela da formação de 2022-03-31 fica sem retorno. A reconstrução documental (FRE 2022 v5, item 3.3) é "
    "PROPOSTA em correcao_documental_proposta_fictor.csv, no esquema de correcoes_v11.parquet, e não é aplicada aqui.",
    "Janelas: entrada no primeiro pregão do calendário depois da formação e saída no primeiro pregão do calendário na data da formação "
    "seguinte ou depois dela (build_returns de marketdata/services/formation_panel.py); presença no ano anterior por yahoo_liquidity sobre a "
    "série preenchida no calendário (como with_supplementary) e, à parte, pela COTAHIST (pregões do calendário com quantidade > 0).",
]
LIMITATIONS = [
    "Uma linha final estimada pela E12 (formação de 2022-03-31) depende da correção documental proposta; sem ela, 12 das 13 linhas têm retorno.",
    "Fonte única: sem Yahoo para o ATOM3, as janelas não têm conferência entre provedores (validacao_yahoo_trimestral.csv vazio).",
    "Saltos sem evento registrados: 2021-03-31 (3,82 -> 8,84, volume cerca de 100 vezes o usual; fim da janela da formação de 2020-12-31, data "
    "de maturidade) e 2024-10-18 (2,48 -> 4,05, AGE da cisão; janela de 2024-09-30, fora pelo end); 2018-09-03, antes do período.",
    "Quebras fora do período: grupamentos do BDI 08 em 2016-06-03 e 2016-07-26 (sem registro na B3) e a cisão de 2024-12-11 (marca EC), que só "
    "atinge a janela de 2024-09-30, já fora pelo end; essa janela também não tem pregão de saída (ATOM3 termina em 2024-12-18).",
    "Dois pregões do ATOM3 fora do calendário da formação v9 (2017-05-29 e 2020-11-20) saem no preenchimento, como em with_supplementary.",
]


def filled(series, calendar):
    """The supplementary series as the formation sees it (with_supplementary): filled to the calendar, bars off it dropped."""
    from marketdata.services.b3_total_return import fill_calendar
    from marketdata.services.formation_panel import SUPPLEMENTARY
    out = fill_calendar(series.select(SUPPLEMENTARY), calendar, outside="drop").select(SUPPLEMENTARY)
    return out.with_columns(pl.col("adjustment_segment").cast(pl.Int64), pl.col("volume").cast(pl.Int64))


def window_returns(formation, prices, calendar, label):
    from marketdata.services.formation_panel import build_returns
    r, _ = build_returns(formation, prices, calendar)
    return r.select("company_id", "formation_date", "entry", "exit", pl.col("return_yahoo_adj").alias(f"retorno_3m_{label}"),
                    pl.col("return_status").alias(f"status_{label}"), pl.col("entry_adjusted").alias(f"entrada_ajustada_{label}"),
                    pl.col("exit_adjusted").alias(f"saida_ajustada_{label}"))


def final():
    """Price source by the v8 rule, the supplementary series (or Yahoo bars) in the exact v11 schemas, and the window table."""
    from marketdata.services.formation_panel import apply_return_corrections, build_returns, formation_dates, load_candidates, yahoo_liquidity
    from marketdata.services.liquidity import year_before
    base_rows = pl.read_csv(O / "candidatos_fictor_base.csv", infer_schema_length=0)
    v11 = pl.read_csv(V11, infer_schema_length=0)
    v11_formation = pl.read_csv(V11_FORMATION, infer_schema_length=0)
    yahoo_prices = pl.read_parquet(YAHOO / "precos.parquet")
    yahoo = set(yahoo_prices.filter(pl.col("adjusted_close").is_not_null())["provider_symbol"].unique().to_list())
    series = pl.read_parquet(SERIES_DIR / "series_b3.parquet")
    b3 = set(series["provider_symbol"].unique().to_list())
    b3_symbol = pl.col("ticker") + ".B3"
    use_b3 = ~pl.col("provider_symbol").is_in(sorted(yahoo)) & b3_symbol.is_in(sorted(b3))
    new = base_rows.with_columns(
        pl.when(use_b3).then(pl.lit("b3_cotahist_total_return")).when(pl.col("provider_symbol").is_in(sorted(yahoo)))
        .then(pl.lit("yahoo_chart_adjusted_close")).alias("price_source"),
        pl.when(use_b3).then(b3_symbol).otherwise(pl.col("provider_symbol")).alias("provider_symbol")).select(v11.columns)
    if new["price_source"].null_count():
        raise ValueError("candidato sem série")
    for used in [v11, v11_formation]:
        for column in ["instrument_id", "provider_symbol", "company_id", "ticker"]:
            if set(new[column].to_list()) & set(used[column].to_list()):
                raise ValueError(f"{column} repetido entre a v11 e a 015423")
    target = O / "candidatos_fictor.csv"
    new.write_csv(target)
    loaded = load_candidates(target)
    if loaded.height != new.height or target.read_text("utf8").splitlines()[0].split(",") != v11.columns:
        raise ValueError("load_candidates não leu o candidato ou o cabeçalho difere do da v11")
    # The appended files (as the formation would read them) must load too: the bytes of candidatos_v11.csv and of
    # candidatos_formacao_v11.csv (the file of formacao_v11a.json) plus this row, in a temporary folder.
    import tempfile
    joined = {}
    for path, frame in [(V11, v11), (V11_FORMATION, v11_formation)]:
        raw = path.read_bytes()
        with tempfile.TemporaryDirectory() as tmp:
            probe = Path(tmp) / "candidatos_mais_fictor.csv"
            probe.write_bytes(raw + (b"" if raw.endswith(b"\n") else b"\n") + new.write_csv(include_header=False).encode("utf8"))
            loaded_joined = load_candidates(probe)
        joined[path.name] = {"linhas": loaded_joined.height, "companhias": loaded_joined["company_id"].n_unique(),
                             "ok": loaded_joined.height == frame.height + new.height and loaded_joined["company_id"].n_unique() == frame["company_id"].n_unique() + 1}
    joined_ok = all(v["ok"] for v in joined.values())
    source = new["price_source"][0]
    symbol = new["provider_symbol"][0]
    used_symbols = set(pl.scan_parquet(YAHOO_V11 / "precos.parquet").select("provider_symbol").unique().collect()["provider_symbol"].to_list())
    for p in USED_SERIES + [SUPPLEMENTARY_V11, SUPPLEMENTARY_V11_FORMATION]:
        used_symbols |= set(pl.read_parquet(p, columns=["provider_symbol"])["provider_symbol"].unique().to_list())
    if symbol in used_symbols or "ATOM3.SA" in used_symbols:
        raise ValueError("símbolo já usado na v11")
    outputs = ["candidatos_fictor.csv"]
    supplementary_v11 = pl.read_parquet(SUPPLEMENTARY_V11)
    if source == "b3_cotahist_total_return":
        added = series.filter(pl.col("provider_symbol") == symbol).select(SUPPLEMENTARY_COLUMNS).cast(supplementary_v11.schema)
        added.write_parquet(O / "series_b3_fictor.parquet", compression="zstd")
        reread = pl.read_parquet(O / "series_b3_fictor.parquet")
        schema_ok = (reread.schema == supplementary_v11.schema == pl.read_parquet_schema(SUPPLEMENTARY_V11_FORMATION)
                     and pl.concat([supplementary_v11.head(1), reread], how="vertical").height == reread.height + 1 and reread.equals(added))
        outputs.append("series_b3_fictor.parquet")
    else:
        prices_v11_schema = pl.read_parquet_schema(YAHOO_V11 / "precos.parquet")
        added = yahoo_prices.filter(pl.col("provider_symbol") == symbol)
        added.write_parquet(O / "precos_fictor.parquet", compression="zstd")
        pl.read_csv(YAHOO / "fontes.csv", infer_schema_length=0).filter(pl.col("provider_symbol") == symbol).write_csv(O / "fontes_fictor.csv")
        schema_ok = pl.read_parquet_schema(O / "precos_fictor.parquet") == prices_v11_schema
        outputs += ["precos_fictor.parquet", "fontes_fictor.csv"]
    if not (schema_ok and joined_ok):
        raise ValueError("esquema diferente do da v11 ou candidatos não carregam juntos")
    # Windows of the quarterly formations 2020-06-30 .. 2024-09-30.
    calendar = pl.read_parquet(CALENDAR_V9)
    dates = formation_dates(FIRST_FORMATION, LAST_FORMATION)
    policy = json.loads(CONFIG_V11A.read_text("utf8"))["instrument_policy"]
    prices = filled(added, calendar) if source == "b3_cotahist_total_return" else added
    off_calendar = added.join(calendar.select("date"), on="date", how="anti")
    measures = yahoo_liquidity(loaded, prices, calendar, dates, policy)
    days = calendar.select("date").sort("date")
    markets, bdi = allowed_bdi()
    cot = (pl.scan_parquet(VISTA / "anos" / "*.parquet").filter((pl.col("ticker") == TICKER) & pl.col("market_type_code").is_in(markets) & pl.col("bdi_code").is_in(bdi))
           .select(pl.col("date").str.to_date(), "quantity").collect().group_by("date").agg(pl.col("quantity").sum()))
    cand = loaded.row(0, named=True)
    rows = []
    for d in dates:
        lo = max(date.fromisoformat(year_before(d)), cand["valid_from"])
        day_before = date.fromordinal(d.toordinal() - 1)
        hi = min(day_before, cand["valid_to"]) if cand["valid_to"] else day_before
        span = days.filter(pl.col("date").is_between(lo, hi))
        traded = span.join(cot.filter(pl.col("quantity") > 0), on="date", how="semi").height
        rows.append({"formation_date": d, "sessoes_esperadas_cotahist": span.height, "sessoes_negociadas_cotahist": traded,
                     "presenca_cotahist": traded / span.height if span.height else None})
    cot_presence = pl.DataFrame(rows)
    keys = pl.DataFrame({"company_id": [COMPANY] * len(dates), "formation_date": dates})
    from marketdata.services.formation_panel import quarter_end
    formation = keys.with_columns(pl.col("formation_date").map_elements(lambda x: quarter_end(x, 1), return_dtype=pl.Date).alias("next_formation_date"),
                                  pl.lit(cand["instrument_id"]).alias("instrument_id"), pl.lit(symbol).alias("provider_symbol"))
    b3_prices = filled(series.filter(pl.col("provider_symbol") == cand["ticker"] + ".B3").select(SUPPLEMENTARY_COLUMNS), calendar)
    documental = pl.read_parquet(SERIES_DIR / "series_b3_bonificacao_documental.parquet").select(SUPPLEMENTARY_COLUMNS)
    doc_prices = filled(documental, calendar)
    r_source = window_returns(formation, prices, calendar, "fonte")
    r_b3 = window_returns(formation.with_columns(pl.lit(cand["ticker"] + ".B3").alias("provider_symbol")), b3_prices, calendar, "b3")
    r_doc = window_returns(formation.with_columns(pl.lit(cand["ticker"] + ".B3").alias("provider_symbol")), doc_prices, calendar, "b3_bonificacao_documental")
    # Events, breaks and unexplained jumps inside each window (entry exclusive of the formation day, exit inclusive).
    flagged = (series.filter(pl.col("provider_symbol") == cand["ticker"] + ".B3").sort("date").with_columns(pl.col("close").shift(1).alias("_previous"))
               .filter(pl.col("events").is_not_null() | pl.col("break_reason").is_not_null() | (pl.col("log_gross").abs() > 0.4)))
    mark_rows = []
    for x in flagged.iter_rows(named=True):
        text = x["events"] or ""
        if x["break_reason"]:
            text += f" [quebra: {x['break_reason']}, marca {x['ex_marks']}]"
        if not x["events"] and not x["break_reason"]:
            text = f"salto sem evento ({x['_previous']} -> {x['close']})"
        mark_rows.append({"date": x["date"], "mark": text.strip()})
    marks = pl.DataFrame(mark_rows, schema={"date": pl.Date, "mark": pl.String})
    e12 = (pl.read_csv(E12 / "tabelas/estimativa_linhas_por_data.csv", infer_schema_length=0)
           .filter(pl.col("cenario") == "proposta_2020-06-30_2024-12-10")
           .select(pl.col("data_formacao").str.to_date().alias("formation_date"), pl.col("presenca_ano_anterior").cast(pl.Float64).alias("presenca_e12"),
                   (pl.col("madura") == "true").alias("linha_final_estimada_e12")))
    m = measures.select("formation_date", "ticker", "provider_symbol", "window_start", "window_end", "expected_sessions", "covered_sessions", "traded_sessions",
                        "presence", "coverage_fraction", "full_history", "calculable", "mean_daily_volume", "liquidity_95")
    table = (keys.join(m, on="formation_date", how="left").join(cot_presence, on="formation_date", how="left")
             .join(r_source, on=["company_id", "formation_date"], how="left").join(r_b3.drop("entry", "exit"), on=["company_id", "formation_date"], how="left")
             .join(r_doc.drop("entry", "exit"), on=["company_id", "formation_date"], how="left").join(e12, on="formation_date", how="left"))
    in_window = []
    for r in table.select("formation_date", "entry", "exit").iter_rows(named=True):
        hit = marks.filter(pl.col("date").is_between(r["entry"], r["exit"], closed="right")) if r["entry"] and r["exit"] else marks.clear()
        in_window.append("; ".join(f"{x['date']}: {x['mark']}" for x in hit.iter_rows(named=True)) or None)
    table = table.with_columns(
        pl.lit(source).alias("fonte_escolhida"),
        pl.Series("eventos_na_janela", in_window, dtype=pl.String),
        (pl.col("presence") >= policy["minimum_presence"]).alias("presenca_fonte_095"),
        (pl.col("presenca_cotahist") >= policy["minimum_presence"]).alias("presenca_cotahist_095"),
        ((pl.col("formation_date") >= PERIOD_START) & (pl.col("exit") <= PERIOD_END)).alias("dentro_do_company_periods"),
        (pl.col(f"retorno_3m_b3") - pl.col("retorno_3m_fonte")).alias("diferenca_b3_menos_fonte")).rename(
        {"presence": "presenca_fonte", "expected_sessions": "sessoes_esperadas_fonte", "covered_sessions": "sessoes_cobertas_fonte",
         "traded_sessions": "sessoes_negociadas_fonte", "coverage_fraction": "cobertura_fonte", "full_history": "historico_completo",
         "calculable": "calculavel", "mean_daily_volume": "volume_medio_diario_fonte", "liquidity_95": "liquidez_95_fonte"})
    table = table.select(
        "company_id", "formation_date", "ticker", "provider_symbol", "fonte_escolhida", "window_start", "window_end", "sessoes_esperadas_fonte", "sessoes_cobertas_fonte",
        "sessoes_negociadas_fonte", "presenca_fonte", "cobertura_fonte", "historico_completo", "calculavel", "liquidez_95_fonte", "presenca_fonte_095",
        "volume_medio_diario_fonte", "sessoes_esperadas_cotahist", "sessoes_negociadas_cotahist", "presenca_cotahist", "presenca_cotahist_095", "presenca_e12",
        "entry", "exit", "retorno_3m_fonte", "status_fonte", "entrada_ajustada_fonte", "saida_ajustada_fonte", "retorno_3m_b3", "status_b3",
        "diferenca_b3_menos_fonte", "retorno_3m_b3_bonificacao_documental", "status_b3_bonificacao_documental", "eventos_na_janela",
        "dentro_do_company_periods", "linha_final_estimada_e12").sort("formation_date")
    table.write_csv(O / "janelas_fictor.csv")
    outputs.append("janelas_fictor.csv")
    if (table["presenca_fonte"] - table["presenca_cotahist"]).abs().max() > 1e-12 or not (table["sessoes_esperadas_fonte"] == table["sessoes_esperadas_cotahist"]).all():
        raise ValueError("presença da fonte diferente da presença pela COTAHIST")
    # Documental correction PROPOSED (not applied) for windows that only the unrecorded bonus breaks: the schema of
    # data/audits/revisao_v11_20261004/retornos/correcoes_v11.parquet, checked here with apply_return_corrections.
    broken = table.filter((pl.col("status_fonte") == "adjustment_break_in_window") & (pl.col("status_b3_bonificacao_documental") == "observed")
                          & pl.col("dentro_do_company_periods"))
    vol = b3_prices.filter(pl.col("volume") > 0).select("date", pl.col("volume").cast(pl.Float64))
    fre_sha = compute_file_sha256(FRE_2022)
    pct = lambda x, n=2: f"{x:+.{n}%}".replace(".", ",")
    day_gross = math.exp(documental.filter(pl.col("date") == date(2022, 5, 2)).select(
        (pl.col("close") * pl.col("share_ratio") / (pl.lit(2.97) - pl.col("cash_per_share"))).log()).item()) - 1
    if abs(documental.filter(pl.col("date") == date(2022, 4, 29))["close"].item() - 2.97) > 1e-9:
        raise ValueError("fechamento de 29/04/2022 diferente do esperado")
    proposals = []
    for r in broken.iter_rows(named=True):
        doc = documental.filter(pl.col("date").is_in([r["entry"], r["exit"]])).sort("date")
        entry_adj, exit_adj = doc["adjusted_close"][0], doc["adjusted_close"][1]
        ev = vol.filter(pl.col("date") == r["entry"])["volume"]
        xv = vol.filter(pl.col("date") == r["exit"])["volume"]
        evidence_text = (f"Fictor/Atom (E12): bonificação de 0,1390451617 ação ON nova por ação ON (AGO/AGE de 29/04/2022, data-base 29/04/2022, "
                         f"ex em 02/05/2022), sem registro na B3 (GetListedSupplementCompany ATOM/FICT/FASA sem stockDividends; "
                         f"data/research/eventos_b3_fictor_v11_20261004/respostas); FRE 2022 v5 da CVM 015423 (documento 125676), quadro 796, item 3.3 "
                         f"({FRE_2022.relative_to(ROOT).as_posix()}, sha256 {fre_sha[:16]}…; texto {FRE_2022_TEXT.relative_to(ROOT).as_posix()}, linha 2522); "
                         f"dividendo de R$ 0,06897999492 por ação antiga com data com 29/04/2022 (B3) sem direito para as ações bonificadas. "
                         f"COTAHIST: 2,97 em 29/04/2022, 2,61 em 02/05/2022 com marca EDB e distribuição 104 -> 105. Série ATOM3.B3 recalculada com o "
                         f"evento (data/research/serie_b3_fictor_v11_20261004/series_b3_bonificacao_documental.parquet): retorno bruto do dia "
                         f"2,61 x 1,1390451617 / (2,97 - 0,06898) - 1 = {pct(day_gross)}; janela {r['entry']} a {r['exit']} "
                         f"{pct(r['retorno_3m_b3_bonificacao_documental'], 4)} (série B3 sem o evento: quebra unrecorded_stock_event, sem retorno).")
        proposals.append({"company_id": COMPANY, "formation_date": r["formation_date"], "entry": r["entry"], "exit": r["exit"], "entry_adjusted": entry_adj,
                          "exit_adjusted": exit_adj, "entry_volume": ev[0] if ev.len() else None, "exit_volume": xv[0] if xv.len() else None,
                          "entry_segment": None, "exit_segment": None, "evidence": evidence_text, "return": exit_adj / entry_adj - 1,
                          "provider_symbol": symbol, "correction_type": "documental"})
    corrections_schema = pl.read_parquet_schema(CORRECTIONS_V11)
    proposal = pl.DataFrame(proposals, schema=dict(corrections_schema)).select(CORRECTION_COLUMNS)
    proposal.write_csv(O / "correcao_documental_proposta_fictor.csv")
    outputs.append("correcao_documental_proposta_fictor.csv")
    # The proposal passes the formation's own checks (strict) on the windows built from the chosen source.
    returns_source, _ = build_returns(formation, prices, calendar)
    applied = apply_return_corrections(returns_source, proposal, {"snapshot": "correcao_documental_proposta_fictor.csv", "chart_sha256": "conferencia"})
    applied_ok = applied.filter(pl.col("return_correction_type") == "documental").select("formation_date", "return_status", "return_yahoo_adj")
    summary = {
        "companhia": COMPANY, "periodo_company_periods": [str(PERIOD_START), str(PERIOD_END)],
        "candidatos": new.height, "candidato": new.to_dicts(),
        "fonte_escolhida": source, "simbolo": symbol,
        "regra_v8": "Yahoo quando o símbolo .SA do candidato tem barras na coleta; senão <ticker>.B3",
        "yahoo": {"pedidos": json.loads((YAHOO / "pedido_yahoo.json").read_text("utf8"))["identifiers"],
                  "fontes": pl.read_csv(YAHOO / "fontes.csv", infer_schema_length=0).select("provider_symbol", "status").to_dicts(),
                  "barras_por_simbolo": yahoo_prices.group_by("provider_symbol").agg(pl.len().alias("barras"), pl.col("date").min().cast(pl.String).alias("primeira"),
                                                                                    pl.col("date").max().cast(pl.String).alias("ultima")).to_dicts(),
                  "eventos_yahoo": json.loads((YAHOO / "verificacao.json").read_text("utf8"))["eventos_yahoo"]},
        "barras_fonte": added.height, "barras_fonte_primeira_ultima": [str(added["date"].min()), str(added["date"].max())],
        "barras_fonte_no_periodo_necessario": added.filter(pl.col("date").is_between(NEEDED_FROM, PERIOD_END)).height,
        "barras_fora_do_calendario_v9": off_calendar.height, "barras_fora_do_calendario_v9_datas": [str(x) for x in off_calendar["date"].to_list()],
        "quebras_fonte": added.filter(pl.col("break_reason").is_not_null()).select(pl.col("date").cast(pl.String), "break_reason", "ex_marks").to_dicts(),
        "proventos_ligados": added.filter(pl.col("events").is_not_null()).select(pl.col("date").cast(pl.String), "events", "cash_per_share", "share_ratio",
                                                                                 "break_reason").to_dicts(),
        "esquema_igual_ao_da_v11": schema_ok, "load_candidates_sozinho": loaded.height, "load_candidates_anexado": joined,
        "formacoes": len(dates),
        "presenca_fonte_acima_de_095": int(table["presenca_fonte_095"].sum()), "presenca_cotahist_acima_de_095": int(table["presenca_cotahist_095"].sum()),
        "liquidez_95_fonte": int(table["liquidez_95_fonte"].sum()),
        "presenca_minima_fonte": table["presenca_fonte"].min(), "presenca_minima_cotahist": table["presenca_cotahist"].min(),
        "presenca_igual_e12": bool((table["presenca_fonte"] == table["presenca_e12"]).all()),
        "retorno_por_status": table.group_by("status_fonte").len().sort("status_fonte").to_dicts(),
        "janelas_com_retorno_dentro_do_company_periods": table.filter(pl.col("dentro_do_company_periods") & (pl.col("status_fonte") == "observed")).height,
        "janelas_dentro_do_company_periods": int(table["dentro_do_company_periods"].sum()),
        "linhas_finais_estimadas_e12_com_retorno": table.filter(pl.col("linha_final_estimada_e12") & (pl.col("status_fonte") == "observed")).height,
        "linhas_finais_estimadas_e12": int(table["linha_final_estimada_e12"].fill_null(False).sum()),
        "correcao_documental_proposta": proposal.select(pl.col("formation_date").cast(pl.String), pl.col("entry").cast(pl.String), pl.col("exit").cast(pl.String),
                                                        "return", "correction_type").to_dicts(),
        "correcao_documental_passa_nas_conferencias_da_formacao": applied_ok.with_columns(pl.col("formation_date").cast(pl.String)).to_dicts(),
        "decisoes": DECISIONS, "limitacoes": LIMITATIONS,
        "politica_de_instrumento": policy,
        "inputs": {str(p.relative_to(ROOT)): compute_file_sha256(p) for p in
                   [O / p for p in ["candidatos_brutos_fictor.csv", "descartados_fictor.csv", "sucessores_propostos_fictor.csv", "fora_das_janelas_fictor.csv",
                                         "codigos_isin_no_periodo_fictor.csv", "candidatos_fictor_base.csv", "resumo_base.json"]]
                   + [V11, V11_FORMATION, YAHOO / "pedido_yahoo.json", YAHOO / "precos.parquet", YAHOO / "fontes.csv", YAHOO / "verificacao.json",
                    SERIES_DIR / "series_b3.parquet", SERIES_DIR / "series_b3_bonificacao_documental.parquet", SERIES_DIR / "manifest.json",
                    EVENTS_DIR / "manifest.json", EVENTS_DIR / "eventos_dinheiro.parquet", EVENTS_DIR / "eventos_acoes.parquet",
                    SUPPLEMENTARY_V11, SUPPLEMENTARY_V11_FORMATION, YAHOO_V11 / "precos.parquet", CALENDAR_V9, CONFIG_V11A, CORRECTIONS_V11, VISTA / "manifest.json",
                    FRE_2022, FRE_2022_TEXT, E12 / "tabelas/estimativa_linhas_por_data.csv", ROOT / "marketdata/services/formation_panel.py",
                    ROOT / "marketdata/services/b3_total_return.py"] + E12_DOCS},
        "code_sha256": compute_file_sha256(Path(__file__)),
        "outputs": {p: compute_file_sha256(O / p) for p in outputs}}
    (O / "resumo.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2, default=str), encoding="utf8")
    print(json.dumps({k: v for k, v in summary.items() if k not in ("inputs", "outputs", "politica_de_instrumento")}, ensure_ascii=False, indent=1, default=str))


if __name__ == "__main__":
    {"base": base, "final": final}[sys.argv[1]]()
