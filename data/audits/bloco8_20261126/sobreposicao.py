"""Bloco 8, etapa 8.2: medida da sobreposição entre as safras novas de mercado e os insumos da v17, nas datas até 01/10/2026.

Executar da raiz, depois de `python -m marketdata fontes b3`, `fontes yahoo`, `fontes cdi` e `fontes nefin`:
    python data/audits/bloco8_20261126/sobreposicao.py
Nada é baixado nem gravado fora desta pasta. Mede, em cada fonte, o que a safra nova diz sobre o passado que a v17 já tinha:
1. fontes brutas:
   - COTAHIST 2026: as linhas à vista até 01/10 da safra nova contra cotahist_vista_v11_20261004, sem source_line e source_sha256.
     Antes, o leitor (market.parse_cotahist_vista) refaz o arquivo da v11 a partir do ZIP que ele cita;
   - eventos B3: os eventos em dinheiro e em ações com data-com até 01/10 dos códigos consultados nas duas coletas, contra as coletas
     da v17 (eventos_b3_20261002, _v11, _v12, _fictor e a das recuperadas, do git);
   - Yahoo: por símbolo, o preço ajustado novo dividido pelo da v17 nas datas comuns. O Yahoo refaz a base a cada provento, então uma
     razão constante é só nova base; o que importa é o desvio dessa razão, e o efeito na razão entre pontas trimestrais (a formação
     usa razões entre datas de formação);
   - CDI e NEFIN: os valores das datas comuns.
2. derivados: o trecho de 01/07 a 01/10 refeito com as fontes novas, pelo mesmo caminho da prova da 8.1 (prova_extensao.py), contra
   o da v17. É o efeito das revisões das fontes nos insumos da formação.
3. prévia da extensão: a emenda real em 01/10 até o último pregão da safra, só com os relatórios (quantos papéis estendidos, revisões
   da última barra congelada, papéis que discordam, símbolos sem captura). Nada é gravado.
Saída: sobreposicao.json.
"""
import io
import json
import subprocess
import sys
import tempfile
from datetime import date, timedelta
from pathlib import Path

import polars as pl

ROOT = Path.cwd()
O = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(O))
import prova_extensao as P  # noqa: E402
from marketdata.live import market, market_sources as ms  # noqa: E402

R = ROOT / "data/research"
V17_END, CUT = date(2026, 10, 1), date(2026, 6, 30)
OLD_EVENTS = [R / "eventos_b3_20261002", R / "eventos_b3_v11_20261004", R / "eventos_b3_v12_20261017", R / "eventos_b3_fictor_v11_20261004",
              "25ca24c4^:data/research/eventos_b3_recuperadas_20261003"]
CASH_KEY = ["code", "typeStock", "corporateAction", "lastDatePriorEx", "dateApproval", "valueCash", "quotedPerShares"]
STOCK_KEY = ["code", "isinCode", "label", "factor", "lastDatePrior", "approvedOn", "assetIssued"]
THRESHOLDS = [1e-6, 1e-5, 1e-4, 1e-3, 1e-2]


def newest(prefix):
    found = sorted(p for p in R.glob(f"{prefix}_2*") if p.is_dir() and not p.name.endswith(".parcial"))
    return found[-1]


def read_events(source, name):
    if isinstance(source, Path):
        return pl.read_parquet(source / name) if (source / name).exists() else None
    commit, folder = source.split(":")
    out = subprocess.run(["git", "show", f"{commit}:{folder}/{name}"], cwd=ROOT, capture_output=True)
    return pl.read_parquet(io.BytesIO(out.stdout)) if out.returncode == 0 else None


def com_date(column):
    return pl.col(column).str.to_date("%d/%m/%Y", strict=False)


# 1. Fontes brutas ------------------------------------------------------------------------------------------------------------------

def cotahist(vintage):
    manifest = json.loads((vintage / "manifest.json").read_text(encoding="utf8"))
    old_file = R / "cotahist_vista_v11_20261004/anos/COTAHIST_VISTA_2026.parquet"
    old = pl.read_parquet(old_file)
    with tempfile.TemporaryDirectory() as tmp:
        again = market.parse_cotahist_vista(ROOT / "data/raw/b3/cotahist/COTAHIST_A2026.ZIP", Path(tmp) / "v.parquet")
        reproduced = pl.read_parquet(Path(tmp) / "v.parquet").equals(old)
    new = pl.read_parquet(vintage / manifest["vista"]["arquivo"])
    upto = new.filter(pl.col("date") <= V17_END.isoformat())
    cols = [c for c in old.columns if c not in ("source_line", "source_sha256")]
    only_old = old.select(cols).join(upto.select(cols), on=cols, how="anti", nulls_equal=True)
    only_new = upto.select(cols).join(old.select(cols), on=cols, how="anti", nulls_equal=True)
    moved = old.join(upto, on=cols, how="inner", nulls_equal=True).filter(pl.col("source_line") != pl.col("source_line_right")).height
    return {"leitor_refaz_a_v11": reproduced, "zip_v17_sha256": again["source_sha256"], "zip_novo_sha256": manifest["sha256"],
            "linhas_v17": old.height, "linhas_novas_ate_0110": upto.height, "so_v17": only_old.height, "so_safra_nova": only_new.height,
            "linhas_iguais_com_outro_numero": moved, "exemplos_so_v17": only_old.head(5).to_dicts(), "exemplos_so_nova": only_new.head(5).to_dicts(),
            "linhas_depois_de_0110": new.height - upto.height, "ultimo_pregao": manifest["vista"]["ultimo_pregao"],
            "linhas_de_outro_mercado_com_tamanho_errado": manifest["vista"]["linhas_de_outro_mercado_com_tamanho_errado"]}


def compare_events(old, new, key, date_col):
    old, new = old.select(key).unique(), new.select(key).unique()
    codes = sorted(set(old["code"]) & set(new["code"]))
    old_p = old.filter(pl.col("code").is_in(codes) & (com_date(date_col) <= V17_END))
    new_p = new.filter(pl.col("code").is_in(codes) & (com_date(date_col) <= V17_END))
    gone = old_p.join(new_p, on=key, how="anti", nulls_equal=True)
    came = new_p.join(old_p, on=key, how="anti", nulls_equal=True)
    by_code = (pl.concat([gone.select("code").with_columns(pl.lit("so_v17").alias("lado")), came.select("code").with_columns(pl.lit("so_nova").alias("lado"))])
               .group_by("code", "lado").len().sort("len", descending=True))
    return {"codigos_nas_duas": len(codes), "eventos_v17_ate_0110": old_p.height, "eventos_novos_ate_0110": new_p.height,
            "so_v17": gone.height, "so_safra_nova": came.height, "por_codigo": by_code.head(40).to_dicts(),
            "exemplos_so_v17": gone.sort(key).head(15).to_dicts(), "exemplos_so_nova": came.sort(key).head(15).to_dicts(),
            "eventos_novos_depois_de_0110": new.filter(com_date(date_col) > V17_END).height,
            "codigos_so_na_v17": sorted(set(old["code"]) - set(new["code"]))[:60],
            "codigos_v17_com_eventos_e_nenhum_agora": sorted(set(old_p["code"]) - set(new_p["code"]))}


def events(vintage):
    new_cash = pl.read_parquet(vintage / "eventos_dinheiro.parquet")
    new_stock = pl.read_parquet(vintage / "eventos_acoes.parquet")
    olds = [(read_events(s, "eventos_dinheiro.parquet"), read_events(s, "eventos_acoes.parquet")) for s in OLD_EVENTS]
    old_cash = pl.concat([c.select(CASH_KEY) for c, _ in olds if c is not None])
    old_stock = pl.concat([s.select(STOCK_KEY) for _, s in olds if s is not None and s.height])
    issuers = pl.read_parquet(vintage / "emissores.parquet")
    request = json.loads((vintage / "pedido.json").read_text(encoding="utf8"))
    return {"codigos_consultados": issuers.height, "codigos_compartilhados": request["codigos_compartilhados"],
            "emissores_por_situacao": issuers.group_by("status").len().sort("status").to_dicts(),
            "dinheiro": compare_events(old_cash, new_cash, CASH_KEY, "lastDatePriorEx"),
            "acoes": compare_events(old_stock, new_stock, STOCK_KEY, "lastDatePrior")}


def quarter_ends(first, last):
    out, y, m = [], first.year, 3 * ((first.month - 1) // 3 + 1)
    while True:
        d = (date(y + (m == 12), m % 12 + 1, 1) - timedelta(days=1))
        if d > last:
            return out
        out.append(d)
        y, m = (y + 1, 3) if m == 12 else (y, m + 3)


def yahoo(vintage):
    old = pl.read_parquet(P.path_of(P.config()["inputs"]["prices"]))
    new = pl.read_parquet(vintage / "precos.parquet")
    sources = pl.read_csv(vintage / "fontes.csv", infer_schema_length=0)
    both = (old.filter(pl.col("date") <= V17_END).select("provider_symbol", "date", pl.col("adjusted_close").alias("a0"), pl.col("close").alias("c0"))
            .join(new.select("provider_symbol", "date", pl.col("adjusted_close").alias("a1"), pl.col("close").alias("c1")), on=["provider_symbol", "date"], how="inner")
            .filter(pl.col("a0").is_not_null() & pl.col("a1").is_not_null() & (pl.col("a0") > 0)))
    both = both.with_columns((pl.col("a1") / pl.col("a0")).alias("f"), (pl.col("c1") / pl.col("c0")).alias("g"))
    per = both.group_by("provider_symbol").agg(pl.col("f").median().alias("base"), pl.col("g").median().alias("base_close"), pl.len().alias("datas"))
    both = both.join(per, on="provider_symbol").with_columns((pl.col("f") / pl.col("base") - 1).abs().alias("desvio"),
                                                              (pl.col("g") / pl.col("base_close") - 1).abs().alias("desvio_close"))
    sym = both.group_by("provider_symbol").agg(pl.col("desvio").max(), pl.col("desvio_close").max(), pl.col("base").first(), pl.col("datas").first()).sort("desvio", descending=True)
    old_dates = old.filter(pl.col("date") <= V17_END).select("provider_symbol", "date")
    new_dates = new.filter(pl.col("date") <= V17_END).select("provider_symbol", "date")
    common = set(old["provider_symbol"]) & set(new["provider_symbol"])
    only_old_dates = old_dates.filter(pl.col("provider_symbol").is_in(list(common))).join(new_dates, on=["provider_symbol", "date"], how="anti")
    only_new_dates = new_dates.filter(pl.col("provider_symbol").is_in(list(common))).join(old_dates, on=["provider_symbol", "date"], how="anti")
    # Effect on formation windows: log ratio between consecutive quarter ends (the last bar on or before each end), old and new.
    ends = pl.DataFrame({"end": quarter_ends(date(2010, 3, 31), V17_END)})
    def at_ends(frame, col):
        f = frame.filter(pl.col(col).is_not_null() & (pl.col(col) > 0)).select("provider_symbol", "date", pl.col(col).alias("v")).sort("date")
        rows = ends.join(f.select("provider_symbol").unique(), how="cross").sort("end").join_asof(
            f, left_on="end", right_on="date", by="provider_symbol", strategy="backward")
        return rows.filter(pl.col("v").is_not_null()).sort("provider_symbol", "end").with_columns(
            (pl.col("v") / pl.col("v").shift(1).over("provider_symbol")).log().alias("r"), pl.col("date").shift(1).over("provider_symbol").alias("prev"))
    w0 = at_ends(old.filter(pl.col("provider_symbol").is_in(list(common))), "adjusted_close")
    w1 = at_ends(new.filter(pl.col("provider_symbol").is_in(list(common)) & (pl.col("date") <= V17_END)), "adjusted_close")
    win = w0.join(w1, on=["provider_symbol", "end"], suffix="_n").filter(pl.col("r").is_not_null() & pl.col("r_n").is_not_null()
                                                                         & (pl.col("date") == pl.col("date_n")) & (pl.col("prev") == pl.col("prev_n")))
    win = win.with_columns((pl.col("r_n") - pl.col("r")).abs().alias("d"))
    return {"simbolos_v17": old["provider_symbol"].n_unique(), "safra_por_situacao": sources.group_by("status").len().sort("status").to_dicts(),
            "simbolos_v17_sem_captura_nova": sorted(set(old["provider_symbol"]) - set(new["provider_symbol"])),
            "simbolos_com_datas_comuns": sym.height, "datas_comuns": both.height,
            "desvio_da_razao_ajustada_simbolos_acima": {str(t): int((sym["desvio"] > t).sum()) for t in THRESHOLDS},
            "desvio_do_close_simbolos_acima": {str(t): int((sym["desvio_close"] > t).sum()) for t in THRESHOLDS},
            "maiores_desvios": sym.head(25).to_dicts(),
            "bases_diferentes_de_1": int(((sym["base"] - 1).abs() > 1e-9).sum()),
            "datas_so_v17": only_old_dates.height, "datas_so_nova": only_new_dates.height,
            "exemplos_datas_so_v17": only_old_dates.group_by("provider_symbol").len().sort("len", descending=True).head(15).to_dicts(),
            "exemplos_datas_so_nova": only_new_dates.group_by("provider_symbol").len().sort("len", descending=True).head(15).to_dicts(),
            "janelas_trimestrais": {"comparadas": win.height, **{f"acima_de_{t}": int((win["d"] > t).sum()) for t in THRESHOLDS},
                                    "maior": win["d"].max(), "maiores": win.sort("d", descending=True).head(15).select("provider_symbol", "prev", "date", "r", "r_n", "d").to_dicts()}}


def rates(cdi_vintage, nefin_vintage):
    old = pl.read_parquet(R / "cdi_bcb_20261002/cdi_diario.parquet")
    new = pl.read_parquet(cdi_vintage / "cdi_diario.parquet")
    value = [c for c in old.columns if c != "date" and old[c].dtype.is_float()]
    j = old.join(new, on="date", how="inner", suffix="_n")
    diffs = {c: int(((j[c] - j[f"{c}_n"]).abs() > 1e-12).sum()) for c in value}
    out = {"cdi": {"safra": cdi_vintage.name, "datas_v17": old.height, "datas_comuns": j.height, "datas_so_v17": old.join(new, on="date", how="anti").height,
                   "valores_diferentes": diffs, "fim_novo": str(new["date"].max())}}
    nold = P.path_of(P.config()["inputs"]["market_factors"])
    out["nefin"] = {"safra_mais_recente": nefin_vintage.name, "mesmo_arquivo_da_v17": nold.read_bytes() == (nefin_vintage / "nefin_factors.csv").read_bytes(),
                    "fim": pl.read_csv(nefin_vintage / "nefin_factors.csv", infer_schema_length=0)["Date"].max()}
    return out


# 2 e 3. Derivados ------------------------------------------------------------------------------------------------------------------

def derived(cut, end, vista, events_vintage, captures, compare_with_v17):
    """The tail after ``cut`` up to ``end`` of every market input, from the new sources; compared with the v17 rows when asked."""
    cfg = P.config()
    out = {}
    prices = pl.read_parquet(P.path_of(cfg["inputs"]["prices"]))
    frozen = prices.filter(pl.col("date") <= cut)
    tail, report = market.extend_yahoo(frozen, {s: p for s, p in captures.items() if s in set(prices["provider_symbol"])}, cut, end)
    out["yahoo"] = (P.compare(tail, prices.filter((pl.col("date") > cut) & (pl.col("date") <= end))) if compare_with_v17 else {"linhas": tail.height}) | {"relatorio": report}
    volumes = pl.read_parquet(P.path_of(cfg["inputs"]["liquidity_volumes"]))
    frozen = volumes.filter(pl.col("date") <= cut)
    quotes = market.vista_quotes(vista, market.lineage_tickers(market.live_symbols(frozen, cut)), market.BDI_V2,
                                 start=cut - timedelta(days=market.STALE_DAYS + 31), end=end)
    tail, report = market.extend_volumes(frozen, quotes, cut, end)
    out["volumes"] = (P.compare(tail, volumes.filter((pl.col("date") > cut) & (pl.col("date") <= end))) if compare_with_v17 else {"linhas": tail.height}) | {"relatorio": report}
    cash_raw = pl.read_parquet(events_vintage / "eventos_dinheiro.parquet")
    stock_raw = pl.read_parquet(events_vintage / "eventos_acoes.parquet")
    out["series_b3"], tails = {}, []
    for path in cfg["inputs"]["signal_reference_series"]:
        origin = path.split("/research/")[1].rsplit("/", 1)[0]
        spec = P.ORIGINS[origin]
        if spec is None:
            continue
        series = pl.read_parquet(P.path_of(path))
        frozen = series.filter(pl.col("date") <= cut)
        bdi, alert, _, documented = spec
        quotes = market.vista_quotes(vista, market.lineage_tickers(market.live_symbols(frozen, cut)), bdi, alert,
                                     start=min(cut - timedelta(days=market.STALE_DAYS + 31), market.quotes_start(frozen, cut)), end=end)
        extra = market.documented_records(P.DOCUMENTED, series) if documented else ((), ())
        cash, stock = market.b3_events(cash_raw, stock_raw, market.company_codes(series), *extra)
        tail, report = market.extend_b3_series(frozen, quotes, cash, stock, cut, end)
        expected = series.filter((pl.col("date") > cut) & (pl.col("date") <= end))
        out["series_b3"][origin] = (P.compare(tail, expected) if compare_with_v17 else {"linhas": tail.height}) | {"relatorio": report}
        tails.append(tail)
        print(origin, out["series_b3"][origin].get("igual"), out["series_b3"][origin]["linhas"], flush=True)
    if compare_with_v17:
        supp = pl.read_parquet(P.path_of(cfg["inputs"]["supplementary_prices"]))
        got = pl.concat([market.project_series(t, supp.filter(pl.col("date") <= cut)) for t in tails])
        out["precos_suplementares"] = P.compare(got, supp.filter((pl.col("date") > cut) & (pl.col("date") <= end)))
    return out


def differing_rows(result):
    """Where a re-derived tail differs from v17: the columns and counts, for the summary."""
    flat = {"yahoo": result["yahoo"], "volumes": result["volumes"], "precos_suplementares": result.get("precos_suplementares", {}),
            **{f"serie {k}": v for k, v in result["series_b3"].items()}}
    return {k: {"igual": v.get("igual"), "linhas": v.get("linhas"), "colunas_diferentes": v.get("colunas_diferentes"), "so_extensao": v.get("so_extensao"),
                "so_v17": v.get("so_v17"), "maior_diferenca_real": v.get("maior_diferenca_real")} for k, v in flat.items()}


def main():
    cot, ev, yv = newest("cotahist_b3"), newest("eventos_b3"), newest("precos_yahoo")
    cdi, nefin = newest("cdi_bcb"), newest("nefin")
    vista = ms.vintage_vista(ROOT, cot)
    new_end = date.fromisoformat(json.loads((cot / "manifest.json").read_text(encoding="utf8"))["vista"]["ultimo_pregao"])
    sources = pl.read_csv(yv / "fontes.csv", infer_schema_length=0).filter(pl.col("status") == "observed")
    captures = {s: ROOT / p / "chart.json" for s, p in sources.select("provider_symbol", "snapshot").iter_rows()}
    result = {"safras": {"cotahist": cot.name, "eventos": ev.name, "yahoo": yv.name, "cdi": cdi.name, "nefin": nefin.name},
              "fim_v17": V17_END.isoformat(), "fim_safra": new_end.isoformat()}
    result["cotahist"] = cotahist(cot)
    print("cotahist", result["cotahist"]["so_v17"], result["cotahist"]["so_safra_nova"], flush=True)
    result["eventos"] = events(ev)
    print("eventos", result["eventos"]["dinheiro"]["so_v17"], result["eventos"]["dinheiro"]["so_safra_nova"], flush=True)
    result["yahoo"] = yahoo(yv)
    print("yahoo", result["yahoo"]["desvio_da_razao_ajustada_simbolos_acima"], flush=True)
    result["juros_e_fatores"] = rates(cdi, nefin)
    trecho = derived(CUT, V17_END, vista, ev, captures, True)
    result["trecho_0107_0110_refeito"] = {"resumo": differing_rows(trecho), "detalhe": trecho}
    previa = derived(V17_END, new_end, vista, ev, captures, False)
    result["previa_da_extensao"] = previa
    (O / "sobreposicao.json").write_text(json.dumps(result, ensure_ascii=False, indent=1, default=str) + "\n", encoding="utf8")
    print(json.dumps(result["trecho_0107_0110_refeito"]["resumo"], ensure_ascii=False, indent=1, default=str))


if __name__ == "__main__":
    main()
