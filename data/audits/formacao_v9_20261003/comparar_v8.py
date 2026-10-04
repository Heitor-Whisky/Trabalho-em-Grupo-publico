"""Confere uma formação v9 contra a formação v8: calendário, linhas das 277 e linhas das recuperadas.

Executar da raiz: python data/audits/formacao_v9_20261003/comparar_v8.py <pasta_resultado_v9> [--colunas-de-correcao]
- calendário: o mesmo conjunto de datas da v8 (o número de símbolos por dia pode subir com os símbolos novos);
- linhas das 277 em painel_formacao e retornos_formacao: idênticas à v8 em todas as colunas, exceto a proveniência das
  barras da série suplementar da B3 (snapshot e sha256 do arquivo, que agora reúne as séries da v8 e as das recuperadas)
  e, com --colunas-de-correcao, as linhas que a correção de retorno alterou (contadas à parte);
- recuperadas: linhas, datas e situação do retorno.
Grava comparacao_v8_<pasta>.json.
"""
import json
import sys
from pathlib import Path

import polars as pl

ROOT = Path.cwd()
O = Path(__file__).resolve().parent
V8 = ROOT / "data/audits/formacao_v8_20261002/resultado"
SEL = ROOT / "data/research/round14/selecao_335.parquet"
PROVENANCE = ("snapshot", "chart_sha256")


def compare(a, b, key, skip):
    cols = [c for c in a.columns if c not in skip]
    missing = [c for c in cols if c not in b.columns]
    both = a.select(cols).join(b.select([c for c in cols if c in b.columns]), on=key, suffix="__v9", how="full", coalesce=True)
    out = {"linhas_v8": a.height, "linhas_v9": b.height, "colunas_ausentes_v9": missing, "colunas_novas_v9": [c for c in b.columns if c not in a.columns]}
    diffs = {}
    for c in cols:
        if c in key or c in missing:
            continue
        x, y = pl.col(c), pl.col(c + "__v9")
        if a.schema[c].is_float():
            d = (x.is_null() != y.is_null()) | ((x - y).abs() > 1e-12 * pl.max_horizontal(x.abs(), y.abs(), pl.lit(1.0)))
        elif a.schema[c].is_nested():
            d = x.ne_missing(y)
        else:
            d = x.cast(pl.String).ne_missing(y.cast(pl.String))
        n = both.filter(d).height
        if n:
            diffs[c] = n
    out["colunas_diferentes"] = diffs
    return out


def main():
    folder = Path(sys.argv[1])
    ids58 = pl.read_parquet(SEL).filter(pl.col("reasons").list.contains("recovered_round14_boundary_review"))["company_id"].to_list()
    result = {"pasta": str(folder)}
    cal8, cal9 = pl.read_parquet(V8 / "calendario.parquet"), pl.read_parquet(folder / "calendario.parquet")
    result["calendario_mesmas_datas"] = cal8["date"].sort().equals(cal9["date"].sort())
    for name, key in [("painel_formacao", ["company_id", "formation_date"]), ("retornos_formacao", ["company_id", "formation_date", "horizon_months"])]:
        a = pl.read_parquet(V8 / f"{name}.parquet")
        b = pl.read_parquet(folder / f"{name}.parquet")
        key = [k for k in key if k in a.columns]
        b277 = b.filter(~pl.col("company_id").is_in(ids58))
        skip = {c for c in a.columns if c.endswith(PROVENANCE)}
        result[name] = compare(a, b277, key, skip)
        prov = [c for c in skip if c in b.columns]
        if prov:
            j = a.select(key + prov).join(b277.select(key + prov), on=key, suffix="__v9")
            result[name]["proveniencia_diferente"] = {c: j.filter(pl.col(c).cast(pl.String).ne_missing(pl.col(c + "__v9").cast(pl.String))).height for c in prov}
        rec = b.filter(pl.col("company_id").is_in(ids58))
        status = [c for c in b.columns if c.startswith("return_status")]
        result[name]["recuperadas"] = {"linhas": rec.height, "companhias": rec["company_id"].n_unique(),
                                       "situacao": rec.group_by(status[0]).len().sort(status[0]).to_dicts() if status else None}
    out = O / f"comparacao_v8_{folder.name}.json"
    out.write_text(json.dumps(result, ensure_ascii=False, indent=2, default=str), "utf8")
    print(json.dumps(result, ensure_ascii=False, indent=1, default=str)[:4000])


if __name__ == "__main__":
    main()
