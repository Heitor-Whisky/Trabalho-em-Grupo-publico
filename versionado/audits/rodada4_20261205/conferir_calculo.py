"""Passo 4b (leitura pesada, uma de cada vez): a trilha completa da rodada4 contra a da rodada3, célula a célula, nas duas visões, com o calculation_json que o release não
publica. Grava conferencia_calculo.json e painel/calculo_<visão>.csv (as células cujo valor ou cujo conteúdo do cálculo mudou).

Executar da raiz, depois da rodada e de conferir_painel.py: python data/audits/rodada4_20261205/conferir_calculo.py [--lote 4]
O mecanismo: desde 05/12/2026 o preparo grava as linhas novas ordenadas, e o motor lista as contas do calculation_json na ordem em que as lê. A rodada3 foi preparada antes,
então nas companhias com documento novo o texto do cálculo pode mudar uma vez, só de ordem, sem mudar o valor. Classes de cada célula (comum.calc_change):
- igual; so_ordem (as mesmas listas noutra ordem); so_identidade (também campos de hash ou de versão do contrato: a versão da trava das quebras entra no hash da convenção do
  TTM de toda linha); conteudo (o resto).
Uma célula cujo valor mudou (a 1e-9 relativo, com piso 1, como rules.differs) tem de ser coberta pela regra da rodada4 (rules.attach_cells: variável direta numa chave de
exceção, ou derivada com a fonte mudada na mesma data ou nos meses da regra; revenue_ttm_yoy segue revenue_ttm, como na base da rodada3). Uma célula com conteudo novo e o
mesmo valor só passa numa chave de exceção ou, se for derivada, coberta pela regra: uma variável direta (revenue_ttm, round7__revenue_ttm) só numa chave de exceção, porque
rules.attach dá a regra a toda célula de variável direta. A trilha também compara result_available_from e component_documents (TRAIL_FIELDS, quando os dois lados os
têm): uma mudança neles sem mudança de valor segue a regra do conteudo novo. Chave só num lado, valor mudado sem a regra ou conteudo fora dela: inesperada, e a cadeia
para.
Lotes pequenos de companhias (padrão 4): o texto do cálculo é a maior parte da trilha.
"""
import argparse
import json
import sys

import polars as pl

from comum import (CELL, NEW_EXCEPTIONS, O, OLD_RUN, ROOT, RULE_FILE, RUN, approved, approved_preflight, calc_change, require_snapshot, write_json)

VIEWS = {"pit": "pit/reintegrado/analytical_long.parquet", "restated": "restated/reintegrado/analytical_long.parquet"}
LINEAGE_DERIVED = {"revenue_ttm_yoy": {"fontes": ["revenue_ttm"], "meses": [0, 12]}}
KEYS = {(e["company_id"], e["reference_date"]) for e in NEW_EXCEPTIONS}
TRAIL_FIELDS = ("result_available_from", "component_documents")  # campos da trilha que o painel não publica e que a base lê (disponibilidade e documentos)


def trail_text(schema: dict) -> list:
    """Os campos da trilha (``schema``: nome -> tipo) como texto comparável: uma lista ordenada e unida, uma data no dia."""
    out = []
    for c, dtype in schema.items():
        if isinstance(dtype, pl.List):
            out.append(pl.col(c).cast(pl.List(pl.String)).list.sort().list.join("|").alias(c))
        else:
            out.append(pl.col(c).cast(pl.String).str.slice(0, 10).alias(c))
    return out


def value_moved(a: pl.Expr, b: pl.Expr) -> pl.Expr:
    x, y = a.cast(pl.Float64, strict=False), b.cast(pl.Float64, strict=False)
    return (x.is_null() != y.is_null()) | ((x - y).abs() > 1e-9 * pl.max_horizontal(x.abs(), y.abs(), pl.lit(1.0))).fill_null(False)


def classify(old: pl.DataFrame, new: pl.DataFrame, rules: list) -> pl.DataFrame:
    """As células de um lote que mudaram, com a classe do cálculo, se o valor mudou, e a regra que cobre."""
    from marketdata.live import rules as rule_files

    j = old.with_columns(pl.lit(True).alias("@a")).join(new.with_columns(pl.lit(True).alias("@b")), on=CELL, how="full", coalesce=True, suffix="@novo")
    side = pl.col("@a").is_null() | pl.col("@b").is_null()
    trail = [c for c in TRAIL_FIELDS if c in old.columns and c in new.columns]
    moved_trail = pl.any_horizontal([pl.col(c).ne_missing(pl.col(f"{c}@novo")) for c in trail]) if trail else pl.lit(False)
    j = j.with_columns(value_moved(pl.col("value"), pl.col("value@novo")).alias("mudou_valor"),
                       pl.col("calculation_json").ne_missing(pl.col("calculation_json@novo")).alias("@texto"), moved_trail.alias("mudou_trilha"))
    d = j.filter(pl.col("mudou_valor") | pl.col("@texto") | pl.col("mudou_trilha") | side)
    if not d.height:
        return d.select(*CELL, "mudou_valor", "mudou_trilha").with_columns(pl.lit(None, pl.String).alias("calculo"), pl.lit(None, pl.String).alias("regra"),
                                                                          pl.lit(False).alias("@lado"))
    kinds = [calc_change(a, b) for a, b in zip(d["calculation_json"].to_list(), d["calculation_json@novo"].to_list())]
    d = d.with_columns(pl.Series("calculo", kinds, dtype=pl.String), side.alias("@lado"))
    sources = d.filter("mudou_valor").select(*CELL)
    marked = rule_files.attach_cells(d.select(CELL).unique(), rules, sources)
    return d.join(marked, on=CELL, how="left").select(*CELL, "value", "value@novo", "mudou_valor", "mudou_trilha", "calculo", "regra", "@lado")


def verdict(d: pl.DataFrame, direct=("revenue_ttm", "round7__revenue_ttm")) -> pl.DataFrame:
    """esperada ou inesperada. Uma variável direta da regra (``direct``) só muda de valor, de conteudo ou de trilha numa chave de exceção (rules.attach dá a regra a toda
    célula de variável direta, então a regra sozinha não a cobre); uma derivada, onde a regra a cobre (fonte mudada) ou numa chave de exceção."""
    keys = pl.DataFrame([{"company_id": c, "reference_date": r} for c, r in sorted(KEYS)], schema={"company_id": pl.String, "reference_date": pl.String})
    d = d.join(keys.with_columns(pl.lit(True).alias("@chave")), on=["company_id", "reference_date"], how="left").with_columns(pl.col("@chave").fill_null(False))
    if "mudou_trilha" not in d.columns:
        d = d.with_columns(pl.lit(False).alias("mudou_trilha"))
    is_direct = pl.col("variable").is_in(list(direct))
    covered = pl.col("@chave") | (pl.col("regra").is_not_null() & ~is_direct)
    ok = ~pl.col("@lado") & pl.when(pl.col("mudou_valor")).then(
        pl.col("regra").is_not_null() & (pl.col("@chave") | ~is_direct)).otherwise(
        (pl.col("calculo").is_in(["igual", "so_ordem", "so_identidade"]) & ~pl.col("mudou_trilha"))
        | ((pl.col("calculo") == "conteudo") | pl.col("mudou_trilha")) & covered)
    return d.with_columns(pl.when(ok).then(pl.lit("esperada")).otherwise(pl.lit("inesperada")).alias("situacao"))


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--lote", type=int, default=4)
    args = parser.parse_args()
    approved_preflight()
    approved("conferencia_painel.json")
    require_snapshot()
    from marketdata.live import rules as rule_files

    rule = rule_files.load([RULE_FILE], ROOT)[0]
    rules = [{**rule, "derivadas": {**rule.get("derivadas", {}), **LINEAGE_DERIVED}}]
    res, out = {}, O / "painel"
    out.mkdir(exist_ok=True)
    for view, tail in VIEWS.items():
        a, b = OLD_RUN / tail, RUN / tail
        schema_a, schema_b = pl.read_parquet_schema(a), pl.read_parquet_schema(b)
        trail = [c for c in TRAIL_FIELDS if c in schema_a and c in schema_b]
        columns = [*CELL, "value", "calculation_json", *trail]
        companies = sorted(set(pl.scan_parquet(a).select("company_id").unique().collect()["company_id"].to_list())
                           | set(pl.scan_parquet(b).select("company_id").unique().collect()["company_id"].to_list()))
        found, cells = [], 0
        for start in range(0, len(companies), args.lote):
            part = companies[start:start + args.lote]
            read = lambda p, s: (pl.scan_parquet(p).select(columns).filter(pl.col("company_id").is_in(part))
                              .with_columns(pl.col("reference_date").cast(pl.String).str.slice(0, 10), pl.col("value").cast(pl.String), *trail_text({c: s[c] for c in trail})).collect())
            old, new = read(a, schema_a), read(b, schema_b)
            cells += max(old.height, new.height)
            d = classify(old, new, rules)
            if d.height:
                found.append(verdict(d, tuple(rule["variaveis"])).drop("@lado", "@chave"))
            print(f"{view}: {min(start + args.lote, len(companies))}/{len(companies)} companhias", flush=True)
        table = pl.concat(found) if found else pl.DataFrame(schema={**{c: pl.String for c in CELL}, "situacao": pl.String})
        table.write_csv(out / f"calculo_{view}.csv")
        bad = table.filter(pl.col("situacao") == "inesperada") if table.height else table
        # Fora das chaves, uma variável direta com conteudo ou trilha novos e o mesmo valor é inesperada (verdict); contada à parte para o pesquisador ver o tamanho.
        direct_outside = (table.filter(pl.col("variable").is_in(list(rule["variaveis"])) & ~pl.col("mudou_valor") & (pl.col("situacao") == "inesperada")
                                       & ((pl.col("calculo") == "conteudo") | pl.col("mudou_trilha")))
                          if table.height else table)
        res[view] = {"celulas": cells, "mudadas": table.height, "campos_da_trilha_comparados": trail,
                     "trilha_mudou_sem_valor": table.filter(pl.col("mudou_trilha") & ~pl.col("mudou_valor")).height if table.height else 0,
                     "direta_com_conteudo_novo_fora_das_chaves": direct_outside.height,
                     "por_calculo_e_valor": ({f"{c}|valor_mudou={v}": n for c, v, n in table.group_by("calculo", "mudou_valor").len().sort("calculo", "mudou_valor").iter_rows()}
                                             if table.height else {}),
                     "companhias_so_ordem": table.filter(pl.col("calculo") == "so_ordem")["company_id"].n_unique() if table.height else 0,
                     "inesperadas": bad.height, "exemplos": bad.head(30).rows() if bad.height else [], "ok": bad.height == 0}
    require_snapshot()
    res["tudo_ok"] = all(v["ok"] for v in res.values() if isinstance(v, dict))
    write_json(O / "conferencia_calculo.json", res)
    print(json.dumps({k: {x: y for x, y in v.items() if x != "exemplos"} for k, v in res.items() if isinstance(v, dict)}, ensure_ascii=False, default=str))
    if not res["tudo_ok"]:
        sys.exit("a trilha da rodada4 difere da rodada3 além da ordem e da regra: veja conferencia_calculo.json e painel/calculo_*.csv")


if __name__ == "__main__":
    main()
