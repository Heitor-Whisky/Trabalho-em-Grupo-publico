"""Candidatos de instrumento das 59 companhias novas da v12 (fase 3), pela regra das 277 (cópia adaptada do script da v11).

Executar da raiz (com PYTHONUTF8=1), na ordem:
  python data/audits/formacao_v12_20261017/candidatos/preparar_candidatos_v12.py base
      -> candidatos das 56 da aba excluídas só pelos 5 anos, pelas janelas da aba Tickers: candidatos_brutos_v12.csv,
         descartados_v12.csv, sucessores_propostos_v12.csv (evidência mecânica e decisão de cada par), renomeacoes_validadas_v12.csv,
         fora_das_janelas_v12.csv, fins_em_2026_v12.csv, candidatos_novas_base.csv (sem fonte de preço) e resumo_base.json.
  coleta do Yahoo (data/research/precos_yahoo_v12_20261017) com candidatos_novas_base.csv e candidatos_d1.csv;
  python .../preparar_candidatos_v12.py renomeacoes   (única etapa com rede deste script: busca do Yahoo por ISIN e por nome)
  python .../preparar_candidatos_v12.py base           (de novo, aplica as renomeações aceitas)
  eventos B3 e séries de retorno total (data/research/eventos_b3_v12_20261017, serie_b3_v12_20261017);
  python .../preparar_candidatos_v12.py final
      -> candidatos_v12.csv: os candidatos da formação v11.2, com as sucessoras do D1 cortadas no início do próprio ISIN
         (ABEV3 desde 11/11/2013, sem o AMBV4 e sem a cadeia AMBV3; MEAL3 desde 31/03/2015, sem a cadeia IMCH3), mais os das
         56 e os das 3 antecessoras do D1 (janelas por ISIN de data/research/round17/janelas_ticker_v12.csv);
         series_b3_formacao_v12.parquet (as da formação v11.2 intactas, mais as novas usadas), cortes_d1_v12.csv e resumo.json.

Diferenças em relação à v11:
- companhias: as 56 de data/research/round17/selecao_v12.parquet com o motivo new_v12_no_five_year_rule (a aba Tickers só tem
  estas; as 3 antecessoras do D1, motivo new_v12_d1_predecessor_issuer, não estão na aba e vêm das janelas por ISIN);
- conferência de colunas e o passo final sobre os candidatos e as séries suplementares da formação v11.2, e não da v9;
- sucessões: aceitas pela mesma regra (planilha_sucessao), conferidas contra a lista EXPECTED_ACCEPTED, fixada depois da
  primeira passagem com a evidência de cada par (sucessores_propostos_v12.csv);
- sem exclusões nem documentos próprios da v11 (SMLE3, LVTC3, MEGA3, TRAD3);
- pregões fora das janelas da aba: só são erro no lote padrão (BDI 02). Na v12 há 778 em regime especial (BDI 05 e 08) depois do fim
  da janela (Docas de Imbituba 2016, Carlos Renaux 2011-2013, Metalúrgica Duque 2014), registrados em fora_das_janelas_v12.csv.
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
ROUND17 = ROOT / "data/research/round17"
VISTA = ROOT / "data/research/cotahist_vista_v11_20261004"
POLICY_V1 = ROOT / "data/research/round5/research_policy_v1.json"
E11 = ROOT / "data/audits/revisao_v11_20261004/evidencias/E11_universo_cadastro_hbts"
F112 = ROOT / "data/audits/formacao_v11_2_20261005"
YAHOO = ROOT / "data/research/precos_yahoo_v12_20261017/precos.parquet"
SERIES = ROOT / "data/research/serie_b3_v12_20261017/series_b3.parquet"
NEW_REASONS = ["new_v12_no_five_year_rule"]
D1_REASON = "new_v12_d1_predecessor_issuer"
WINDOWS = ROUND17 / "janelas_ticker_v12.csv"
COVERAGE_START, COVERAGE_END = date(2011, 1, 3), date(2025, 12, 30)
DATA_CUTOFF = date(2026, 10, 1)
CADASTRO = E11 / "fontes/cad_cia_aberta_20261004.csv"
EXCLUDED = {}
REJECTED = {}
# fixada depois da primeira passagem do passo base (sucessores_propostos_v12.csv, 17/10/2026): uma só, da Brisanet Participações
# (1 pregão entre os negócios, salto zero, mesmo CNPJ na aba); o BRST3 fica com ela, como decidido no D1
EXPECTED_ACCEPTED = {("BR_CVM_026085", "BRIT3", "BRST3")}
DOCUMENTS = {}


def allowed_bdi():
    policy = json.loads(POLICY_V1.read_text("utf8"))["price_policy"]
    return policy["markets"], sorted(k for k, v in policy["bdi"].items() if v.get("decision") == "allow")


def ids32():
    """The 56 new companies of the v12 that are on the reference sheet (the D1 predecessors are not)."""
    sel = pl.read_parquet(ROUND17 / "selecao_v12.parquet")
    ids = sorted(sel.filter(pl.any_horizontal([pl.col("reasons").list.contains(r) for r in NEW_REASONS]))["company_id"].to_list())
    new = sorted(pl.read_parquet(ROUND17 / "universo_v12.parquet").filter(pl.col("new_v12") & (pl.col("review_class") == "sem_requisito_5_anos"))["company_id"].to_list())
    if ids != new or len(ids) != 56:
        raise ValueError("as 56 da seleção não coincidem com new_v12 do universo")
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
    candidates_all.write_csv(O / "candidatos_brutos_v12.csv")
    quotes = vista_quotes(sheet["ticker"].unique().to_list())
    outside = outside_windows(sheet, quotes)
    outside.write_csv(O / "fora_das_janelas_v12.csv")
    # v12: as janelas da aba terminam no fim do lote padrão; pregões depois disso só em regime especial (BDI 05 e 08, como recuperação
    # judicial) ficam registrados e não viram candidato. Pregão no lote padrão (BDI 02) fora das janelas continua sendo erro.
    if outside.filter(pl.col("bdi_code") == "02").height:
        raise ValueError(f"pregões no lote padrão fora das janelas da aba: ver fora_das_janelas_v12.csv")
    # Successions proposed on all rows (SMLE3 included), so the rejected pair stays on record.
    pairs = propose_successors(candidates_all)
    ev = evidence(pairs, sheet, quotes)
    key = pl.concat_list("company_id", "old_ticker", "new_ticker").list.join("|")
    rejected = {"|".join(k): v for k, v in REJECTED.items()}
    ev = ev.with_columns(pl.when(key.is_in(list(rejected))).then(pl.lit("nao")).otherwise(pl.lit("sim")).alias("aceita"),
                         key.replace_strict(rejected, default="planilha_sucessao: mesma companhia e classe na aba, até 10 dias corridos").alias("motivo"))
    ev.write_csv(O / "sucessores_propostos_v12.csv")
    accepted = {tuple(r) for r in ev.filter(pl.col("aceita") == "sim").select("company_id", "old_ticker", "new_ticker").iter_rows()}
    refused = {tuple(r) for r in ev.filter(pl.col("aceita") == "nao").select("company_id", "old_ticker", "new_ticker").iter_rows()}
    if EXPECTED_ACCEPTED is None:
        print("sucessões aceitas pela regra (fixar em EXPECTED_ACCEPTED depois de revisar sucessores_propostos_v12.csv):", sorted(accepted))
    elif accepted != EXPECTED_ACCEPTED or refused != set(REJECTED):
        raise ValueError(f"sucessões diferentes das esperadas: aceitas {sorted(accepted)}, recusadas {sorted(refused)}")
    # Exclusion of the SMLE3 rows attributed to Smiles Fidelidade.
    excl_keys = pl.DataFrame([{"company_id": c, "ticker": t, "discard_reason": r, "note": n} for (c, t), (r, n) in EXCLUDED.items()])
    excluded = candidates_all.join(excl_keys, on=["company_id", "ticker"], how="inner") if EXCLUDED else candidates_all.head(0).with_columns(
        pl.lit(None, pl.String).alias("discard_reason"), pl.lit(None, pl.String).alias("note"))
    if excluded.height != len(EXCLUDED):
        raise ValueError("linha a excluir não encontrada")
    candidates = candidates_all.join(excl_keys.select("company_id", "ticker"), on=["company_id", "ticker"], how="anti") if EXCLUDED else candidates_all
    discarded_out = pl.concat([discarded.with_columns(pl.lit(None, pl.String).alias("note"), pl.col("valid_from").cast(pl.Date), pl.col("last_session").cast(pl.Date)),
                               excluded.select("company_id", "ticker", "isin", "share_class", "valid_from", pl.col("valid_to").alias("last_session"), "issuer_name",
                                               "discard_reason", "note")], how="diagonal_relaxed")
    discarded_out.write_csv(O / "descartados_v12.csv")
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
    proposals_path = O / "renomeacoes_propostas_v12.csv"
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
    validated.write_csv(O / "renomeacoes_validadas_v12.csv")
    merged = attach_ids(apply_lineages(candidates, validated)).sort(["company_id", "ticker", "valid_from"])
    v9 = pl.read_csv(F112 / "candidatos_formacao_v11_2.csv", infer_schema_length=0)
    for column in ["company_id", "ticker", "provider_symbol", "instrument_id"]:
        if set(merged[column].to_list()) & set(v9[column].to_list()):
            raise ValueError(f"{column} das novas já existe nos candidatos da formação v11.2")
    if merged.select("company_id", "ticker", "valid_from").is_duplicated().any():
        raise ValueError("intervalo de candidato repetido")
    merged.write_csv(O / "candidatos_novas_base.csv")
    ended.write_csv(O / "fins_em_2026_v12.csv")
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
                          [SHEET, ROUND17 / "selecao_v12.parquet", ROUND17 / "universo_v12.parquet", POLICY_V1, VISTA / "manifest.json",
                           F112 / "candidatos_formacao_v11_2.csv", ROOT / "marketdata/services/instrument_candidates.py"] + ([proposals_path] if proposals_path.exists() else [])},
               "cotahist_vista_files": {p.name: compute_file_sha256(p) for p in sorted((VISTA / "anos").glob("*.parquet"))},
               "code_sha256": compute_file_sha256(Path(__file__)),
               "outputs": {p: compute_file_sha256(O / p) for p in ["candidatos_brutos_v12.csv", "descartados_v12.csv", "sucessores_propostos_v12.csv",
                                                                   "renomeacoes_validadas_v12.csv", "fora_das_janelas_v12.csv", "fins_em_2026_v12.csv",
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
    applied = pl.read_csv(O / "renomeacoes_validadas_v12.csv", infer_schema_length=0)
    if applied.filter(pl.col("method") == "yahoo_isin").height:
        raise SystemExit("renomeações do Yahoo já aplicadas nos candidatos de base; para refazer a busca, apague renomeacoes_propostas_v12.csv "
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
    proposals.write_csv(O / "renomeacoes_propostas_v12.csv")
    print(json.dumps({"sem_serie_negociados_2025": missing.height, "sem_serie": missing["ticker"].to_list(), "propostas": proposals.height,
                      "aceitas_por_isin": proposals.filter(pl.col("validated") == "sim").select("old_ticker", "candidate_symbol").to_dicts(),
                      "achados_por_nome": proposals.filter(pl.col("method") == "nome").select("old_ticker", "candidate_symbol", "candidate_name").to_dicts()},
                     ensure_ascii=False, default=str))


SUPPLEMENTARY_COLUMNS = ["provider_symbol", "date", "source_ticker", "isin", "close", "adjusted_close", "volume", "financial_volume", "trades",
                         "cash_per_share", "share_ratio", "events", "ex_marks", "break_reason", "adjustment_segment", "price_source"]


# v12, D1 (decisão do pesquisador de 17/10/2026): cada período de ticker fica com um só emissor, pelo ISIN (janelas_ticker_v12.csv).
D1_PREDECESSORS = ["BR_CVM_018112", "BR_CVM_018350", "BR_CVM_022438"]
# Sucessoras cujos candidatos da v11.2 cobriam o período da antecessora: corte no início do próprio ISIN, sem a cadeia de linhagem.
D1_TRIM = {("BR_CVM_023264", "ABEV3"): "AMBV3", ("BR_CVM_023574", "MEAL3"): "IMCH3"}
D1_DROP = {("BR_CVM_023264", "AMBV4")}  # o AMBV4 é da Ambev antiga (018112) até 08/11/2013
PREVIOUS_SERIES = ROOT / "data/research/serie_b3_20261002/series_b3.parquet"  # AMBV4.B3 e GETI3.B3 (já na formação v11.2)


def d1_rows(windows, quotes, coverage_start):
    """Candidate rows of the D1 predecessors, from their ISIN windows (one listing interval per ticker)."""
    w = windows.filter(pl.col("company_id").is_in(D1_PREDECESSORS)).with_columns(pl.col("valid_from").str.to_date(), pl.col("valid_to").str.to_date())
    if w.filter(pl.col("valid_to").is_null()).height:
        raise ValueError("antecessora do D1 com janela aberta")
    names = quotes.sort("date").group_by("ticker").agg(pl.col("short_name").str.strip_chars().last().alias("issuer_name"))
    rows = w.join(names, on="ticker", how="left").with_columns(
        pl.when(pl.col("isin").str.slice(6, 4) == "ACNO").then(pl.lit("ON")).when(pl.col("isin").str.slice(6, 4) == "ACNP").then(pl.lit("PN")).alias("share_class"),
        (pl.col("valid_from") <= coverage_start).alias("left_censored"), (pl.col("ticker") + ".SA").alias("provider_symbol"),
        pl.lit(None, pl.String).alias("predecessor_ticker"))
    if rows["share_class"].null_count() or rows["issuer_name"].null_count():
        raise ValueError("antecessora do D1 sem classe pelo ISIN ou sem pregão na COTAHIST")
    return attach_ids(rows.select("company_id", "ticker", "isin", "share_class", "valid_from", "valid_to", "left_censored", "provider_symbol",
                                  "predecessor_ticker", "issuer_name"))


def final():
    """v12 candidates: the v11.2 formation candidates with the D1 successors trimmed, plus the new companies' and the D1 predecessors'
    rows with the price source by the v8 rule (Yahoo when the symbol has bars, else <ticker>.B3); B3 series appended to the v11.2 ones."""
    from datetime import date
    accepted = pl.read_csv(O / "renomeacoes_propostas_v12.csv", infer_schema_length=0).filter(pl.col("validated") == "sim")
    base_rows = pl.read_csv(O / "candidatos_novas_base.csv", infer_schema_length=0)
    for r in accepted.iter_rows(named=True):
        hit = base_rows.filter((pl.col("company_id") == r["company_id"]) & (pl.col("ticker") == r["new_ticker"])
                               & pl.col("predecessor_ticker").fill_null("").str.split(">").list.contains(r["old_ticker"]))
        if hit.height != 1:
            raise ValueError(f"renomeação aceita pelo Yahoo ({r['old_ticker']} -> {r['new_ticker']}) ausente dos candidatos de base: rodar o passo base de novo")
    old_path = F112 / "candidatos_formacao_v11_2.csv"
    old = pl.read_csv(old_path, infer_schema_length=0)
    windows = pl.read_csv(WINDOWS, infer_schema_length=0)
    # 1. D1 nas sucessoras: o ABEV3 e o MEAL3 começam no próprio ISIN, sem antecessor; o AMBV4 sai da Ambev S.A.
    window_of = {(r["company_id"], r["ticker"]): r for r in windows.iter_rows(named=True)}
    trimmed = old
    trims = []
    for (company, ticker), predecessor in D1_TRIM.items():
        row = old.filter((pl.col("company_id") == company) & (pl.col("ticker") == ticker))
        w = window_of[(company, ticker)]
        if row.height != 1 or row["predecessor_ticker"][0] != predecessor or row["isin"][0] != w["isin"] or w["valid_to"] is not None:
            raise ValueError(f"candidato da v11.2 do D1 diferente do esperado: {company} {ticker}")
        trims.append({"company_id": company, "ticker": ticker, "valid_from_v11_2": row["valid_from"][0], "valid_from_v12": w["valid_from"],
                      "predecessor_ticker_v11_2": predecessor, "left_censored_v11_2": row["left_censored"][0], "acao": "corte no início do próprio ISIN"})
        trimmed = trimmed.with_columns(
            [pl.when((pl.col("company_id") == company) & (pl.col("ticker") == ticker)).then(v).otherwise(pl.col(c)).alias(c)
             for c, v in [("valid_from", pl.lit(w["valid_from"])), ("predecessor_ticker", pl.lit(None, pl.String)), ("left_censored", pl.lit("false"))]])
    for company, ticker in sorted(D1_DROP):
        row = old.filter((pl.col("company_id") == company) & (pl.col("ticker") == ticker))
        if row.height != 1:
            raise ValueError(f"candidato a retirar ausente: {company} {ticker}")
        trims.append({"company_id": company, "ticker": ticker, "valid_from_v11_2": row["valid_from"][0], "valid_from_v12": None,
                      "predecessor_ticker_v11_2": row["predecessor_ticker"][0], "left_censored_v11_2": row["left_censored"][0],
                      "acao": "retirado: o ticker é da Ambev antiga (BR_CVM_018112) até 08/11/2013"})
        trimmed = trimmed.filter(~((pl.col("company_id") == company) & (pl.col("ticker") == ticker)))
    pl.DataFrame(trims).write_csv(O / "cortes_d1_v12.csv")
    # 2. Linhas novas: as das 56 (passo base) e as das 3 antecessoras do D1 (janelas por ISIN).
    d1 = d1_rows(windows, vista_quotes(windows.filter(pl.col("company_id").is_in(D1_PREDECESSORS))["ticker"].to_list()), date(2011, 1, 3))
    new_rows = pl.concat([base_rows, d1.with_columns(pl.col("valid_from").cast(pl.String), pl.col("valid_to").cast(pl.String),
                                                     pl.col("left_censored").cast(pl.String).str.to_lowercase())], how="vertical_relaxed")
    yahoo_prices = pl.read_parquet(YAHOO)
    yahoo = set(yahoo_prices["provider_symbol"].unique().to_list())
    series = pl.read_parquet(SERIES)
    old_series = pl.read_parquet(F112 / "series_b3_formacao_v11_2.parquet")
    b3 = set(series["provider_symbol"].unique().to_list()) | set(old_series["provider_symbol"].unique().to_list())
    b3_symbol = pl.col("ticker") + ".B3"
    # v12: a linhagem supõe que o Yahoo serve o histórico emendado sob o símbolo novo (apply_lineages). Quando a primeira barra do Yahoo
    # vem mais de 30 dias depois do início da linhagem e há a série B3 da linhagem inteira, a fonte é a B3 (caso BRIT3 > BRST3).
    first_bar = dict(yahoo_prices.filter(pl.col("volume") > 0).group_by("provider_symbol").agg(pl.col("date").min()).iter_rows())
    unstitched = sorted(r["provider_symbol"] for r in new_rows.iter_rows(named=True)
                        if r["predecessor_ticker"] and r["provider_symbol"] in first_bar and r["ticker"] + ".B3" in b3
                        and (first_bar[r["provider_symbol"]] - date.fromisoformat(r["valid_from"])).days > 30)
    use_b3 = (~pl.col("provider_symbol").is_in(sorted(yahoo)) | pl.col("provider_symbol").is_in(unstitched)) & b3_symbol.is_in(sorted(b3))
    new = new_rows.with_columns(
        pl.when(use_b3).then(pl.lit("b3_cotahist_total_return")).when(pl.col("provider_symbol").is_in(sorted(yahoo)))
        .then(pl.lit("yahoo_chart_adjusted_close")).alias("price_source"),
        pl.when(use_b3).then(b3_symbol).otherwise(pl.col("provider_symbol")).alias("provider_symbol")).select(old.columns)
    for column in ["instrument_id", "company_id"]:
        if set(new[column].to_list()) & set(trimmed[column].to_list()):
            raise ValueError(f"{column} repetido entre a v11.2 e as novas")
    reused = set(new["provider_symbol"].to_list()) & set(trimmed["provider_symbol"].to_list())
    if reused:
        raise ValueError(f"símbolo de preço também usado por candidato da v11.2: {sorted(reused)}")
    target = O / "candidatos_v12.csv"
    out = pl.concat([trimmed, new], how="vertical")
    out.write_csv(target)
    from marketdata.services.formation_panel import load_candidates
    loaded = load_candidates(target)
    kept = trimmed.join(old, on=old.columns, how="semi", nulls_equal=True)
    if (loaded.height != old.height - len(D1_DROP) + new.height or kept.height != trimmed.height - len(D1_TRIM)
            or loaded["company_id"].n_unique() != old["company_id"].n_unique() + new["company_id"].n_unique()):
        raise ValueError("candidatos v12: contagem diferente (v11.2 intactos salvo o D1, mais as novas)")
    # 3. Séries B3 da formação: as da v11.2 intactas, mais as novas usadas como fonte.
    used = sorted(new.filter(pl.col("price_source") == "b3_cotahist_total_return")["provider_symbol"].unique().to_list())
    in_old = sorted(set(used) & set(old_series["provider_symbol"].to_list()))
    if in_old != ["AMBV4.B3", "GETI3.B3"]:
        raise ValueError(f"séries reaproveitadas da formação v11.2 diferentes das esperadas: {in_old}")
    previous = pl.read_parquet(PREVIOUS_SERIES).filter(pl.col("provider_symbol").is_in(in_old)).select(old_series.columns).cast(old_series.schema)
    if not previous.sort("provider_symbol", "date").equals(old_series.filter(pl.col("provider_symbol").is_in(in_old)).sort("provider_symbol", "date")):
        raise ValueError("AMBV4.B3 ou GETI3.B3 da formação v11.2 diferente da série das 277")
    added = series.filter(pl.col("provider_symbol").is_in(sorted(set(used) - set(in_old)))).select(SUPPLEMENTARY_COLUMNS).cast(old_series.schema)
    if set(added["provider_symbol"].to_list()) & (set(old_series["provider_symbol"].to_list()) | yahoo) or added["provider_symbol"].n_unique() != len(used) - len(in_old):
        raise ValueError("símbolo suplementar repetido, também no Yahoo ou sem série")
    supplementary = pl.concat([old_series, added], how="vertical")
    supplementary.write_parquet(O / "series_b3_formacao_v12.parquet", compression="zstd")
    reread = pl.read_parquet(O / "series_b3_formacao_v12.parquet")
    if not (reread.head(old_series.height).equals(old_series) and reread.tail(added.height).equals(added)):
        raise ValueError("releitura das séries suplementares diferente")
    sem = new.filter(pl.col("price_source").is_null())
    first = yahoo_prices.filter(pl.col("volume") > 0).group_by("provider_symbol").agg(pl.col("date").min().alias("yahoo_primeira_barra"))
    late = (new.filter(pl.col("price_source") == "yahoo_chart_adjusted_close").join(first, on="provider_symbol", how="left")
            .with_columns(pl.col("valid_from").str.to_date()).filter(pl.col("yahoo_primeira_barra") > pl.col("valid_from") + pl.duration(days=30)))
    by_company = new.group_by("company_id").agg(pl.col("price_source").drop_nulls().unique().sort().alias("fontes"))
    summary = {"candidatos_v11_2": old.height, "companhias_v11_2": old["company_id"].n_unique(),
               "cortes_d1": trims, "candidatos_novas": new.height, "companhias_novas": new["company_id"].n_unique(),
               "candidatos_d1": d1.height, "candidatos_v12": loaded.height, "companhias_v12": loaded["company_id"].n_unique(),
               "novas_por_fonte": new.group_by("price_source").len().sort("price_source").to_dicts(),
               "companhias_com_yahoo": by_company.filter(pl.col("fontes").list.contains("yahoo_chart_adjusted_close")).height,
               "companhias_com_serie_b3": by_company.filter(pl.col("fontes").list.contains("b3_cotahist_total_return")).height,
               "companhias_so_yahoo": by_company.filter(pl.col("fontes") == ["yahoo_chart_adjusted_close"]).height,
               "companhias_so_b3": by_company.filter(pl.col("fontes") == ["b3_cotahist_total_return"]).height,
               "companhias_sem_nenhuma_serie": by_company.filter(pl.col("fontes").list.len() == 0)["company_id"].to_list(),
               "linhagens_sem_historico_no_yahoo_usam_b3": unstitched, "simbolos_b3": len(used), "simbolos_b3_reaproveitados_da_v11_2": in_old, "simbolos_b3_lista": used, "barras_b3_novas": added.height,
               "quebras_b3_novas": added.filter(pl.col("break_reason").is_not_null()).group_by("break_reason").len().sort("break_reason").to_dicts(),
               "sem_nenhuma_serie": sem.select("company_id", "ticker").to_dicts(),
               "yahoo_comeca_mais_de_30_dias_depois_da_validade": late.select("company_id", "ticker", "valid_from", "yahoo_primeira_barra").to_dicts(),
               "inputs": {str(p.relative_to(ROOT)): compute_file_sha256(p) for p in
                          [old_path, F112 / "series_b3_formacao_v11_2.parquet", O / "candidatos_novas_base.csv", O / "renomeacoes_propostas_v12.csv",
                           WINDOWS, YAHOO, SERIES, PREVIOUS_SERIES]},
               "code_sha256": compute_file_sha256(Path(__file__)),
               "outputs": {p.name: compute_file_sha256(p) for p in [target, O / "series_b3_formacao_v12.parquet", O / "cortes_d1_v12.csv"]}}
    (O / "resumo.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2, default=str), encoding="utf8")
    print(json.dumps({k: v for k, v in summary.items() if k not in ("inputs", "outputs", "simbolos_b3_lista")}, ensure_ascii=False, indent=1, default=str))


if __name__ == "__main__":
    {"base": base, "renomeacoes": renames, "final": final}[sys.argv[1]]()
