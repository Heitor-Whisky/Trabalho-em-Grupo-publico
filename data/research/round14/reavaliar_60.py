"""Etapa 7a da base v9: reavaliação das 60 companhias excluídas na round5 por limites de intervalo de cotação.

Executar da raiz: python data/research/round14/reavaliar_60.py
Só dados locais (sem rede):
- round5/selection.parquet (337; as 60 com included = false);
- aba Tickers da Base_Referencia_B3_CVM_2011_2025_revisada.xlsx (intervalos primeiro/último pregão);
- round4_audit/cotacoes_classificadas.parquet (o diagnóstico que excluiu as 60);
- as ZIPs anuais da COTAHIST (2010 a 2026, as mesmas da extração de 02/10/2026);
- o calendário da formação v8;
- as demonstrações do round5/canonical.

Passos:
1. Extrai da COTAHIST, mercado à vista (010), os pregões de todos os tickers das 337 (cotahist/anos/, em cache).
2. Confere que as janelas de negociação BDI 02 (hiato de mais de 365 dias abre nova janela) reproduzem a aba Tickers.
3. Reconstrói as janelas com os códigos aceitos como o mesmo papel (02, 05, 06, 07, 08 e, por decisão do pesquisador,
   58), sem os pregões isolados de preço incompatível, e confere que isso não muda nenhuma janela das 277.
4. Classifica cada uma das 60 pelas cotações fora das janelas originais e aplica as decisões do pesquisador para as três
   com dúvida de continuidade (CONTINUIDADE abaixo). Confere as contagens contra o diagnóstico da round4.
5. Estima o impacto pela regra da formação:
   - em cada data trimestral de 30/06/2011 a 30/06/2026: demonstração conhecida com até 200 dias e algum papel com
     presença de pelo menos 95% no ano anterior e janela que cobre o ano inteiro;
   - maturação: 4 datas anteriores elegíveis.
   A estimativa usa os pregões da B3 (sem Yahoo), não aplica a ordem ON > PN > Unit nem os filtros de indicadores e não
   tem o ITR 2026, por isso é calibrada pelas 277: a razão entre a base v8 real e a estimativa das mesmas companhias.

Saídas (nesta pasta):
- reavaliacao_60.csv;
- intervalos_revisados.parquet;
- selecao_335.parquet (as 277 mais as recuperadas, esquema de empresas_277.parquet);
- universo_v9.parquet (as 337, com a decisão);
- estimativa_impacto.csv (por companhia) e estimativa_impacto_por_ano.csv;
- resumo.json e manifest.json.
"""
import json
from datetime import date, timedelta
from pathlib import Path

import pandas as pd
import polars as pl

from marketdata.services.universe_review import SAME_SECURITY_BDI, isolated_prints, trading_windows, year_window
from marketdata.sources.b3.cotahist import CotahistParser
from marketdata.utils.files import compute_file_sha256

ROOT = Path.cwd()
O = Path(__file__).resolve().parent
ZIPS = [ROOT / "data/raw/b3/cotahist", ROOT / "data/research/round3/raw"]
SHEET = ROOT / "Base_Referencia_B3_CVM_2011_2025_revisada.xlsx"
SELECTION = ROOT / "data/research/round5/selection.parquet"
REFERENCE = ROOT / "data/research/round5/companies_reference.parquet"
DIAGNOSTIC = ROOT / "data/research/round4_audit/cotacoes_classificadas.parquet"
CALENDAR = ROOT / "data/audits/formacao_v8_20261002/resultado/calendario.parquet"
CANONICAL = ROOT / "data/research/round5/canonical"
SELECTION_277 = ROOT / "data/exports/mestrado_20260916_200025/painel_validado_v4/empresas_277.parquet"
BASE_V8 = ROOT / "data/exports/mestrado_didatico_v8_20261002/base_principal.parquet"
MAX_AGE_DAYS, MIN_PRESENCE, MATURITY = 200, 0.95, 4
SHEET_YEARS = (2011, 2025)
STRAY_MAX = 3  # até 3 cotações fora das janelas: cotações isoladas, não um período de negociação

# Decisões do pesquisador (03/10/2026) para as três companhias com dúvida de continuidade econômica e acionária.
CONTINUIDADE = {
    "BR_CVM_027740": dict(decisao="recuperar_periodo", inicio="2015-03-31", fim="2023-01-06",
                          motivo="PRIO Forte (ex-Dommo/OGX Petróleo): só o período listado como OGSA3/DMMO3. Antes, recuperação judicial "
                                 "da OGX sem negociação; depois de 09/01/2023, subsidiária fechada da PRIO (evento EVT040)."),
    "BR_CVM_021725": dict(decisao="manter_excluida",
                          motivo="Advanced Digital Health (ex-Steel Brasil, All Ore, Sweet Cosmetics, Vitalyze.me): várias mudanças de "
                                 "atividade e sem 5 anos de ITR e DFP num mesmo negócio."),
    "BR_CVM_015423": dict(decisao="manter_excluida",
                          motivo="Fictor Alimentos (ex-Inepar Telecom, Atompar): mudanças de atividade sem data de corte verificável no repositório."),
}


def company_id(code):
    return "BR_CVM_" + str(code).zfill(6)


def formation_dates():
    out, y, q = [], 2011, 2
    while (y, q) <= (2026, 2):
        m = 3 * q
        out.append(date(y, m, 30 if m in (6, 9) else 31))
        y, q = (y + 1, 1) if q == 4 else (y, q + 1)
    return out


def load_sheet(ids):
    t = pd.read_excel(SHEET, sheet_name="Tickers", dtype={"isin": str, "ticker": str})
    t["company_id"] = t["codigo_cvm"].map(company_id)
    t = t[t["company_id"].isin(ids)]
    return pl.from_pandas(t[["company_id", "ticker", "isin", "classe_b3", "primeiro_pregao", "ultimo_pregao", "dias_negociados_janela"]]).with_columns(
        pl.col("primeiro_pregao").cast(pl.Date), pl.col("ultimo_pregao").cast(pl.Date),
        pl.when(pl.col("isin").is_in(["nan", "None", ""])).then(None).otherwise(pl.col("isin")).alias("isin"))


def extract_quotes(tickers):
    folder = O / "cotahist" / "anos"; folder.mkdir(parents=True, exist_ok=True)
    files, parts = {}, []
    for year in range(2010, 2027):
        source = next((f / f"COTAHIST_A{year}.ZIP" for f in ZIPS if (f / f"COTAHIST_A{year}.ZIP").exists()), None)
        if source is None:
            raise FileNotFoundError(f"COTAHIST_A{year}.ZIP")
        target = folder / f"COTAHIST_{year}.parquet"
        if not target.exists():
            CotahistParser().parse_to_parquet(source, target, tickers=tickers)
        files[str(source.relative_to(ROOT))] = compute_file_sha256(source)
        parts.append(pl.scan_parquet(target))
        print("COTAHIST", year, flush=True)
    q = (pl.concat(parts, how="diagonal_relaxed")
         .filter(pl.col("market_type_code").cast(pl.String).str.zfill(3) == "010")
         .select("ticker", "isin", pl.col("date").str.slice(0, 10).str.to_date().alias("date"), pl.col("bdi_code").cast(pl.String).alias("bdi"),
                 pl.col("close_per_unit").alias("close"), "trades_count", "volume", "source_line")
         .collect())
    return q, files


def keyed(quotes, sheet):
    """Quotes of each sheet key (company, ticker, ISIN; a null sheet ISIN matches the ticker only)."""
    keys = sheet.select("company_id", "ticker", "isin").unique()
    with_isin = keys.filter(pl.col("isin").is_not_null()).join(quotes, on=["ticker", "isin"])
    no_isin = keys.filter(pl.col("isin").is_null()).drop("isin").join(quotes, on="ticker")
    return pl.concat([with_isin, no_isin.select(with_isin.columns)])


def inside(frame, sheet):
    """Mark quotes falling inside any original sheet interval of their key."""
    iv = sheet.select("company_id", "ticker", pl.col("isin").fill_null("<null>").alias("_isin"), "primeiro_pregao", "ultimo_pregao")
    f = frame.with_row_index("_row").with_columns(pl.col("isin").fill_null("<null>").alias("_isin"))
    hit = (f.join(iv, on=["company_id", "ticker", "_isin"]).filter(pl.col("date").is_between(pl.col("primeiro_pregao"), pl.col("ultimo_pregao")))
           .select("_row").unique())
    return f.with_columns(pl.col("_row").is_in(hit["_row"].implode()).alias("inside")).drop("_row", "_isin")


def windows_by_company(quotes, bdis):
    q = quotes.filter(pl.col("bdi").is_in(bdis)).select("company_id", "ticker", pl.col("isin").fill_null("<null>"), "date")
    w = trading_windows(q, keys=("company_id", "ticker", "isin"))
    return w.with_columns(pl.when(pl.col("isin") == "<null>").then(None).otherwise(pl.col("isin")).alias("isin"))


def statements():
    """Documents (company, reference, filing) known at a date: the earliest receipt of each version."""
    parts = []
    for p in sorted(CANONICAL.glob("*.parquet")):
        parts.append(pl.scan_parquet(p).select("company_id", "document_type", "reference_date", "filing_version", "filing_date")
                     .filter(pl.col("filing_date").is_not_null()).unique().collect())
    d = pl.concat(parts).with_columns(pl.col("reference_date").str.to_date(), pl.col("filing_date").str.slice(0, 10).str.to_date())
    return d.group_by("company_id", "reference_date", "document_type", "filing_version").agg(pl.col("filing_date").min())


def estimate(ids, docs, quotes_same, windows, calendar, periods):
    """Formation-rule estimate per company and date (see the module docstring)."""
    dates = formation_dates()
    cal = sorted(calendar)
    rows = []
    q = quotes_same.select("company_id", "ticker", pl.col("isin").fill_null("<null>"), "date", "bdi").unique()
    traded = {k: set(g["date"].to_list()) for k, g in q.group_by(["company_id", "ticker", "isin"])}
    special = {k: set(g["date"].to_list()) for k, g in q.filter(pl.col("bdi") != "02").group_by(["company_id", "ticker", "isin"])}
    wins = {}
    for r in windows.with_columns(pl.col("isin").fill_null("<null>")).iter_rows(named=True):
        wins.setdefault((r["company_id"], r["ticker"], r["isin"]), []).append((r["start"], r["end"]))
    doc_by = {c: g for c, g in docs.filter(pl.col("company_id").is_in(ids)).group_by("company_id")}
    for c in sorted(ids):
        g = doc_by.get((c,))
        known = sorted(zip(g["filing_date"].to_list(), g["reference_date"].to_list())) if g is not None else []
        keys = [k for k in wins if k[0] == c]
        period = periods.get(c)
        eligible_before = 0
        for i, d in enumerate(dates):
            exit_day = dates[i + 1] if i + 1 < len(dates) else d + timedelta(days=92)
            # A restricted period covers the formation date and its 3-month return window.
            if period and not (date.fromisoformat(period[0]) <= d and exit_day <= date.fromisoformat(period[1])):
                rows.append(dict(company_id=c, formation_date=d, statement=False, liquid=False, eligible=False, mature=False, in_period=False,
                                 best_presence=None, special_days=None))
                continue
            refs = [ref for filed, ref in known if filed <= d and 0 <= (d - ref).days <= MAX_AGE_DAYS]
            statement = bool(refs)
            start, end = year_window(d)
            expected = [x for x in cal if start <= x <= end]
            liquid, best, special_days = False, None, None
            for k in keys:
                if not any(s <= start and e >= end for s, e in wins[k]):
                    continue  # the window must cover the whole liquidity year (full history, listed until the day before)
                hits = traded.get(k, set())
                p = sum(x in hits for x in expected) / len(expected) if expected else None
                best = p if best is None or (p is not None and p > best) else best
                if p is not None and p >= MIN_PRESENCE:
                    liquid = True
                    special_days = sum(x in special.get(k, set()) for x in expected)  # sessions under a special status (05-08, 58)
                    break
            eligible = statement and liquid
            mature = eligible and eligible_before >= MATURITY
            rows.append(dict(company_id=c, formation_date=d, statement=statement, liquid=liquid, eligible=eligible, mature=mature, in_period=True,
                             best_presence=best, special_days=special_days))
            eligible_before += eligible
    return pl.DataFrame(rows, schema_overrides={"best_presence": pl.Float64, "special_days": pl.Int64}, infer_schema_length=None)


def main():
    selection = pl.read_parquet(SELECTION)
    reference = pl.read_parquet(REFERENCE).filter(pl.col("internal_company_id").is_not_null())
    all_ids = selection["company_id"].to_list()
    excluded = selection.filter(~pl.col("included"))
    sixty = excluded["company_id"].to_list()
    included = selection.filter(pl.col("included"))["company_id"].to_list()
    assert len(sixty) == 60 and len(included) == 277, (len(sixty), len(included))
    assert all("unverified_price_interval_boundaries" in r for r in excluded["reasons"].to_list())
    assert excluded["minimum_history_met"].all(), "todas as 60 têm 5 anos de ITR e DFP"

    sheet = load_sheet(set(all_ids))
    tickers = sorted(set(sheet["ticker"].to_list()))
    quotes, zip_hashes = extract_quotes(tickers)
    keyed_quotes = inside(keyed(quotes, sheet), sheet)
    # The sheet and the round4 diagnostic cover 2011-2025; 2010 and 2026 only enter the estimate (liquidity years).
    core = keyed_quotes.filter(pl.col("date").dt.year().is_between(SHEET_YEARS[0], SHEET_YEARS[1]))

    # 2. BDI-02 windows reproduce the sheet (for the 337).
    w02 = windows_by_company(core, ["02"])
    sheet_rows = sheet.select("company_id", "ticker", "isin", pl.col("primeiro_pregao").alias("start"), pl.col("ultimo_pregao").alias("end"))
    j = sheet_rows.join(w02.select("company_id", "ticker", "isin", "start", "end"), on=["company_id", "ticker", "isin", "start", "end"],
                        how="anti", nulls_equal=True)
    reproduced = sheet_rows.height - j.height

    # 3. Revised windows (same-security statuses), without isolated incompatible prints outside the original windows.
    same = keyed_quotes.filter(pl.col("bdi").is_in(list(SAME_SECURITY_BDI)))
    odd = isolated_prints(same.select("company_id", "ticker", pl.col("isin").fill_null("<null>"), "date", "close"),
                          keys=("company_id", "ticker", "isin"))
    odd = odd.with_columns(pl.when(pl.col("isin") == "<null>").then(None).otherwise(pl.col("isin")).alias("isin"))
    odd = odd.join(keyed_quotes.filter(~pl.col("inside")).select("company_id", "ticker", "isin", "date").unique(),
                   on=["company_id", "ticker", "isin", "date"], how="semi", nulls_equal=True)
    same = same.join(odd.select("company_id", "ticker", "isin", "date"), on=["company_id", "ticker", "isin", "date"], how="anti", nulls_equal=True)
    revised = windows_by_company(same.filter(pl.col("date").dt.year().is_between(SHEET_YEARS[0], SHEET_YEARS[1])), list(SAME_SECURITY_BDI))
    revised_all_years = windows_by_company(same, list(SAME_SECURITY_BDI))
    w02_277 = w02.filter(pl.col("company_id").is_in(included)).select("company_id", "ticker", "isin", "start", "end")
    rev_277 = revised.filter(pl.col("company_id").is_in(included)).select("company_id", "ticker", "isin", "start", "end")
    changed_277 = pl.concat([w02_277.join(rev_277, on=["company_id", "ticker", "isin", "start", "end"], how="anti", nulls_equal=True),
                             rev_277.join(w02_277, on=["company_id", "ticker", "isin", "start", "end"], how="anti", nulls_equal=True)])
    assert changed_277.height == 0, f"a revisão mudaria janelas das 277: {changed_277.head(5)}"
    revised.write_parquet(O / "intervalos_revisados.parquet", compression="zstd")

    # 4. Classification of the 60 and consistency with the round4 diagnostic.
    outside = core.filter(pl.col("company_id").is_in(sixty) & ~pl.col("inside"))
    diag = pl.read_parquet(DIAGNOSTIC).filter(pl.col("reason") == "data_fora_intervalo").explode("candidate_companies").group_by(
        pl.col("candidate_companies").alias("company_id")).agg(pl.len().alias("diagnostico_round4"))
    outside_277 = core.filter(pl.col("company_id").is_in(included) & ~pl.col("inside") & ~pl.col("bdi").is_in(["10", "22"]))
    counts = outside.group_by("company_id").agg((~pl.col("bdi").is_in(["10", "22"])).sum().alias("fora_das_janelas"),
                                                *[(pl.col("bdi") == b).sum().alias(f"bdi_{b}") for b in ["05", "06", "07", "08", "58"]],
                                                pl.col("bdi").is_in(["10", "22"]).sum().alias("bdi_10_22"),
                                                pl.col("date").min().alias("primeira_fora"), pl.col("date").max().alias("ultima_fora"),
                                                pl.col("ticker").unique().sort().str.join(" ").alias("tickers_fora"))
    odd_by = odd.group_by("company_id").agg(pl.len().alias("pregoes_isolados_descartados"))
    names = selection.select("company_id", "name")
    sectors = reference.select(pl.col("internal_company_id").alias("company_id"), pl.col("setor_atividade_cvm").alias("setor_cvm"))
    table = (names.filter(pl.col("company_id").is_in(sixty)).join(sectors, on="company_id", how="left").join(counts, on="company_id", how="left")
             .join(diag, on="company_id", how="left").join(odd_by, on="company_id", how="left")
             .with_columns(pl.col("pregoes_isolados_descartados").fill_null(0)))
    classes, decisions, reasons, starts, ends = [], [], [], [], []
    for r in table.iter_rows(named=True):
        c = r["company_id"]
        if c in CONTINUIDADE:
            cls, dec, why = "e_continuidade", CONTINUIDADE[c]["decisao"], CONTINUIDADE[c]["motivo"]
        elif r["fora_das_janelas"] and r["fora_das_janelas"] == r["bdi_58"]:
            cls, dec, why = "d_somente_bdi58", "recuperar", "Todas as cotações fora das janelas são BDI 58, com mesmo ISIN, espécie e preços contínuos: o mesmo papel (decisão do pesquisador)."
        elif 0 < (r["fora_das_janelas"] or 0) <= STRAY_MAX and r["pregoes_isolados_descartados"] >= r["fora_das_janelas"]:
            cls, dec, why = "b_cotacoes_isoladas", "recuperar", "Poucas cotações isoladas fora das janelas; pregões de preço incompatível descartados."
        else:
            cls, dec, why = "a_limite_da_janela", "recuperar", "Mesmo ticker e ISIN, fora das janelas BDI 02 por negociação em situação especial (recuperação judicial ou extrajudicial, sancionada, concordatária ou BDI 58)."
        classes.append(cls); decisions.append(dec); reasons.append(why)
        starts.append(CONTINUIDADE.get(c, {}).get("inicio")); ends.append(CONTINUIDADE.get(c, {}).get("fim"))
    table = table.with_columns(pl.Series("classe", classes), pl.Series("decisao", decisions), pl.Series("motivo", reasons),
                               pl.Series("periodo_inicio", starts, dtype=pl.String), pl.Series("periodo_fim", ends, dtype=pl.String))
    mismatch = table.filter(pl.col("fora_das_janelas").fill_null(0) != pl.col("diagnostico_round4").fill_null(0))
    recovered = table.filter(pl.col("decisao") != "manter_excluida")["company_id"].to_list()

    # 5. Impact estimate, calibrated on the 277 against the real v8 base.
    calendar = pl.read_parquet(CALENDAR)["date"].to_list()
    docs = statements()
    periods = {c: (v["inicio"], v["fim"]) for c, v in CONTINUIDADE.items() if v["decisao"] == "recuperar_periodo"}
    same_all = same.select("company_id", "ticker", "isin", "date", "bdi")
    est_rec = estimate(recovered, docs, same_all, revised_all_years, calendar, periods)
    est_277 = estimate(included, docs, same_all, revised_all_years, calendar, {})
    v8 = pl.read_parquet(BASE_V8, columns=["company_id", "formation_date"]).with_columns(pl.col("formation_date").cast(pl.Date))
    first = v8["formation_date"].min()  # the v8 base has no rows before 2013-03-31; the estimate starts there too
    est_rec = est_rec.with_columns(pl.col("mature") & (pl.col("formation_date") >= first))
    est_277 = est_277.with_columns(pl.col("mature") & (pl.col("formation_date") >= first))
    calib = v8.height / max(est_277["mature"].sum(), 1)
    # Quality of the estimate where the answer is known: the 277 against the real v8 base, by company and by date.
    hit = est_277.filter(pl.col("mature")).select("company_id", "formation_date").with_columns(pl.lit(True).alias("estimada"))
    real = v8.select("company_id", "formation_date").with_columns(pl.lit(True).alias("real"))
    cell = hit.join(real, on=["company_id", "formation_date"], how="full", coalesce=True).with_columns(
        pl.col("estimada").fill_null(False), pl.col("real").fill_null(False))
    by_company_277 = cell.group_by("company_id").agg(pl.col("estimada").sum().alias("linhas_estimadas"), pl.col("real").sum().alias("linhas_v8"),
                                                     (pl.col("estimada") & pl.col("real")).sum().alias("em_ambas"))
    by_company_277 = pl.DataFrame({"company_id": included}).join(by_company_277, on="company_id", how="left").fill_null(0)
    by_company_277.sort("company_id").write_csv(O / "calibracao_277.csv")
    quality = dict(
        linhas_em_ambas=int((cell["estimada"] & cell["real"]).sum()), so_estimadas=int((cell["estimada"] & ~cell["real"]).sum()),
        so_na_v8=int((~cell["estimada"] & cell["real"]).sum()),
        companhias_estimadas_com_linhas=int((by_company_277["linhas_estimadas"] > 0).sum()), companhias_v8=int((by_company_277["linhas_v8"] > 0).sum()),
        companhias_estimadas_sem_linhas_na_v8=int(((by_company_277["linhas_estimadas"] > 0) & (by_company_277["linhas_v8"] == 0)).sum()),
        companhias_na_v8_sem_estimativa=int(((by_company_277["linhas_estimadas"] == 0) & (by_company_277["linhas_v8"] > 0)).sum()),
        datas_v8=v8["formation_date"].n_unique(), primeira_data_v8=str(v8["formation_date"].min()))
    per_company = est_rec.group_by("company_id").agg(
        pl.col("statement").sum().alias("datas_com_demonstracao"), pl.col("liquid").sum().alias("datas_com_papel_liquido"),
        pl.col("eligible").sum().alias("datas_elegiveis"), pl.col("mature").sum().alias("linhas_estimadas"),
        pl.col("formation_date").filter(pl.col("mature")).min().alias("primeira_data"), pl.col("formation_date").filter(pl.col("mature")).max().alias("ultima_data"),
        pl.col("best_presence").filter(pl.col("statement") & (pl.col("formation_date") >= first)).max().round(3).alias("maior_presenca"),
        (pl.col("mature") & (pl.col("special_days") > 0)).sum().alias("linhas_com_situacao_especial_no_ano"))
    table = table.join(per_company, on="company_id", how="left")
    table.sort("classe", "company_id").write_csv(O / "reavaliacao_60.csv")
    by_year = est_rec.filter(pl.col("mature")).group_by(pl.col("formation_date").dt.year().alias("ano")).agg(
        pl.len().alias("linhas_estimadas_recuperadas"), pl.col("company_id").n_unique().alias("companhias")).sort("ano")
    by_year_277 = est_277.filter(pl.col("mature")).group_by(pl.col("formation_date").dt.year().alias("ano")).agg(pl.len().alias("linhas_estimadas_277"))
    by_year_v8 = cell.group_by(pl.col("formation_date").dt.year().alias("ano")).agg(
        pl.col("real").sum().alias("linhas_v8_277"), (pl.col("estimada") & pl.col("real")).sum().alias("em_ambas_277"))
    by_year = (by_year.join(by_year_277, on="ano", how="full", coalesce=True).join(by_year_v8, on="ano", how="full", coalesce=True)
               .sort("ano").fill_null(0))
    by_year = by_year.with_columns(pl.when(pl.col("linhas_estimadas_277") > 0).then(pl.col("linhas_v8_277") / pl.col("linhas_estimadas_277"))
                                   .otherwise(0.0).round(3).alias("fator_do_ano")).with_columns(
        (pl.col("linhas_estimadas_recuperadas") * pl.col("fator_do_ano")).round(1).alias("linhas_recuperadas_calibrado"))
    by_year.write_csv(O / "estimativa_impacto_por_ano.csv")
    per_company.sort("linhas_estimadas", descending=True).write_csv(O / "estimativa_impacto.csv")

    # Selection for the 335-company run and the v9 universe.
    base = pl.read_parquet(SELECTION_277)
    ref_ids = reference.select(pl.col("internal_company_id").alias("company_id"), "codigo_cvm", "cnpj_digits")
    new = selection.filter(pl.col("company_id").is_in(recovered)).join(ref_ids, on="company_id", how="left")
    assert new["codigo_cvm"].null_count() == 0 and new.height == len(recovered)
    # The pending statuses of round5 are resolved by this review (the original ones stay in universo_v9.parquet).
    period_tag = {c: [f"period_restricted_{v['inicio']}_{v['fim']}"] for c, v in CONTINUIDADE.items() if v["decisao"] == "recuperar_periodo"}
    new = new.with_columns(
        pl.lit(True).alias("included"), pl.lit("revised_intervals_round14").alias("instrument_identity"),
        pl.lit("within_revised_intervals_round14").alias("price_coverage"),
        pl.col("company_id").map_elements(lambda c: ["recovered_round14_boundary_review"] + period_tag.get(c, []),
                                          return_dtype=pl.List(pl.String)).alias("reasons"))
    sel = pl.concat([base, new.select(base.columns)], how="vertical").sort("company_id")
    assert sel["company_id"].is_unique().all() and sel.height == 277 + len(recovered)
    sel.write_parquet(O / "selecao_335.parquet")
    review = table.select("company_id", pl.col("classe").alias("review_class"), pl.col("decisao").alias("review_decision"),
                          pl.col("motivo").alias("review_reason"), pl.col("periodo_inicio").alias("reliable_start"), pl.col("periodo_fim").alias("reliable_end"))
    universe = selection.join(review, on="company_id", how="left").with_columns(
        pl.col("company_id").is_in(recovered).alias("recovered"),
        (pl.col("included") | pl.col("company_id").is_in(recovered)).alias("included"))
    universe.write_parquet(O / "universo_v9.parquet")

    summary = dict(
        tickers_extraidos=len(tickers), cotacoes=quotes.height,
        janelas_da_aba_reproduzidas_por_bdi02=f"{reproduced}/{sheet_rows.height}",
        janelas_das_277_alteradas_pela_revisao=changed_277.height,
        chaves_da_aba_sem_isin=int(sheet["isin"].null_count()),
        cotacoes_fora_das_janelas_60=int(table["fora_das_janelas"].sum()), diagnostico_round4_60=int(table["diagnostico_round4"].sum()),
        cotacoes_bdi_10_22_fora_60=int(table["bdi_10_22"].sum()), cotacoes_fora_das_janelas_277=outside_277.height,
        companhias_com_contagem_diferente_do_diagnostico=mismatch.select("company_id", "fora_das_janelas", "diagnostico_round4").to_dicts(),
        pregoes_isolados_descartados=odd.height, classes=table.group_by("classe").len().sort("classe").to_dicts(),
        decisoes=table.group_by("decisao").len().sort("decisao").to_dicts(), recuperadas=len(recovered),
        estimativa=dict(
            linhas_estimadas_recuperadas_bruto=int(est_rec["mature"].sum()), companhias_com_linhas=int(per_company.filter(pl.col("linhas_estimadas") > 0).height),
            linhas_estimadas_277_bruto=int(est_277["mature"].sum()), linhas_reais_v8_277=v8.height,
            fator_de_calibracao=round(calib, 3), linhas_estimadas_recuperadas_calibrado=round(float(est_rec["mature"].sum()) * calib),
            linhas_estimadas_recuperadas_calibrado_por_ano=round(float(by_year["linhas_recuperadas_calibrado"].sum())),
            primeira_data=str(first),
            qualidade_nas_277=quality,
            linhas_recuperadas_com_situacao_especial_no_ano=int((est_rec["mature"] & (est_rec["special_days"].fill_null(0) > 0)).sum()),
            linhas_277_com_situacao_especial_no_ano=int((est_277["mature"] & (est_277["special_days"].fill_null(0) > 0)).sum()),
            observacao="as duas estimativas usam as demonstrações da round5 (sem o ITR 2026) e os pregões da COTAHIST; a base v8 exige ainda "
                       "indicadores, retorno observado e a ordem ON > PN > Unit, o que a calibração pelas 277 absorve em média. As recuperadas "
                       "estão mais vezes em recuperação judicial e não têm mapeamentos curados, por isso o número real pode ficar abaixo."))
    (O / "resumo.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2, default=str), "utf8")
    inputs = {str(p.relative_to(ROOT)): compute_file_sha256(p) for p in [SELECTION, REFERENCE, DIAGNOSTIC, CALENDAR, SHEET, SELECTION_277, BASE_V8]}
    (O / "manifest.json").write_text(json.dumps(dict(inputs=inputs, cotahist=zip_hashes, code=compute_file_sha256(Path(__file__)),
                                                     rules=dict(same_security_bdi=list(SAME_SECURITY_BDI), gap_days=365, stray_max=STRAY_MAX,
                                                                max_age_days=MAX_AGE_DAYS, min_presence=MIN_PRESENCE, maturity=MATURITY)),
                                                ensure_ascii=False, indent=2), "utf8")
    print(json.dumps(summary, ensure_ascii=False, indent=1, default=str))


if __name__ == "__main__":
    main()
