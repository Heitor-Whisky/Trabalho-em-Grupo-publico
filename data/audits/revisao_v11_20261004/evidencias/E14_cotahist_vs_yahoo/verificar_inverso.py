"""E14, sentido inverso: o que a COTAHIST bruta tem nos pregões em que o Yahoo mostra volume e a COTAHIST à vista não.

Executar da raiz, depois de medir_e14.py:
    python data/audits/revisao_v11_20261004/evidencias/E14_cotahist_vs_yahoo/verificar_inverso.py

Lê as ZIPs anuais oficiais já no projeto (data/raw/b3/cotahist e data/research/round3/raw; sha256 conferido contra o
manifest da extração v11) e procura, nas datas dos pregões 'inverso_sem_registro_cotahist', qualquer registro do
ticker, de seus antecessores e do código fracionário (<ticker>F), em qualquer mercado (TPMERC) e BDI.
Grava tabelas/sentido_inverso_cotahist_bruta.csv e inverso_bruta.json.
"""
import json
import zipfile
from pathlib import Path

import polars as pl

ROOT = Path.cwd()
E = ROOT / "data/audits/revisao_v11_20261004/evidencias/E14_cotahist_vs_yahoo"
T = E / "tabelas"
FOLDERS = [ROOT / "data/raw/b3/cotahist", ROOT / "data/research/round3/raw"]
MANIFEST = json.loads((ROOT / "data/research/cotahist_vista_v11_20261004/manifest.json").read_text("utf8"))
# Antecessores fora da linhagem dos candidatos (renomeação anterior a 2011), achados pela primeira data do ticker na COTAHIST
EXTRA_PREDECESSORS = {"VLID3": ["ABNB3"]}


def main():
    inv = pl.read_csv(T / "sentido_inverso_pregoes.csv", try_parse_dates=True)
    inv = inv.filter(pl.col("tipo") == "inverso_sem_registro_cotahist").with_columns(pl.col("provider_symbol").str.replace(r"\.(SA|B3)$", "").alias("ticker"))
    cand = pl.read_csv(ROOT / "data/audits/formacao_v9_20261003/candidatos/candidatos.csv", infer_schema_length=0)
    pred = {r[0]: (r[1].split(">") if r[1] else []) for r in cand.select("ticker", "predecessor_ticker").unique().rows()}
    wanted = {}
    for t, d in inv.select("ticker", "date").rows():
        codes = {t, t + "F"} | set(pred.get(t, [])) | {p + "F" for p in pred.get(t, [])} | set(EXTRA_PREDECESSORS.get(t, [])) | {p + "F" for p in EXTRA_PREDECESSORS.get(t, [])}
        wanted.setdefault(d.strftime("%Y%m%d"), {})[t] = codes
    known = {Path(k).name: v for k, v in (MANIFEST.get("files") or MANIFEST.get("source_files_sha256") or {}).items()}
    found, files = [], {}
    from marketdata.utils.files import compute_file_sha256
    for year in sorted({d[:4] for d in wanted}):
        source = next(f / f"COTAHIST_A{year}.ZIP" for f in FOLDERS if (f / f"COTAHIST_A{year}.ZIP").exists())
        digest = compute_file_sha256(source)
        files[str(source.relative_to(ROOT))] = {"sha256": digest, "confere_manifest_v11": known.get(source.name) in (None, digest)}
        days = {d: v for d, v in wanted.items() if d[:4] == year}
        codes = {c for v in days.values() for s in v.values() for c in s}
        with zipfile.ZipFile(source) as z:
            with z.open(z.namelist()[0]) as fh:
                for raw in fh:
                    line = raw.decode("latin-1")
                    if line[:2] != "01" or line[2:10] not in days:
                        continue
                    code = line[12:24].strip()
                    if code not in codes:
                        continue
                    for t, s in days[line[2:10]].items():
                        if code in s:
                            found.append({"ticker": t, "date": f"{line[2:6]}-{line[6:8]}-{line[8:10]}", "codneg": code, "bdi": line[10:12], "tpmerc": line[24:27],
                                          "quantidade": int(line[152:170]), "negocios": int(line[147:152]), "isin": line[230:242]})
    f = pl.DataFrame(found, schema={"ticker": pl.String, "date": pl.String, "codneg": pl.String, "bdi": pl.String, "tpmerc": pl.String,
                                    "quantidade": pl.Int64, "negocios": pl.Int64, "isin": pl.String}).with_columns(pl.col("date").str.to_date())
    out = inv.join(f, on=["ticker", "date"], how="left")
    out = out.with_columns(
        pl.when(pl.col("codneg").is_null()).then(pl.lit("nenhum_registro_na_cotahist_bruta"))
        .when(pl.col("codneg").is_in([p for v in EXTRA_PREDECESSORS.values() for p in v])).then(pl.lit("antecessor_fora_da_linhagem"))
        .when(pl.col("codneg").str.ends_with("F") & (pl.col("tpmerc") == "020")).then(pl.lit("somente_fracionario"))
        .otherwise(pl.concat_str(pl.lit("outro_registro_tpmerc_"), pl.col("tpmerc"), pl.lit("_bdi_"), pl.col("bdi"))).alias("achado"))
    out.sort("provider_symbol", "date").write_csv(T / "sentido_inverso_cotahist_bruta.csv")
    per = out.group_by("provider_symbol", "date").agg(pl.col("achado").unique().sort().str.join("+").alias("achado"), pl.col("y_vol").first(),
                                                      pl.col("quantidade").sum().alias("quantidade_bruta"))
    summary = {"pregoes": per.height, "por_achado": per.group_by("achado").agg(pl.len(), pl.col("provider_symbol").n_unique().alias("simbolos")).sort("len", descending=True).rows(),
               "fracionario_volume_yahoo_igual_quantidade": int(per.filter(pl.col("achado") == "somente_fracionario").filter(pl.col("y_vol") == pl.col("quantidade_bruta")).height),
               "zips": files}
    (E / "inverso_bruta.json").write_text(json.dumps(summary, ensure_ascii=False, indent=1, default=str), encoding="utf8")
    print(json.dumps(summary, ensure_ascii=False, indent=1, default=str))


if __name__ == "__main__":
    main()
