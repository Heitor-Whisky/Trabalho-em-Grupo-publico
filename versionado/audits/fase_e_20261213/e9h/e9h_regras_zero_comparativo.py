"""E9h (fase E, 14/12/2026): as regras do zero do comparativo desmentido pelo próprio período, geradas das linhas liberadas, só leitura.

Decisões do pesquisador de 14/12/2026 ("NA sem confirmação própria" e "Só o bloco todo zerado"); regra em versionado/live/zero_comparativo.json,
código em marketdata/live/zero_comparativo.py. Lê todas as versões liberadas (accounting_released, em data/ e em versionado/), acha os blocos
comparativos todo zero que o documento do próprio período desmente e grava, na pasta de saída:
- e9h_linhas.csv: uma linha por linha zero do bloco, com o documento do próprio período;
- e9h_regras_propostas.json: as regras curadas (formato de versionado/live/regras_curadas.json), sem as linhas que já têm regra;
- e9h_resumo.json: contagens (blocos, linhas, documentos, companhias, por demonstração e escopo) e o cruzamento com os blocos da E9g
  (e9g_bloco_todo_zero_restated.csv, quando dado).

Uso, com MARKETDATA_ROOT na pasta do projeto, pelo conferir (uma por vez, teto 4 GB):
    python -m marketdata conferir --esperar --teto 4 versionado/audits/fase_e_20261213/e9h/e9h_regras_zero_comparativo.py <saida> [<e9g_bloco_todo_zero_restated.csv>]
"""
import json
import sys
from pathlib import Path

import polars as pl

from marketdata.live import vintage, zero_comparativo as zc
from marketdata.utils.paths import project_root

BUCKETS = 16
PATTERNS = ("data/research/round*/**/accounting_released/*.parquet", "versionado/research/round*/**/accounting_released/*.parquet")


def released(root: Path) -> list:
    found = {}
    for pattern in PATTERNS:
        for path in sorted(root.glob(pattern)):
            found.setdefault(path.relative_to(root).as_posix().split("/", 1)[1], path)  # the same file in data/ and versionado/ counts once
    return [found[k] for k in sorted(found)]


def main(argv: list) -> None:
    root = project_root()
    out = Path(argv[0])
    out.mkdir(parents=True, exist_ok=True)
    rule = zc.settings(root)
    if rule is None:
        raise SystemExit(f"falta {zc.RULE}")
    paths = released(root)
    print(f"accounting_released: {len(paths)} arquivos")
    for path in paths:
        missing = [c for c in zc.COLUMNS if c not in pl.scan_parquet(path).collect_schema().names()]
        if missing:
            raise SystemExit(f"{path}: faltam {missing}")
    # by buckets of companies, so that the rows of all versions of a company are together and the memory stays under the 4 GB of the conferir
    founds, read = [], 0
    for bucket in range(BUCKETS):
        parts = [pl.scan_parquet(path).filter(pl.col("statement_type").is_in(rule["statements"]) & (pl.col("company_id").hash(7) % BUCKETS == bucket))
                 .select(zc.COLUMNS).with_columns(pl.col("document_id").cast(pl.String), pl.col("filing_version").cast(pl.Int64)).collect() for path in paths]
        rows = pl.concat(parts, how="vertical_relaxed").unique("canonical_id", keep="first", maintain_order=True)
        read += rows.height
        if rows.height:
            founds.append(zc.contradicted(rows, rule))
        print(f"lote {bucket + 1}/{BUCKETS}: {rows.height} linhas, {founds[-1].height if rows.height else 0} zeros desmentidos", flush=True)
        del rows, parts
    found = pl.concat(founds, how="vertical_relaxed")
    found.drop([c for c in found.columns if found[c].dtype == pl.List]).write_csv(out / "e9h_linhas.csv")
    ruled = {r["match"].get("canonical_id") for r in vintage.release_catalog(root)["rules"]}
    review = f"{rule['version'][-8:-4]}-{rule['version'][-4:-2]}-{rule['version'][-2:]}"  # the date of the rule, not of the day (review of PR 104, B3)
    rules = zc.rules(found, rule, review, ruled)
    (out / "e9h_regras_propostas.json").write_text(json.dumps({"version": rule["version"], "rules": rules}, ensure_ascii=False, indent=1), encoding="utf8")
    blocks = found.unique(["company_id", "document_id", "filing_version", "statement_type", "consolidated", "currency", "start_date", "end_date", "exercise_order"])
    summary = {"arquivos": len(paths), "linhas_lidas": read, "blocos": blocks.height, "linhas_zero": found.height,
               "documentos": found.select("document_id", "filing_version").unique().height, "companhias": found["company_id"].n_unique(),
               "regras_novas": len(rules), "linhas_ja_com_regra": found.filter(pl.col("canonical_id").is_in(list(ruled))).height,
               "linhas_nao_disponiveis": found.filter(pl.col("quality_status") != "available").height,
               "blocos_so_por_arredondamento": blocks.filter(pl.col("so_arredondamento")).height,
               "linhas_so_por_arredondamento": found.filter(pl.col("so_arredondamento")).height,
               "por_demonstracao_escopo": {f"{s} {'consolidado' if c else 'individual'}": n for s, c, n in
                                           blocks.group_by("statement_type", "consolidated").len().sort("statement_type", "consolidated").iter_rows()},
               "por_companhia": dict(found.group_by("company_id").len().sort("len", descending=True).iter_rows())}
    if len(argv) > 1:
        e9g = pl.read_csv(argv[1], infer_schema_length=0)
        summary["e9g"] = {"colunas": e9g.columns, "linhas": e9g.height,
                          "companhias_e9g": sorted(e9g["company_id"].unique().to_list()) if "company_id" in e9g.columns else None,
                          "companhias_so_e9g": sorted(set(e9g["company_id"]) - set(found["company_id"])) if "company_id" in e9g.columns else None,
                          "companhias_so_e9h": sorted(set(found["company_id"]) - set(e9g["company_id"])) if "company_id" in e9g.columns else None}
    (out / "e9h_resumo.json").write_text(json.dumps(summary, ensure_ascii=False, indent=1), encoding="utf8")
    print(json.dumps({k: v for k, v in summary.items() if k != "por_companhia"}, ensure_ascii=False))


if __name__ == "__main__":
    main(sys.argv[1:])
