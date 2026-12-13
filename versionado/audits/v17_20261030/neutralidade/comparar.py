"""Lock de neutralidade da Fase 1 da v17: compara cada reconstrução com a v16.2 entregue.

Executar da raiz: python data/audits/v17_20261030/neutralidade/comparar.py formacao|pit|estimacao
Colunas iguais, chaves iguais e valores dentro da tolerância: 1e-12 relativa e 1e-14 absoluta na formação (ruído de regressão medido na fase 2
da v16); exatos no PIT; 1e-7 relativa na estimação (a MKL varia nos últimos dígitos entre execuções do mesmo código).
Saída: comparacao_<etapa>.json. Termina com erro se algo divergir.
"""
import json
import sys
from pathlib import Path

import polars as pl

O = Path(__file__).resolve().parent
KEYS_FORMACAO = {"painel_formacao.parquet": ["company_id", "formation_date"], "demonstracoes_anteriores.parquet": None, "retornos_formacao.parquet": None}


def difere(x, y, rel, abso):
    if x.dtype.is_float() or y.dtype.is_float():
        d = pl.DataFrame({"a": x.cast(pl.Float64), "b": y.cast(pl.Float64)})
        A, B = pl.col("a"), pl.col("b")
        finitos = A.is_finite().fill_null(False) & B.is_finite().fill_null(False)
        grande = ((A - B).abs() > pl.max_horizontal(A.abs(), B.abs()) * rel + abso).fill_null(False)
        return d.select((A.is_null() != B.is_null()) | (A.is_nan().fill_null(False) != B.is_nan().fill_null(False)) | (finitos & grande)).to_series()
    return (x.cast(pl.String, strict=False).fill_null("\0") != y.cast(pl.String, strict=False).fill_null("\0")) if not isinstance(x.dtype, pl.List) else (x != y).fill_null(x.is_null() != y.is_null())


def tabela(a, b, key, rel, abso):
    res = {"linhas": [a.height, b.height], "colunas_so_a": [c for c in a.columns if c not in b.columns], "colunas_so_b": [c for c in b.columns if c not in a.columns]}
    res["tipos"] = {c: [str(a.schema[c]), str(b.schema[c])] for c in a.columns if c in b.columns and a.schema[c] != b.schema[c]}
    if a.height != b.height:
        return res | {"ok": False}
    k = key or [c for c in a.columns if a[c].dtype in (pl.String,) or a[c].dtype.is_temporal()][:6]
    a, b = a.sort(k), b.sort(k)
    res["chaves_iguais"] = a.select(k).equals(b.select(k))
    dif = {}
    for c in [c for c in a.columns if c in b.columns]:
        n = int(difere(a[c], b[c], rel, abso).sum())
        if n:
            dif[c] = n
    res["celulas_diferentes"] = dif
    res["ok"] = not (res["colunas_so_a"] or res["colunas_so_b"] or res["tipos"] or dif or not res["chaves_iguais"])
    return res


def formacao():
    A, B = Path("data/audits/formacao_v16_2_20261030/resultado"), O / "formacao"
    return {n: tabela(pl.read_parquet(A / n), pl.read_parquet(B / n), k, 1e-12, 1e-14) for n, k in KEYS_FORMACAO.items()}


def pit():
    B = pl.read_parquet("C:/motor_execucoes/v17_neutro/pit/reintegrado/analytical_wide.parquet")
    ids = B["company_id"].unique().to_list()
    A = pl.scan_parquet("data/audits/v16_2_20261030/pit/reintegrado/analytical_wide.parquet").filter(pl.col("company_id").is_in(ids)).collect()
    return {"companhias": len(ids), "wide": tabela(A, B, ["company_id", "reference_date"], 0.0, 0.0)}


def estimacao():
    A, B = Path("data/audits/estimacao_v16_2_20261030/v16_2"), O / "estimacao"
    out = {}
    for rel in sorted(p.relative_to(A).as_posix() for p in A.rglob("*.csv")):
        a, b = pl.read_csv(A / rel, infer_schema_length=20000), pl.read_csv(B / rel, infer_schema_length=20000)
        out[rel] = tabela(a, b, [c for c in a.columns if a[c].dtype == pl.String], 1e-7, 1e-12)
    return out


def main():
    etapa = sys.argv[1]
    res = {"formacao": formacao, "pit": pit, "estimacao": estimacao}[etapa]()
    (O / f"comparacao_{etapa}.json").write_text(json.dumps(res, ensure_ascii=False, indent=1, default=str), encoding="utf8")
    print(json.dumps(res, ensure_ascii=False, default=str)[:2500])
    falhas = [k for k, v in res.items() if isinstance(v, dict) and not v.get("ok")]
    if falhas:
        raise SystemExit(f"diferença em {falhas}")


if __name__ == "__main__":
    main()
