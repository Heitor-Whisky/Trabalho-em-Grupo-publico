"""Candidatos de instrumento das 32 companhias novas da v11 (fase 4 do plano v11), pela regra das 277.

Executar da raiz (com PYTHONUTF8=1):
  python data/audits/formacao_v11_20261004/candidatos/preparar_candidatos_v11.py base
      -> candidatos_brutos_v11.csv, descartados_v11.csv (inclui o SMLE3 excluído), sucessores_propostos_v11.csv (com a
         evidência mecânica e a decisão de cada par), renomeacoes_validadas_v11.csv, fora_das_janelas_v11.csv,
         fins_em_2026_v11.csv, candidatos_novas_base.csv (sem fonte de preço) e resumo_base.json.
  python data/audits/formacao_v11_20261004/candidatos/preparar_candidatos_v11.py renomeacoes
      -> depois da coleta do Yahoo (data/research/precos_yahoo_v11_20261004): renomeacoes_propostas_v11.csv. Única etapa
         com rede deste script (busca do Yahoo por ISIN e, sem resultado na B3, por nome).
  python data/audits/formacao_v11_20261004/candidatos/preparar_candidatos_v11.py final
      -> depois das séries da B3 (data/research/serie_b3_v11_20261004): candidatos_v11.csv (os 610 da v9, byte a byte,
         mais os das 32), series_b3_sem_yahoo_v11.parquet (os símbolos da v9, intactos, mais os novos usados) e resumo.json.

Cópia adaptada de data/audits/formacao_v9_20261003/candidatos/preparar_candidatos_v9.py (etapa 7c da v9, as 58). Diferenças:
- companhias: as 32 de data/research/round15/selecao_v11.parquet com motivo recovered_round15_dfp_count ou
  recovered_round15_harvest_2025 (conferidas contra universo_v11.parquet, coluna new_v11);
- janelas: as da PRÓPRIA aba Tickers (primeiro_pregao/ultimo_pregao), como nas 277 (formacao_v6 preparar_candidatos.py),
  e não as janelas revisadas da round14. Conferência: nenhum pregão da COTAHIST (BDI da política v1) entre 2011-01-03 e
  2025-12-30 cai fora das janelas da aba (fora_das_janelas_v11.csv vazio);
- cobertura 2011-01-03 a 2025-12-30 e tolerância de 5 dias (padrões de normalize_candidates, como na v8 e na v9);
- evidência mecânica das sucessões: COTAHIST à vista local (data/research/cotahist_vista_v11_20261004/anos), só os BDI
  com decisão "allow" na política v1 do round5 (02, 05, 06, 07, 08), que é a política das 277 e também a das 32;
- EXCLUSÃO obrigatória: o SMLE3 atribuído na aba à Smiles Fidelidade (BR_CVM_024252) é papel de outro emissor, a Smiles
  S.A. (CVM 023140, CNPJ 15.912.764/0001-20, registro cancelado em 01/07/2017 por incorporação), que negociou o SMLE3 de
  29/04/2013 a 20/10/2017; a Smiles Fidelidade (CVM 024252, CNPJ 05.730.375/0001-20) só tem registro desde 10/10/2017 e
  negocia como SMLS3 a partir de 23/10/2017 (cadastro da CVM em
  data/audits/revisao_v11_20261004/evidencias/E11_universo_cadastro_hbts/fontes/cad_cia_aberta_20261004.csv). As linhas
  do SMLE3 dessa companhia saem dos candidatos (descartados_v11.csv) e a linhagem SMLE3 -> SMLS3, que propose_successors
  proporia, NÃO entra (sucessores_propostos_v11.csv, aceita = nao);
- sucessões aceitas como 'planilha_sucessao' (mesma regra das 277 e das 58): conferidas como exatamente LVTC3 -> WDCN3
  (Livetech/WDC Networks) e MEGA3 -> SRNA3 (Omega/Serena), com a evidência documental já guardada na revisão v11 (E11);
- fim em 2026 de candidatos de fim aberto (fins_em_2026_v11.csv, calculado sobre as sucessões da aba): TRAD3 (TC S.A.)
  tem o último pregão em 06/07/2026 e passa a ECOM3 (Economatica S.A., mesmo emissor e classe, outro ISIN) em 07/07/2026
  (fato relevante de 29/06/2026 na E11);
- renomeações pelo Yahoo (passo renomeacoes, regra da v6/v9: só a busca pelo ISIN é aceita): a busca pelo ISIN antigo do
  TRAD3 devolveu ECOM3.SA. Pela regra das 277, que aceitou do mesmo modo ODPV3 -> SAUD3 (troca de 05/2026, posterior à aba,
  método yahoo_isin, new_isin vazio), a linhagem TRAD3 -> ECOM3 é aplicada na segunda execução do passo base, que lê
  renomeacoes_propostas_v11.csv. É uma decisão reversível de uma linha: basta marcar validated = nao no arquivo de
  propostas e refazer base/pedido/séries/final;
- final: fonte de preço pela regra da v8 (Yahoo quando o símbolo .SA tem barras na coleta consolidada; senão <ticker>.B3).

Ordem de execução: base -> gerar_pedido/extract/consolidar (Yahoo) -> renomeacoes -> base (de novo, aplica as renomeações
aceitas) -> gerar_pedido com candidatos_novas_base.csv (pedido complementar) /extract/consolidar com os dois snapshots ->
coletar_eventos (eventos_b3_v11) -> construir (serie_b3_v11) -> final.
"""
import json
import math
import sys
from datetime import date
from pathlib import Path

import pandas as pd
import polars as pl

from marketdata.services.instrument_candidates import apply_lineages, attach_ids, normalize_candidates, propose_successors
from marketdata.utils.files import compute_file_sha256

ROOT = Path.cwd()
O = Path(__file__).resolve().parent
SHEET = ROOT / "Base_Referencia_B3_CVM_2011_2025_revisada.xlsx"
ROUND15 = ROOT / "data/research/round15"
VISTA = ROOT / "data/research/cotahist_vista_v11_20261004"
POLICY_V1 = ROOT / "data/research/round5/research_policy_v1.json"
E11 = ROOT / "data/audits/revisao_v11_20261004/evidencias/E11_universo_cadastro_hbts"
V9 = ROOT / "data/audits/formacao_v9_20261003/candidatos"
YAHOO = ROOT / "data/research/precos_yahoo_v11_20261004/precos.parquet"
SERIES = ROOT / "data/research/serie_b3_v11_20261004/series_b3.parquet"
NEW_REASONS = ["recovered_round15_dfp_count", "recovered_round15_harvest_2025"]
COVERAGE_START, COVERAGE_END = date(2011, 1, 3), date(2025, 12, 30)
DATA_CUTOFF = date(2026, 10, 1)
CADASTRO = E11 / "fontes/cad_cia_aberta_20261004.csv"
EXCLUDED = {("BR_CVM_024252", "SMLE3"): (
    "ticker_de_outro_emissor",
    "SMLE3 (ISIN BRSMLEACNOR1) foi negociado de 29/04/2013 a 20/10/2017 pela Smiles S.A. (CVM 023140, CNPJ 15.912.764/0001-20, "
    "registro de 25/04/2013 cancelado em 01/07/2017 por incorporação), não pela Smiles Fidelidade (CVM 024252, CNPJ "
    "05.730.375/0001-20, registro desde 10/10/2017, SMLS3 desde 23/10/2017). Fonte: cadastro da CVM (cad_cia_aberta_20261004.csv da E11).")}
REJECTED = {("BR_CVM_024252", "SMLE3", "SMLS3"): "liga emissores diferentes (Smiles S.A., CVM 023140 -> Smiles Fidelidade, CVM 024252); SMLE3 excluído dos candidatos"}
EXPECTED_ACCEPTED = {("BR_CVM_025895", "LVTC3", "WDCN3"), ("BR_CVM_026441", "MEGA3", "SRNA3")}
DOCUMENTS = {("LVTC3", "WDCN3"): "fontes/livetech_fr_20250918_ticker_wdcn3.pdf",  # fato relevante de 18/09/2025
             ("MEGA3", "SRNA3"): "fontes/serena_ata_age_20231201_denominacao.pdf",  # ata da AGE de 01/12/2023
             ("TRAD3", "ECOM3"): "fontes/tc_fr_20260629_ticker_ecom3.pdf"}  # fato relevante de 29/06/2026


def allowed_bdi():
    policy = json.loads(POLICY_V1.read_text("utf8"))["price_policy"]
    return policy["markets"], sorted(k for k, v in policy["bdi"].items() if v.get("decision") == "allow")


def ids32():
    sel = pl.read_parquet(ROUND15 / "selecao_v11.parquet")
    ids = sorted(sel.filter(pl.any_horizontal([pl.col("reasons").list.contains(r) for r in NEW_REASONS]))["company_id"].to_list())
    new = sorted(pl.read_parquet(ROUND15 / "universo_v11.parquet").filter(pl.col("new_v11"))["company_id"].to_list())
    if ids != new or len(ids) != 32:
        raise ValueError("as 32 da seleção não coincidem com new_v11 do universo")
    return ids


def sheet32(ids):
    sheet = pl.from_pandas(pd.read_excel(SHEET, sheet_name="Tickers", dtype=str))
    sheet = sheet.with_columns(("BR_CVM_" + pl.col("codigo_cvm").str.zfill(6)).alias("company_id"),
                               pl.col("ticker").str.strip_chars().str.to_uppercase(), pl.col("isin").str.strip_chars().str.to_uppercase())
    return sheet.filter(pl.col("company_id").is_in(ids))


def vista_quotes(tickers, all_bdi=False):
    """COTAHIST à vista (010) dos tickers, só os BDI da política v1 (salvo all_bdi), com a data como Date."""
    markets, bdi = allowed_bdi()
    q = pl.scan_parquet(VISTA / "anos" / "*.parquet").filter(pl.col("ticker").is_in(sorted(tickers)) & pl.col("market_type_code").is_in(markets))
    if not all_bdi:
        q = q.filter(pl.col("bdi_code").is_in(bdi))
    return q.select("ticker", "isin", pl.col("date").str.to_date(), "bdi_code", "close_per_unit", "short_name", "source_line").collect()


def evidence(pairs, sheet, quotes):
    """Evidência mecânica de cada sucessão proposta (mesma função da v9, com a COTAHIST à vista e a política v1)."""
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
        doc = DOCUMENTS.get((p["old_ticker"], p["new_ticker"]))
        rows.append({**p, "old_last_trade": last_old["date"] if last_old else None, "new_first_trade": start,
                     "sessions_between": index[start] - index[last_old["date"]] if last_old else None,
                     "log_jump": round(jump, 4) if jump is not None else None,
                     "old_trades_after_new_start": old.filter(pl.col("date") >= start).height,
                     "same_cnpj_in_sheet": cnpj.get((p["company_id"], p["old_ticker"])) == cnpj.get((p["company_id"], p["new_ticker"])),
                     "junction_break_expected": jump is not None and abs(jump) > 0.3,
                     "old_name_cotahist": last_old["short_name"].strip() if last_old else None, "new_name_cotahist": first_new["short_name"].strip(),
                     "document": (E11 / doc).relative_to(ROOT).as_posix() if doc else None,
                     "document_sha256": compute_file_sha256(E11 / doc) if doc else None})
    return pl.DataFrame(rows, infer_schema_length=None)


def outside_windows(sheet, quotes):
    """Pregões da COTAHIST (BDI v1) dentro da cobertura 2011-2025 que caem fora de todas as janelas da aba do mesmo ticker
    e companhia, ou com ISIN diferente do da aba. Esperado: nenhum."""
    windows = sheet.select("company_id", "ticker", pl.col("isin").alias("sheet_isin"), pl.col("primeiro_pregao").str.slice(0, 10).str.to_date().alias("w_start"),
                           pl.col("ultimo_pregao").str.slice(0, 10).str.to_date().alias("w_end"))
    q = quotes.filter(pl.col("date").is_between(COVERAGE_START, COVERAGE_END)).join(windows, on="ticker", how="inner")
    inside = q.filter(pl.col("date").is_between(pl.col("w_start"), pl.col("w_end")) & (pl.col("isin") == pl.col("sheet_isin")))
    return (q.select("company_id", "ticker", "isin", "date", "bdi_code", "close_per_unit").unique()
            .join(inside.select("company_id", "ticker", "isin", "date").unique(), on=["company_id", "ticker", "isin", "date"], how="anti").sort("ticker", "date"))


def ends_2026(candidates):
    """Candidatos de fim aberto cujo último pregão (qualquer BDI) é anterior ao corte de 01/10/2026, com o papel que aparece
    no pregão seguinte com o mesmo nome de pregão (troca de código posterior à aba)."""
    open_ = candidates.filter(pl.col("valid_to").is_null())
    q = vista_quotes(open_["ticker"].to_list(), all_bdi=True)
    last = q.group_by("ticker").agg(pl.col("date").max().alias("last_session"), pl.col("short_name").sort_by("date").last().str.strip_chars().alias("last_name"))
    ended = open_.join(last, on="ticker", how="left").filter(pl.col("last_session") < DATA_CUTOFF)
    rows = []
    for r in ended.iter_rows(named=True):
        nxt = (pl.scan_parquet(VISTA / "anos" / "COTAHIST_VISTA_2026.parquet").filter(pl.col("short_name").str.strip_chars() == r["last_name"])
               .filter(pl.col("date").str.to_date() > r["last_session"]).filter(pl.col("ticker").str.slice(4).is_in(["3", "4", "11"]))
               .group_by("ticker", "isin").agg(pl.col("date").min().alias("first_session"), pl.col("date").max().alias("last_session_new")).collect())
        follow = nxt.sort("first_session").row(0, named=True) if nxt.height else {}
        doc = DOCUMENTS.get((r["ticker"], follow.get("ticker")))
        rows.append({"company_id": r["company_id"], "ticker": r["ticker"], "isin": r["isin"], "last_session": r["last_session"], "last_name_cotahist": r["last_name"],
                     "next_ticker_same_name": follow.get("ticker"), "next_isin": follow.get("isin"), "next_first_session": follow.get("first_session"),
                     "next_last_session": follow.get("last_session_new"),
                     "document": (E11 / doc).relative_to(ROOT).as_posix() if doc else None, "document_sha256": compute_file_sha256(E11 / doc) if doc else None,
                     "decision": "registrado; sem linhagem (troca posterior à aba 2011-2025, fora da regra das sucessões da aba)"})
    schema = {"company_id": pl.String, "ticker": pl.String, "isin": pl.String, "last_session": pl.Date, "last_name_cotahist": pl.String,
              "next_ticker_same_name": pl.String, "next_isin": pl.String, "next_first_session": pl.String, "next_last_session": pl.String,
              "document": pl.String, "document_sha256": pl.String, "decision": pl.String}
    return pl.DataFrame(rows, schema=schema)


def base():
    ids = ids32()
    sheet = sheet32(ids)
    candidates_all, discarded = normalize_candidates(sheet, set(ids))
    candidates_all.write_csv(O / "candidatos_brutos_v11.csv")
    quotes = vista_quotes(sheet["ticker"].unique().to_list())
    outside = outside_windows(sheet, quotes)
    outside.write_csv(O / "fora_das_janelas_v11.csv")
    if outside.height:
        raise ValueError(f"{outside.height} pregões da COTAHIST fora das janelas da aba: ver fora_das_janelas_v11.csv")
    # Successions proposed on all rows (SMLE3 included), so the rejected pair stays on record.
    pairs = propose_successors(candidates_all)
    ev = evidence(pairs, sheet, quotes)
    key = pl.concat_list("company_id", "old_ticker", "new_ticker").list.join("|")
    rejected = {"|".join(k): v for k, v in REJECTED.items()}
    ev = ev.with_columns(pl.when(key.is_in(list(rejected))).then(pl.lit("nao")).otherwise(pl.lit("sim")).alias("aceita"),
                         key.replace_strict(rejected, default="planilha_sucessao: mesma companhia e classe na aba, até 10 dias corridos").alias("motivo"))
    ev.write_csv(O / "sucessores_propostos_v11.csv")
    accepted = {tuple(r) for r in ev.filter(pl.col("aceita") == "sim").select("company_id", "old_ticker", "new_ticker").iter_rows()}
    refused = {tuple(r) for r in ev.filter(pl.col("aceita") == "nao").select("company_id", "old_ticker", "new_ticker").iter_rows()}
    if accepted != EXPECTED_ACCEPTED or refused != set(REJECTED):
        raise ValueError(f"sucessões diferentes das esperadas: aceitas {sorted(accepted)}, recusadas {sorted(refused)}")
    # Exclusion of the SMLE3 rows attributed to Smiles Fidelidade.
    excl_keys = pl.DataFrame([{"company_id": c, "ticker": t, "discard_reason": r, "note": n} for (c, t), (r, n) in EXCLUDED.items()])
    excluded = candidates_all.join(excl_keys, on=["company_id", "ticker"], how="inner")
    if excluded.height != len(EXCLUDED):
        raise ValueError("linha a excluir não encontrada")
    candidates = candidates_all.join(excl_keys.select("company_id", "ticker"), on=["company_id", "ticker"], how="anti")
    discarded_out = pl.concat([discarded.with_columns(pl.lit(None, pl.String).alias("note"), pl.col("valid_from").cast(pl.Date), pl.col("last_session").cast(pl.Date)),
                               excluded.select("company_id", "ticker", "isin", "share_class", "valid_from", pl.col("valid_to").alias("last_session"), "issuer_name",
                                               "discard_reason", "note")], how="diagonal_relaxed")
    discarded_out.write_csv(O / "descartados_v11.csv")
    validated = ev.filter(pl.col("aceita") == "sim").select(
        "company_id", "old_ticker", "new_ticker", "new_isin", (pl.col("new_ticker") + ".SA").alias("provider_symbol"),
        pl.when(pl.col("new_open")).then(pl.lit("sim")).otherwise(pl.lit("nao")).alias("still_listed"),
        pl.lit("planilha_sucessao").alias("method"), pl.lit("sim").alias("validated"),
        pl.format("{} sessões entre os negócios; ln do salto {}; mesmo CNPJ na aba: {}; documento: {}", "sessions_between", "log_jump",
                  "same_cnpj_in_sheet", "document").alias("note"))
    # The end of open candidates in 2026 is recorded on the sheet lineages only (before any Yahoo rename).
    ended = ends_2026(attach_ids(apply_lineages(candidates, validated)))
    # Yahoo renames accepted by ISIN in the 'renomeacoes' step (second run of 'base'), as in the 277 (v6: ODPV3 -> SAUD3, May 2026,
    # method yahoo_isin, new_isin empty so the candidate keeps the old ISIN, still listed).
    proposals_path = O / "renomeacoes_propostas_v11.csv"
    yahoo_renames = pl.DataFrame(schema={c: pl.String for c in validated.columns})
    if proposals_path.exists():
        proposals = pl.read_csv(proposals_path, infer_schema_length=0).filter(pl.col("validated") == "sim")
        docs = {r["ticker"]: r for r in ended.iter_rows(named=True)}
        yahoo_renames = proposals.select(
            "company_id", "old_ticker", "new_ticker", pl.lit(None, pl.String).alias("new_isin"), pl.col("candidate_symbol").alias("provider_symbol"),
            pl.lit("sim").alias("still_listed"), pl.lit("yahoo_isin").alias("method"), pl.lit("sim").alias("validated"),
            pl.col("old_ticker").map_elements(lambda t: "mesmo ISIN no Yahoo (busca pelo ISIN antigo); regra das 277 (v6: ODPV3 -> SAUD3, 05/2026); "
                                              + (f"último pregão do antigo {docs[t]['last_session']}, primeiro do novo {docs[t]['next_first_session']} "
                                                 f"({docs[t]['next_isin']}); documento: {docs[t]['document']} (sha256 {docs[t]['document_sha256']})" if t in docs else ""),
                                              return_dtype=pl.String).alias("note"))
        ended = ended.with_columns(pl.when(pl.col("ticker").is_in(yahoo_renames["old_ticker"].to_list()))
                                   .then(pl.lit("registrado; linhagem yahoo_isin aplicada no passo renomeacoes (regra das 277, como ODPV3 -> SAUD3)"))
                                   .otherwise(pl.col("decision")).alias("decision"))
    validated = pl.concat([validated, yahoo_renames], how="vertical")
    validated.write_csv(O / "renomeacoes_validadas_v11.csv")
    merged = attach_ids(apply_lineages(candidates, validated)).sort(["company_id", "ticker", "valid_from"])
    v9 = pl.read_csv(V9 / "candidatos.csv", infer_schema_length=0)
    for column in ["company_id", "ticker", "provider_symbol", "instrument_id"]:
        if set(merged[column].to_list()) & set(v9[column].to_list()):
            raise ValueError(f"{column} das 32 já existe nos candidatos da v9")
    if merged.select("company_id", "ticker", "valid_from").is_duplicated().any():
        raise ValueError("intervalo de candidato repetido")
    merged.write_csv(O / "candidatos_novas_base.csv")
    ended.write_csv(O / "fins_em_2026_v11.csv")
    summary = {"companhias": merged["company_id"].n_unique(), "candidatos": merged.height, "linhas_da_aba": sheet.height, "brutos": candidates_all.height,
               "descartados_normalize": discarded.select("company_id", "ticker", "isin", "discard_reason").to_dicts(),
               "excluidos": excluded.select("company_id", "ticker", "isin", "discard_reason", "note").to_dicts(),
               "sucessoes_propostas": ev.height,
               "sucessoes": ev.select("company_id", "old_ticker", "new_ticker", "sessions_between", "log_jump", "same_cnpj_in_sheet", "aceita", "motivo",
                                      "document").to_dicts(),
               "renomeacoes_yahoo_isin_aplicadas": yahoo_renames.select("company_id", "old_ticker", "new_ticker", "provider_symbol").to_dicts(),
               "linhagens": int(merged["predecessor_ticker"].is_not_null().sum()), "fim_aberto": int(merged["valid_to"].is_null().sum()),
               "censurados_a_esquerda": int(merged["left_censored"].sum()),
               "por_classe": merged.group_by("share_class").len().sort("share_class").to_dicts(),
               "companhias_sem_candidato": sorted(set(ids) - set(merged["company_id"].to_list())),
               "pregoes_fora_das_janelas_da_aba_2011_2025": outside.height,
               "politica_bdi_v1": allowed_bdi()[1],
               "fins_em_2026": ended.select("ticker", "last_session", "next_ticker_same_name", "next_first_session", "decision").to_dicts(),
               "inputs": {str(p.relative_to(ROOT)): compute_file_sha256(p) for p in
                          [SHEET, ROUND15 / "selecao_v11.parquet", ROUND15 / "universo_v11.parquet", POLICY_V1, VISTA / "manifest.json", CADASTRO,
                           V9 / "candidatos.csv", ROOT / "marketdata/services/instrument_candidates.py"] + ([proposals_path] if proposals_path.exists() else [])},
               "cotahist_vista_files": {p.name: compute_file_sha256(p) for p in sorted((VISTA / "anos").glob("*.parquet"))},
               "code_sha256": compute_file_sha256(Path(__file__)),
               "outputs": {p: compute_file_sha256(O / p) for p in ["candidatos_brutos_v11.csv", "descartados_v11.csv", "sucessores_propostos_v11.csv",
                                                                   "renomeacoes_validadas_v11.csv", "fora_das_janelas_v11.csv", "fins_em_2026_v11.csv",
                                                                   "candidatos_novas_base.csv"]}}
    (O / "resumo_base.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2, default=str), encoding="utf8")
    print(json.dumps({k: v for k, v in summary.items() if k not in ("inputs", "cotahist_vista_files", "outputs")}, ensure_ascii=False, indent=1, default=str))


def yahoo_search(query):
    """The v6 search (formacao_v6_20261002/candidatos/preparar_candidatos.py), unchanged."""
    import requests
    r = requests.get("https://query2.finance.yahoo.com/v1/finance/search", params={"q": query, "quotesCount": 6, "newsCount": 0},
                     headers={"User-Agent": "Mozilla/5.0"}, timeout=20)
    r.raise_for_status()
    return [(q.get("symbol"), q.get("longname") or q.get("shortname") or "", q.get("exchange")) for q in r.json().get("quotes", [])]


def yahoo_search_retry(query):
    """Same search; on HTTP 429 (rate limit) waits and retries (each attempt is logged)."""
    import time
    import requests
    for attempt in range(6):
        try:
            return yahoo_search(query)
        except requests.HTTPError as error:
            if error.response is None or error.response.status_code != 429 or attempt == 5:
                raise
            wait = 30 * (attempt + 1)
            print(f"  limite de taxa (429) em '{query}': nova tentativa em {wait} s", flush=True)
            time.sleep(wait)


def renames():
    """v6 rule (as in v9): candidates traded in 2025 without a Yahoo series are searched on Yahoo by ISIN, then by name; only
    ISIN matches on a B3 share symbol are accepted; name matches are recorded for the researcher."""
    import time
    applied = pl.read_csv(O / "renomeacoes_validadas_v11.csv", infer_schema_length=0)
    if applied.filter(pl.col("method") == "yahoo_isin").height:
        raise SystemExit("renomeações do Yahoo já aplicadas nos candidatos de base; para refazer a busca, apague renomeacoes_propostas_v11.csv "
                         "e rode o passo base de novo antes (a busca parte dos candidatos sem as renomeações do Yahoo)")
    candidates = pl.read_csv(O / "candidatos_novas_base.csv", try_parse_dates=True)
    sources = pl.read_csv(YAHOO.parent / "fontes.csv", infer_schema_length=0)
    observed = set(sources.filter(pl.col("status") == "observed")["provider_symbol"].to_list())
    missing = candidates.filter(~pl.col("provider_symbol").is_in(sorted(observed)) & (pl.col("valid_to").is_null() | (pl.col("valid_to") >= pl.date(2025, 1, 1))))
    rows = []
    for c in missing.sort("company_id", "ticker").iter_rows(named=True):
        hits = [("isin", *h) for h in yahoo_search_retry(c["isin"])]
        if not any(h[3] == "SAO" for h in hits):
            hits += [("nome", *h) for h in yahoo_search_retry(c["issuer_name"] or c["ticker"])]
        time.sleep(0.4)
        sao = [h for h in hits if h[3] == "SAO"]
        for method, symbol, name, exchange in sao or [(None, None, None, None)]:
            plain = symbol or ""
            suggested = method == "isin" and plain.endswith(".SA") and not plain.endswith(("32.SA", "33.SA", "34.SA", "35.SA", "F.SA"))
            rows.append({"company_id": c["company_id"], "old_ticker": c["ticker"], "old_isin": c["isin"], "share_class": c["share_class"],
                         "issuer_name": c["issuer_name"], "last_b3_session": str(c["valid_to"]) if c["valid_to"] else "listado em 2025-12-30",
                         "method": method, "candidate_symbol": symbol, "candidate_name": name,
                         "new_ticker": plain[:-3] if plain.endswith(".SA") else None, "validated": "sim" if suggested else "nao",
                         "observed_in_yahoo": symbol in observed if symbol else False})
        print(c["ticker"], "->", [(h[0], h[1], h[2][:30]) for h in sao] or "sem candidato", flush=True)
    schema = {"company_id": pl.String, "old_ticker": pl.String, "old_isin": pl.String, "share_class": pl.String, "issuer_name": pl.String,
              "last_b3_session": pl.String, "method": pl.String, "candidate_symbol": pl.String, "candidate_name": pl.String, "new_ticker": pl.String,
              "validated": pl.String, "observed_in_yahoo": pl.Boolean}
    proposals = pl.DataFrame(rows, schema=schema)
    proposals.write_csv(O / "renomeacoes_propostas_v11.csv")
    print(json.dumps({"sem_serie_negociados_2025": missing.height, "sem_serie": missing["ticker"].to_list(), "propostas": proposals.height,
                      "aceitas_por_isin": proposals.filter(pl.col("validated") == "sim").select("old_ticker", "candidate_symbol").to_dicts(),
                      "achados_por_nome": proposals.filter(pl.col("method") == "nome").select("old_ticker", "candidate_symbol", "candidate_name").to_dicts()},
                     ensure_ascii=False, default=str))


SUPPLEMENTARY_COLUMNS = ["provider_symbol", "date", "source_ticker", "isin", "close", "adjusted_close", "volume", "financial_volume", "trades",
                         "cash_per_share", "share_ratio", "events", "ex_marks", "break_reason", "adjustment_segment", "price_source"]


def final():
    """Price source of the 32's candidates by the v8 rule, appended to the v9 files (whose bytes stay first and unchanged)."""
    accepted = pl.read_csv(O / "renomeacoes_propostas_v11.csv", infer_schema_length=0).filter(pl.col("validated") == "sim")
    base_rows = pl.read_csv(O / "candidatos_novas_base.csv", infer_schema_length=0)
    for r in accepted.iter_rows(named=True):
        hit = base_rows.filter((pl.col("company_id") == r["company_id"]) & (pl.col("ticker") == r["new_ticker"])
                               & pl.col("predecessor_ticker").fill_null("").str.split(">").list.contains(r["old_ticker"]))
        if hit.height != 1:
            raise ValueError(f"renomeação aceita pelo Yahoo ({r['old_ticker']} -> {r['new_ticker']}) ausente dos candidatos de base: rodar o passo base de novo")
    v9_path = V9 / "candidatos.csv"
    v9 = pl.read_csv(v9_path, infer_schema_length=0)
    yahoo_prices = pl.read_parquet(YAHOO)
    yahoo = set(yahoo_prices["provider_symbol"].unique().to_list())
    series = pl.read_parquet(SERIES)
    b3 = set(series["provider_symbol"].unique().to_list())
    b3_symbol = pl.col("ticker") + ".B3"
    use_b3 = ~pl.col("provider_symbol").is_in(sorted(yahoo)) & b3_symbol.is_in(sorted(b3))
    new = base_rows.with_columns(
        pl.when(use_b3).then(pl.lit("b3_cotahist_total_return")).when(pl.col("provider_symbol").is_in(sorted(yahoo)))
        .then(pl.lit("yahoo_chart_adjusted_close")).alias("price_source"),
        pl.when(use_b3).then(b3_symbol).otherwise(pl.col("provider_symbol")).alias("provider_symbol")).select(v9.columns)
    for column in ["instrument_id", "provider_symbol", "company_id"]:
        if set(new[column].to_list()) & set(v9[column].to_list()):
            raise ValueError(f"{column} repetido entre a v9 e as 32")
    v9_bytes = v9_path.read_bytes()
    target = O / "candidatos_v11.csv"
    tail = new.write_csv(include_header=False)
    target.write_bytes(v9_bytes + (b"" if v9_bytes.endswith(b"\n") else b"\n") + tail.encode("utf8"))
    if compute_file_sha256(target) == compute_file_sha256(v9_path) or target.read_bytes()[:len(v9_bytes)] != v9_bytes:
        raise ValueError("candidatos da v9 alterados")
    from marketdata.services.formation_panel import load_candidates
    loaded = load_candidates(target)
    if loaded.height != v9.height + new.height or loaded["company_id"].n_unique() != v9["company_id"].n_unique() + new["company_id"].n_unique():
        raise ValueError("load_candidates não leu todas as linhas")
    supplementary_v9 = pl.read_parquet(V9 / "series_b3_sem_yahoo.parquet")
    used = sorted(new.filter(pl.col("price_source") == "b3_cotahist_total_return")["provider_symbol"].unique().to_list())
    added = series.filter(pl.col("provider_symbol").is_in(used)).select(SUPPLEMENTARY_COLUMNS).cast(supplementary_v9.schema)
    if set(added["provider_symbol"].to_list()) & (set(supplementary_v9["provider_symbol"].to_list()) | yahoo):
        raise ValueError("símbolo suplementar repetido ou também no Yahoo")
    supplementary = pl.concat([supplementary_v9, added], how="vertical")
    if not supplementary.head(supplementary_v9.height).equals(supplementary_v9):
        raise ValueError("séries suplementares da v9 alteradas")
    supplementary.write_parquet(O / "series_b3_sem_yahoo_v11.parquet", compression="zstd")
    reread = pl.read_parquet(O / "series_b3_sem_yahoo_v11.parquet")
    if not (reread.head(supplementary_v9.height).equals(supplementary_v9) and reread.tail(added.height).equals(added)):
        raise ValueError("releitura das séries suplementares diferente")
    sem = new.filter(pl.col("price_source").is_null())
    first = yahoo_prices.filter(pl.col("volume") > 0).group_by("provider_symbol").agg(pl.col("date").min().alias("yahoo_primeira_barra"))
    late = (new.filter(pl.col("price_source") == "yahoo_chart_adjusted_close").join(first, on="provider_symbol", how="left")
            .with_columns(pl.col("valid_from").str.to_date()).filter(pl.col("yahoo_primeira_barra") > pl.col("valid_from") + pl.duration(days=30)))
    by_company = new.group_by("company_id").agg(pl.col("price_source").drop_nulls().unique().sort().alias("fontes"))
    summary = {"candidatos_v9": v9.height, "companhias_v9": v9["company_id"].n_unique(), "candidatos_novas": new.height,
               "companhias_novas": new["company_id"].n_unique(), "candidatos_v11": loaded.height, "companhias_v11": loaded["company_id"].n_unique(),
               "novas_por_fonte": new.group_by("price_source").len().sort("price_source").to_dicts(),
               "companhias_com_yahoo": by_company.filter(pl.col("fontes").list.contains("yahoo_chart_adjusted_close")).height,
               "companhias_com_serie_b3": by_company.filter(pl.col("fontes").list.contains("b3_cotahist_total_return")).height,
               "companhias_so_yahoo": by_company.filter(pl.col("fontes") == ["yahoo_chart_adjusted_close"]).height,
               "companhias_so_b3": by_company.filter(pl.col("fontes") == ["b3_cotahist_total_return"]).height,
               "companhias_sem_nenhuma_serie": by_company.filter(pl.col("fontes").list.len() == 0)["company_id"].to_list(),
               "simbolos_b3": len(used), "simbolos_b3_lista": used, "barras_b3_novas": added.height,
               "quebras_b3_novas": added.filter(pl.col("break_reason").is_not_null()).group_by("break_reason").len().sort("break_reason").to_dicts(),
               "sem_nenhuma_serie": sem.select("company_id", "ticker").to_dicts(),
               "yahoo_comeca_mais_de_30_dias_depois_da_validade": late.select("company_id", "ticker", "valid_from", "yahoo_primeira_barra").to_dicts(),
               "inputs": {str(p.relative_to(ROOT)): compute_file_sha256(p) for p in
                          [v9_path, V9 / "series_b3_sem_yahoo.parquet", O / "candidatos_novas_base.csv", O / "renomeacoes_propostas_v11.csv", YAHOO, SERIES]},
               "code_sha256": compute_file_sha256(Path(__file__)),
               "outputs": {p.name: compute_file_sha256(p) for p in [target, O / "series_b3_sem_yahoo_v11.parquet"]}}
    (O / "resumo.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2, default=str), encoding="utf8")
    print(json.dumps({k: v for k, v in summary.items() if k not in ("inputs", "outputs")}, ensure_ascii=False, indent=1, default=str))


if __name__ == "__main__":
    {"base": base, "renomeacoes": renames, "final": final}[sys.argv[1]]()
