"""Trava da base v15.2 contra a v15.1: nenhuma linha, valor ou limite muda; só entram as duas marcas novas.

Executar da raiz, depois da base v15.2: python data/audits/didatico_v15_2_20261026/trava_v15_2.py
Confere, nas tabelas da entrega com chave por linha (base_principal, base_gretl, estado_empresa_data) e nos limites de winsorização:
- as mesmas chaves (company_id, formation_date) nas duas versões, sem duplicata;
- cada coluna comum idêntica célula a célula (nulos iguais, números com tolerância relativa de 1e-12);
- as colunas novas são exatamente as esperadas (formacao_2011, revisao_conhecida_nao_usada; no Gretl, ano_2011 e rev_conhecida).
Compara também o dicionário (as entradas que mudam) e os cenários de sensibilidade (os que entram). Falha com qualquer outra diferença.
Saída: trava_v15_2.json nesta pasta.
"""
import json
from pathlib import Path

import polars as pl

from marketdata.utils.files import compute_file_sha256

ROOT = Path.cwd()
O = Path(__file__).resolve().parent
A = ROOT / "data/exports/mestrado_didatico_v15_1_20261026"
B = ROOT / "data/exports/mestrado_didatico_v15_2_20261026"
NEW = {"base_principal.parquet": {"formacao_2011", "revisao_conhecida_nao_usada"}, "base_gretl.csv": {"ano_2011", "rev_conhecida"},
       "estado_empresa_data.parquet": set(), "limites_winsorizacao.parquet": set()}
KEYS = {"base_principal.parquet": ["company_id", "formation_date"], "base_gretl.csv": ["company_id", "formation_date"],
        "estado_empresa_data.parquet": ["company_id", "formation_date"], "limites_winsorizacao.parquet": ["variable", "signal_date", "scope", "population"]}
DICTIONARY_CHANGES = {"formation_date", "net_income_total_ttm", "filing_version", "signal_period_id"}


def read(p):
    return pl.read_csv(p, infer_schema_length=0) if p.suffix == ".csv" else pl.read_parquet(p)


def compare(name):
    a, b = read(A / name), read(B / name)
    key = KEYS[name]
    out = {"linhas": {"v15_1": a.height, "v15_2": b.height},
           "companhias": {"v15_1": a["company_id"].n_unique(), "v15_2": b["company_id"].n_unique()} if "company_id" in a.columns else None,
           "chaves_so_numa": a.select(key).join(b.select(key), on=key, how="anti").height
           + b.select(key).join(a.select(key), on=key, how="anti").height,
           "duplicadas": int(b.select(key).is_duplicated().sum()),
           "colunas_novas": sorted(set(b.columns) - set(a.columns)), "colunas_ausentes": sorted(set(a.columns) - set(b.columns))}
    j = a.join(b, on=key, suffix="__b", how="inner")
    diff = {}
    for c in [c for c in a.columns if c in b.columns and c not in key]:
        x, y = pl.col(c), pl.col(c + "__b")
        if a.schema[c] != b.schema[c]:
            x, y = x.cast(pl.String), y.cast(pl.String)
        d = (x != y).fill_null(True) & ~(x.is_null() & y.is_null())
        if a.schema[c] in (pl.Float64, pl.Float32) and a.schema[c] == b.schema[c]:
            d = d & ~((x - y).abs() <= 1e-12 * (1 + x.abs())).fill_null(False)
        n = j.filter(d).height
        if n:
            diff[c] = n
    out["celulas_diferentes"] = diff
    out["ok"] = not (out["chaves_so_numa"] or out["duplicadas"] or diff or out["colunas_ausentes"] or set(out["colunas_novas"]) != NEW[name])
    return out


def main():
    res = {name: compare(name) for name in NEW}
    da, db = (read(p / "dicionario.csv") for p in (A, B))
    changed = da.join(db, on="variable", suffix="__b").filter(
        pl.any_horizontal([(pl.col(c).fill_null("") != pl.col(c + "__b").fill_null("")) for c in ("definition", "formula", "unit", "limitation", "gretl_name")]))
    res["dicionario"] = {"entradas": {"v15_1": da.height, "v15_2": db.height}, "novas": sorted(set(db["variable"]) - set(da["variable"])),
                         "alteradas": sorted(changed["variable"].to_list()), "duplicadas": int(db["variable"].is_duplicated().sum())}
    res["dicionario"]["ok"] = (set(res["dicionario"]["novas"]) == NEW["base_principal.parquet"] and set(res["dicionario"]["alteradas"]) == DICTIONARY_CHANGES
                               and not res["dicionario"]["duplicadas"])
    sa, sb = (read(p / "sensibilidade.csv") for p in (A, B))
    col = sa.columns[0]
    res["cenarios"] = {"v15_1": sa.height, "v15_2": sb.height, "novos": sorted(set(sb[col]) - set(sa[col])), "retirados": sorted(set(sa[col]) - set(sb[col]))}
    common = sa.join(sb, on=col, suffix="__b")
    res["cenarios"]["comuns_diferentes"] = sorted(common.filter(pl.any_horizontal([pl.col(c) != pl.col(c + "__b") for c in sa.columns if c != col]))[col].to_list())
    res["cenarios"]["ok"] = (set(res["cenarios"]["novos"]) == {"sem_revisao_conhecida_nao_usada"} and not res["cenarios"]["retirados"]
                             and not res["cenarios"]["comuns_diferentes"])
    res["tudo_ok"] = all(v["ok"] for v in res.values() if isinstance(v, dict))
    res["code_sha256"] = compute_file_sha256(Path(__file__))
    (O / "trava_v15_2.json").write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf8")
    print(json.dumps(res, ensure_ascii=False))
    if not res["tudo_ok"]:
        raise SystemExit("a v15.2 difere da v15.1 além das marcas, do dicionário e dos cenários esperados (trava_v15_2.json)")


if __name__ == "__main__":
    main()
