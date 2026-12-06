"""Gabarito da camada de leitura contra o painel v17. Os valores têm de ser os do painel, e nenhuma resposta com as_of pode conter o que ainda não se sabia.

Executar da raiz: python data/audits/instrumento_20261031/conferir_leitura.py
1. fidelidade: cross_section por data de referência, todas as colunas numéricas, todas as datas de fim de trimestre; series em 40 companhias sorteadas;
2. look-ahead, por ORÁCULO: para cada célula devolvida, a data de entrega dos documentos que a compõem, result_available_from e a herança do patrimônio, lidos da linhagem e de documents_v16, e a knowledge_date
   lida direto do painel. Nada usa known_from nem a tabela de conhecimento que a leitura usa, porque a versão anterior deste teste conferia o filtro contra ele mesmo. A regra é a mesma do gerador da tabela: o
   oráculo pega uma linha perdida ou um filtro errado, não um erro da regra. Célula sem data no oráculo é contada à parte, nunca aprovada em silêncio;
3. controle negativo, um para cada guarda: com o filtro do demonstrativo desligado e com o da célula desligado, a conferência tem de reprovar. As datas cobrem todas as células que o ORÁCULO diz
   conhecidas depois do demonstrativo (não a tabela da leitura, que é o que se confere), e o controle da célula tem de ver cada uma delas. A última data de conhecimento do painel entra nas datas, e
   nenhum demonstrativo pode ficar depois da última data testada: as linhas novas de um release vivo também são exercitadas;
4. tickers contra pregões: todo símbolo de um só dono negociado na semana de cada fim de trimestre, e que seguiu negociando dali em diante, tem de estar em tickers_at, e um antecessor que parou não pode
   aparecer ao lado do sucessor. O dono vem das janelas da leitura e também do FCA (valores mobiliários por CNPJ), que não depende delas: um símbolo que as janelas nunca tiveram aparece. Datas fora
   da janela confiável do universo não contam, e uma omissão conhecida da v17 sai à parte, com a causa; 5. razões recalculadas contra colunas do painel, em 2023-12-31.
Outro release: --release <nome ou pasta com release.json> --saida <arquivo>; os documentos do oráculo são os do release, se ele os declara (um release vivo declara), mais as versões
substituídas que a linhagem cita e a lista do release não tem (release.json, versoes_substituidas_citadas: chave e entrega), cuja entrega conta como a de qualquer documento.
Saída: conferencia_leitura.json. Falha com qualquer diferença, vazamento, célula sem data, símbolo negociado fora de tickers_at, razão diferente ou controle negativo que passe.
"""
import argparse
import json
import random
from datetime import date, timedelta
from pathlib import Path

import polars as pl

from marketdata.fundamentals import Fundamentals
from marketdata.fundamentals.reader import SHEET

O = Path(__file__).resolve().parent
SEED = 20261031
DATES = ["2012-06-30", "2014-12-31", "2016-06-30", "2018-12-31", "2019-11-12", "2020-06-30", "2021-05-12", "2022-12-31", "2024-06-30", "2026-03-31"]
DERIVED = {"ebitda_margin": "ebitda_ttm / revenue_ttm", "ebit_margin_ttm": "ebit_ttm / revenue_ttm", "net_margin_ttm": "net_income_total_ttm / revenue_ttm", "net_debt_ebitda": "net_debt_identified / pos(ebitda_ttm)",
           "roa_ttm": "net_income_total_ttm / assets_average", "cfo_assets_ttm": "cfo_ttm / assets_average"}
ORACLE_VARIABLES = [v for v in SHEET if v != "net_debt_ebitda"] + ["equity_controlling", "equity_controlling_average", "equity_noncontrolling_gate", "dda_dfc_candidate_ttm", "ebit_quarter", "net_income_owners_ttm",
                                                                    "cfo_quarter", "capex_ttm", "equity_controlling_prior_year_at_current_cutoff", "ebit_ttm_yoy_panel"]
KEY = ["company_id", "reference_date", "variable"]
DOCUMENTS = "data/audits/v16_20261028/documents_v16.parquet"
COTAHIST = "data/research/cotahist_vista_v11_20261004/anos/*.parquet"
RIGHTS_BDI = ["10", "22"]
FCA = Path("data/raw/cvm/fca")
SHARES = ("Ações Ordinárias", "Ações Preferenciais", "Units")
UNIVERSE = "data/research/round19/universo_v16.parquet"
KNOWN_OMISSIONS = {("BR_CVM_019100", "ATMP3"): "errata da v17: as janelas de símbolos não têm o ATMP3 da Atma, negociado em BDI 07 e 08 de 2020-03-24 a 2025-06-04 (PENDENCIAS_PROXIMA_VERSAO.md)",
                   ("BR_CVM_014460", "CYRE4"): "errata da v17: as janelas de símbolos não têm o CYRE4, a PN que a Cyrela negocia desde 2026-01-02 (PENDENCIAS_PROXIMA_VERSAO.md)"}
EQUITY_CHILDREN = ["equity_controlling", "equity_noncontrolling_gate"]


def oracle(f):
    """The latest date of each cell, from its documents and result_available_from, and its statement date, without the reader's tables. Equity children take equity_total's date."""
    panel = pl.read_parquet(f.release.path("panel"), columns=["company_id", "reference_date", "knowledge_date"]).with_columns(pl.col("reference_date").str.slice(0, 10), pl.col("knowledge_date").str.slice(0, 10))
    filed = pl.read_parquet(f.release.files.get("documents", DOCUMENTS), columns=["document_key", "filing_date"]).with_columns(pl.col("filing_date").str.slice(0, 10))
    receipt = f.release.path("panel").parent / "release.json"
    replaced = (json.loads(receipt.read_text("utf8")).get("versoes_substituidas_citadas") or []) if receipt.exists() else []
    if replaced:  # versões substituídas que a linhagem cita e a lista do release não tem (marketdata/live/release.py, cited_documents)
        filed = pl.concat([filed, pl.DataFrame({"document_key": [r["chave"] for r in replaced], "filing_date": [r["entrega"][:10] for r in replaced]})
                           .filter(~pl.col("document_key").is_in(filed["document_key"].to_list()))])
    parents = [v.replace(child, "equity_total") for v in ORACLE_VARIABLES for child in EQUITY_CHILDREN if v.startswith(child)]
    cells = (pl.scan_parquet(f.release.path("lineage")).filter(pl.col("variable").is_in(ORACLE_VARIABLES + parents) & pl.col("value").is_not_null()).select(*KEY, "component_documents", "result_available_from")
             .with_columns(pl.col("reference_date").cast(pl.String).str.slice(0, 10), pl.col("result_available_from").cast(pl.String).str.slice(0, 10)).collect())
    used = cells.select(*KEY, "component_documents").explode("component_documents").rename({"component_documents": "document_key"}).join(filed, on="document_key", how="left").group_by(KEY).agg(pl.col("filing_date").max().alias("documents_filed"))
    dated = cells.join(used, on=KEY, how="left").with_columns(pl.max_horizontal("result_available_from", "documents_filed").alias("oracle_date")).select(*KEY, "oracle_date")
    inherited = [dated.filter(pl.col("variable").str.starts_with("equity_total")).with_columns(pl.col("variable").str.replace("equity_total", child, literal=True)) for child in EQUITY_CHILDREN]
    latest = pl.concat([dated, *inherited]).group_by(KEY).agg(pl.col("oracle_date").max())
    return panel, latest


def leaks(f, panel, latest, dates):
    """Cells returned under as_of whose statement or documents came after the date, over every company, by an oracle the reader does not use."""
    total, found, undated, cells = 0, [], 0, set()
    plain = [v for v in ORACLE_VARIABLES if v in f.schema]
    for day in dates:
        cut = f.cross_section(plain, as_of=day).data
        long = cut.select("company_id", "reference_date", *plain).unpivot(on=plain, index=["company_id", "reference_date"], variable_name="variable", value_name="value").filter(pl.col("value").is_not_null())
        total += long.height
        joined = long.join(panel, on=["company_id", "reference_date"], how="left").join(latest, on=KEY, how="left")
        undated += joined.filter(pl.col("oracle_date").is_null()).height
        bad = joined.filter((pl.col("knowledge_date") > day) | (pl.col("oracle_date") > day))
        if bad.height:
            cells |= set(bad.select(*KEY).iter_rows())
            found.append({"data": day, "celulas": bad.height, "exemplo": bad.select(*KEY, "knowledge_date", "oracle_date").row(0)})
    return total, found, undated, cells


class CellGuardOff(Fundamentals):
    """The reader with the cell guard off: statements still count from their date, but a cell known later is served with them."""

    def _hide_unknown(self, rows, columns, as_of):
        return rows


class StatementGuardOff(Fundamentals):
    """The reader with the statement guard off: every statement of the panel counts as known on the date."""

    def _panel(self):
        return super()._panel().with_columns(pl.lit("1900-01-01").alias("knowledge_date"))


def fca_owners(f):
    """Share symbols by company from the FCA the companies file with CVM, by CNPJ: a source the reader's windows do not come from. Every stored FCA year is read."""
    import io
    import zipfile

    cnpj = pl.read_parquet(f.release.path("companies"), columns=["company_id", "cnpj"]).with_columns(pl.col("cnpj").cast(pl.String).str.replace_all(r"\D", "").alias("cnpj_digitos"))
    frames = []
    for path in sorted(FCA.glob("fca_cia_aberta_*.zip")):
        year = path.stem.rsplit("_", 1)[-1]
        with zipfile.ZipFile(path) as archive:
            body = archive.read(f"fca_cia_aberta_valor_mobiliario_{year}.csv")
        frames.append(pl.read_csv(io.BytesIO(body), separator=";", encoding="latin1", infer_schema_length=0).select("CNPJ_Companhia", "Valor_Mobiliario", "Codigo_Negociacao"))
    rows = pl.concat(frames).filter(pl.col("Valor_Mobiliario").is_in(SHARES) & pl.col("Codigo_Negociacao").is_not_null() & ~pl.col("Codigo_Negociacao").str.ends_with("B"))
    rows = rows.select(pl.col("CNPJ_Companhia").str.replace_all(r"\D", "").alias("cnpj_digitos"), pl.col("Codigo_Negociacao").str.strip_chars().alias("ticker")).unique()
    return rows.join(cnpj.select("cnpj_digitos", "company_id"), on="cnpj_digitos").select("ticker", "company_id").unique(), sorted(p.stem[-4:] for p in FCA.glob("fca_cia_aberta_*.zip"))


def traded_symbols_missing(f, quarters):
    """Symbols of one company traded in the week before a quarter-end and still trading on or after it that tickers_at does not list, read from COTAHIST and not from the reader's table. One that
    stopped inside the week has left by the date. A symbol of two companies, by either source, cannot be attributed. Returns (checked, missing, known omissions, FCA years read)."""
    fca, years = fca_owners(f)
    both = pl.concat([f.instruments.intervals.select("ticker", "company_id"), fca]).unique()
    owners = both.group_by("ticker").agg(pl.col("company_id").n_unique().alias("donos"), pl.col("company_id").first()).filter(pl.col("donos") == 1)
    company = dict(owners.select("ticker", "company_id").iter_rows())
    windows = {r["company_id"]: (r["reliable_start"] or "0000", r["reliable_end"] or "9999") for r in pl.read_parquet(UNIVERSE, columns=["company_id", "reliable_start", "reliable_end"]).iter_rows(named=True)}
    sessions = pl.scan_parquet(COTAHIST).filter(pl.col("ticker").is_in(list(company)) & ~pl.col("bdi_code").is_in(RIGHTS_BDI)).select("ticker", pl.col("date").str.slice(0, 10)).unique().collect()
    final = dict(sessions.group_by("ticker").agg(pl.col("date").max()).iter_rows())
    checked, missing, known = 0, [], []
    for day in quarters:
        week = (date.fromisoformat(day) - timedelta(days=6)).isoformat()
        for symbol in sessions.filter((pl.col("date") >= week) & (pl.col("date") <= day))["ticker"].unique().to_list():
            owner = company[symbol]
            start, end = windows.get(owner, ("0000", "9999"))
            if final[symbol] < day or not start <= day <= end:
                continue
            checked += 1
            if symbol not in f.instruments.tickers_at(owner, day):
                (known if (owner, symbol) in KNOWN_OMISSIONS else missing).append((day, symbol, owner))
    return checked, missing, known, years


def retired_symbols_listed(f, quarters):
    """Predecessors listed next to their successor after trading stopped, from the chains and COTAHIST, at quarter-ends."""
    candidates = pl.read_csv(f.release.path("instruments"), infer_schema_length=0).filter(pl.col("predecessor_ticker").is_not_null())
    pairs = {(r["company_id"], old, new) for r in candidates.iter_rows(named=True) for chain in [r["predecessor_ticker"].split(">") + [r["ticker"]]] for old, new in zip(chain, chain[1:])}
    wanted = sorted({s for _, old, new in pairs for s in (old, new)})
    sessions = pl.scan_parquet(COTAHIST).filter(pl.col("ticker").is_in(wanted) & ~pl.col("bdi_code").is_in(RIGHTS_BDI)).select("ticker", pl.col("date").str.slice(0, 10)).unique().collect()
    days = {t: sorted(group["date"].to_list()) for (t,), group in sessions.group_by("ticker")}
    wrong = []
    for company, old, new in sorted(pairs):
        for day in quarters:
            listed = f.instruments.tickers_at(company, day)
            if old in listed and new in listed and days.get(new, [day])[0] <= day:
                week = (date.fromisoformat(day) - timedelta(days=6)).isoformat()
                if not any(week <= d <= day for d in days.get(old, [])):
                    wrong.append((day, company, old, new))
    return wrong


def covering_dates(f, latest):
    """The fewest dates that expose every late cell of the oracle, and those cells. A cell is late when the oracle's date is after its statement's, and exposed from the statement's date until it
    becomes known or a newer statement replaces it. The cells come from the oracle, not from the reader's knowledge table, so a row that table lost still gets a date. Picking the last open day of the
    interval that closes first is the standard minimal cover."""
    rows = pl.read_parquet(f.release.path("panel"), columns=["company_id", "reference_date", "knowledge_date"]).with_columns(pl.col("reference_date").str.slice(0, 10), pl.col("knowledge_date").str.slice(0, 10))
    newer = rows.sort("company_id", "reference_date", descending=[False, True]).with_columns(pl.col("knowledge_date").cum_min().shift(1).over("company_id").alias("replaced"))
    late = latest.filter(pl.col("variable").is_in(ORACLE_VARIABLES)).join(newer, on=["company_id", "reference_date"]).filter(pl.col("oracle_date") > pl.col("knowledge_date"))
    spans, exposed = [], []
    for r in late.iter_rows(named=True):
        end = min(d for d in (r["oracle_date"], r["replaced"]) if d)
        if r["knowledge_date"] < end:
            spans.append((date.fromisoformat(r["knowledge_date"]), date.fromisoformat(end) - timedelta(days=1)))
            exposed.append((r["company_id"], r["reference_date"], r["variable"]))
    days = []
    for start, last in sorted(spans, key=lambda x: x[1]):
        if not days or days[-1] < start:
            days.append(last)
    return [d.isoformat() for d in days], {(r[0], r[1], r[2]) for r in exposed}


def main(argv=None):
    parser = argparse.ArgumentParser()
    parser.add_argument("--release", default="v17")
    parser.add_argument("--saida", type=Path, default=O / "conferencia_leitura.json")
    args = parser.parse_args(argv)
    f = Fundamentals(args.release)
    panel = pl.read_parquet(f.release.path("panel"))
    numeric = [c for c, t in panel.schema.items() if t.is_numeric() and f.classes.get(c) != "chave"]
    cells, bad = 0, []
    quarters = [d for d in panel["reference_date"].unique().sort().to_list() if d[5:10] in ("03-31", "06-30", "09-30", "12-31")]
    for day in quarters:
        got = f.cross_section(numeric, reference=day).data.sort("company_id").select(numeric)
        want = panel.filter(pl.col("reference_date") == day).sort("company_id").select(numeric)
        if got.height != want.height:
            bad.append(("linhas", day, got.height, want.height))
            continue
        for c in numeric:
            cells += got.height
            if not got[c].equals(want[c], null_equal=True):
                bad.append(("corte", day, c))
    companies = sorted(panel["company_id"].unique().to_list())
    random.Random(SEED).shuffle(companies)
    names = [n for n in SHEET if n in panel.columns]
    for company in companies[:40]:
        got = f.series(company, names).data.filter(pl.col("value").is_not_null()).select("reference_date", "variable", "value").sort("reference_date", "variable")
        want = (panel.filter(pl.col("company_id") == company).select("reference_date", *[pl.col(n).cast(pl.Float64) for n in names]).unpivot(index="reference_date", variable_name="variable", value_name="value")
                .filter(pl.col("value").is_not_null()).sort("reference_date", "variable"))
        cells += got.height
        if not got.equals(want):
            bad.append(("serie", company))
    panel_dates, latest = oracle(f)
    cover, exposed = covering_dates(f, latest)
    newest = panel_dates["knowledge_date"].max()
    dates = sorted(set(DATES) | set(cover) | {newest})
    after_last = panel_dates.filter(pl.col("knowledge_date") > dates[-1]).height
    checked, leaked, undated, _ = leaks(f, panel_dates, latest, dates)
    _, cell_control, _, seen_cells = leaks(CellGuardOff(f.release), panel_dates, latest, dates)
    _, statement_control, _, _ = leaks(StatementGuardOff(f.release), panel_dates, latest, dates)
    seen_late = sum(x["celulas"] for x in cell_control)
    unseen = sorted(exposed - seen_cells)
    recomputed = {}
    for name, expression in DERIVED.items():
        got = f.cross_section([expression, name], reference="2023-12-31").data
        both = got.filter(pl.col(expression).is_not_null() & pl.col(name).is_not_null())
        recomputed[name] = {"linhas": both.height, "iguais": both.filter((pl.col(expression) - pl.col(name)).abs() <= 1e-9 * (1 + pl.col(name).abs())).height,
                            "so_derivado": got.filter(pl.col(expression).is_not_null() & pl.col(name).is_null()).height, "so_painel": got.filter(pl.col(expression).is_null() & pl.col(name).is_not_null()).height}
    last = panel.filter(pl.col("reference_date") == "2026-06-30")["company_id"].to_list()
    with_ticker = sum(1 for c in last if f.instruments.ticker_at(c, "2026-06-30"))
    symbols_checked, symbols_missing, symbols_known, fca_years = traded_symbols_missing(f, quarters)
    retired = retired_symbols_listed(f, quarters)
    ratios_ok = all(r["iguais"] == r["linhas"] and not r["so_derivado"] and not r["so_painel"] for r in recomputed.values())
    result = {"datas": len(quarters), "colunas_numericas": len(numeric), "celulas_conferidas": cells, "diferencas": len(bad), "exemplos": bad[:10],
              "oraculo": {"celulas_com_as_of": checked, "datas": dates, "variaveis": len(ORACLE_VARIABLES), "vazamentos": leaked, "celulas_sem_data_no_oraculo": undated,
                          "demonstrativos_depois_da_ultima_data": after_last},
              "controle_guarda_da_celula": {"datas_que_reprovaram": len(cell_control), "celulas": seen_late, "celulas_expostas": len(exposed), "expostas_nao_vistas": unseen[:10], "exemplo": cell_control[0] if cell_control else None},
              "controle_guarda_do_demonstrativo": {"datas_que_reprovaram": len(statement_control), "celulas": sum(x["celulas"] for x in statement_control)},
              "ticker_em_2026_06_30": {"com_ticker": with_ticker, "companhias": len(last)}, "derivados_contra_o_painel": recomputed,
              "simbolos_contra_pregoes": {"conferidos": symbols_checked, "fora_de_tickers_at": len(symbols_missing), "exemplos": symbols_missing[:10], "aposentados_junto_do_sucessor": retired[:10],
                                          "omissoes_conhecidas": {"datas": len(symbols_known), "causas": sorted({KNOWN_OMISSIONS[(o, s)] for _, s, o in symbols_known})}, "fca_anos": fca_years},
              "tudo_ok": not bad and not leaked and not undated and not unseen and not after_last and bool(statement_control) and not symbols_missing and not retired and ratios_ok}
    result["release"] = f.release.name
    args.saida.write_text(json.dumps(result, ensure_ascii=False, indent=1, default=str), encoding="utf8")
    print(json.dumps(result, ensure_ascii=False, default=str))
    if not result["tudo_ok"]:
        raise SystemExit("a leitura difere do painel, vazou informação futura, tem célula sem data, omite símbolo negociado, recalcula razão diferente, ou um controle negativo não reprovou")


if __name__ == "__main__":
    main()
