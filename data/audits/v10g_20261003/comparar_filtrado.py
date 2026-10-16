"""Compara as tabelas concatenadas de duas rodadas, restritas às mesmas companhias (as 277 dentro das 335 da v10g).

Executar da raiz:
  python data/audits/v10g_20261003/comparar_filtrado.py <pasta_rodada_a> <pasta_rodada_b> --saida <arquivo.json>
      [--empresas parquet_com_company_id] [--ignorar-colunas col ...]
<pasta_rodada_*> é a pasta de uma rodada (a que contém regeneracao/, reintegrado/ e lacunas/), por exemplo
C:/motor_execucoes/desempenho_20261003/pit_completa/pit e C:/motor_execucoes/v10g_20261003/pit.

As tabelas por companhia são comparadas por data/audits/desempenho_20261003/comparar_amostra.py. Aqui entram as tabelas
concatenadas, que numa rodada com mais companhias não podem ser iguais arquivo a arquivo: cada uma é filtrada às
companhias de --empresas (padrão: as que aparecem nos dois lados) e comparada linha a linha, primeiro na ordem gravada e,
se diferir, como conjunto de linhas (ordenando por todas as colunas). Colunas que só existem no lado B precisam estar
vazias nas linhas filtradas. Tabelas sem company_id (agregados das lacunas) ficam fora e são listadas.
As tabelas grandes (analytical_long) são lidas em blocos de companhias.
"""
import argparse
import json
from pathlib import Path

import polars as pl

FILES = ["regeneracao/analytical_long.parquet", "regeneracao/analytical_wide.parquet", "regeneracao/integration_recipe_changes.parquet",
         "regeneracao/basic/full_fundamentals.parquet", "regeneracao/legacy/full_fundamentals.parquet",
         "regeneracao/current/full_fundamentals.parquet", "regeneracao/individual/full_fundamentals.parquet",
         "reintegrado/analytical_long.parquet", "reintegrado/analytical_wide.parquet",
         "lacunas/celulas.parquet", "lacunas/operandos.parquet", "lacunas/sinalizacao_painel.parquet",
         "lacunas/taxonomia.parquet", "lacunas/resumo.parquet"]
CHUNK = 20


def same(a, b):
    if a.equals(b):
        return "identica"
    columns = [c for c, t in a.schema.items() if not t.is_nested()]
    if a.height == b.height and a.sort(columns, nulls_last=True).equals(b.sort(columns, nulls_last=True)):
        return "identica_fora_de_ordem"
    return "diferente"


def compare(path_a, path_b, companies, ignore):
    schema_a, schema_b = pl.read_parquet_schema(path_a), pl.read_parquet_schema(path_b)
    if "company_id" not in schema_a:
        return {"situacao": "agregado_sem_company_id"}
    cols_a = [c for c in schema_a if c not in ignore]
    extra = [c for c in schema_b if c not in schema_a and c not in ignore]
    missing = [c for c in cols_a if c not in schema_b]
    out = {"colunas_so_em_b": extra, "colunas_so_em_a": missing}
    if missing:
        out["situacao"] = "diferente"
        return out
    status, rows_a, rows_b, extra_nonnull, first_diff = [], 0, 0, 0, None
    for i in range(0, len(companies), CHUNK):
        chunk = companies[i:i + CHUNK]
        a = pl.scan_parquet(path_a).filter(pl.col("company_id").is_in(chunk)).select(cols_a).collect()
        b_full = pl.scan_parquet(path_b).filter(pl.col("company_id").is_in(chunk)).select(cols_a + extra).collect()
        if extra:
            extra_nonnull += int(b_full.select(pl.sum_horizontal(pl.col(extra).is_not_null())).sum().item())
        b = b_full.select(cols_a)
        rows_a, rows_b = rows_a + a.height, rows_b + b.height
        s = same(a, b.cast(a.schema) if b.schema != a.schema else b)
        status.append(s)
        if s == "diferente" and first_diff is None:
            first_diff = chunk
    out.update(linhas=[rows_a, rows_b], celulas_extras_preenchidas=extra_nonnull,
               situacao="diferente" if "diferente" in status or extra_nonnull else
               ("identica_fora_de_ordem" if "identica_fora_de_ordem" in status else "identica"))
    if first_diff:
        out["primeiro_bloco_diferente"] = first_diff
    return out


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("a")
    parser.add_argument("b")
    parser.add_argument("--saida", required=True)
    parser.add_argument("--empresas")
    parser.add_argument("--ignorar-colunas", nargs="*", default=[])
    args = parser.parse_args()
    a, b = Path(args.a), Path(args.b)
    if args.empresas:
        companies = sorted(pl.read_parquet(args.empresas)["company_id"].to_list())
    else:
        ids = lambda root: {p.stem for p in (root / "reintegrado/partitions").glob("*.parquet")} or {p.stem for p in (root / "regeneracao/integration_partitions").glob("*.parquet")}
        companies = sorted(ids(a) & ids(b))
    if not companies:  # sem partições num dos lados (a v10f perdeu as suas na limpeza de 04/10/2026 b), nada seria comparado
        raise SystemExit("nenhuma companhia comum: sem partições em um dos lados; use --empresas")
    result ={"a": str(a), "b": str(b), "empresas": len(companies), "ignoradas": args.ignorar_colunas, "tabelas": {}}
    for rel in FILES:
        pa, pb = a / rel, b / rel
        if not (pa.exists() and pb.exists()):
            if pa.exists() or pb.exists():
                result["tabelas"][rel] = {"situacao": "so_em_um_lado", "a": pa.exists(), "b": pb.exists()}
            continue
        result["tabelas"][rel] = compare(pa, pb, companies, set(args.ignorar_colunas))
        print(rel, result["tabelas"][rel]["situacao"], result["tabelas"][rel].get("linhas", ""), flush=True)
    bad = [k for k, v in result["tabelas"].items() if v["situacao"] in ("diferente", "so_em_um_lado")]
    result["identicas"] = not bad
    result["diferentes"] = bad
    Path(args.saida).write_text(json.dumps(result, ensure_ascii=False, indent=2), "utf8")
    print(json.dumps({"empresas": len(companies), "identicas": result["identicas"], "diferentes": bad}, ensure_ascii=False))


if __name__ == "__main__":
    main()
