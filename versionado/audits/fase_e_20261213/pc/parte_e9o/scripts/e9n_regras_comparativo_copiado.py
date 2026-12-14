"""E9n (fase E, 14/12/2026): as regras do comparativo copiado de um saldo posterior, geradas das linhas liberadas, só leitura.

Decisão do pesquisador de 14/12/2026 20:59 UTC ("Recusar a cópia (NA)", depois da E9m da 003174); regra em versionado/live/comparativo_copiado.json,
código em marketdata/live/comparativo_copiado.py. Lê todas as versões liberadas (accounting_released, em data/ e em versionado/), acha os balanços
comparativos consolidados idênticos ao saldo de uma data posterior e grava, na pasta de saída:
- e9n_linhas.csv: uma linha por linha do bloco, com o saldo posterior copiado, para todo bloco com pelo menos 1 conta diferente de zero
  (coluna ``na_regra``: o bloco alcança o min_accounts da regra);
- e9n_regras_propostas.json: as regras curadas (formato de versionado/live/regras_curadas.json) dos blocos na regra, sem as linhas que já têm regra;
- e9n_resumo.json: contagens (blocos, linhas, documentos, companhias; blocos por número de contas diferentes de zero, para ver o efeito do mínimo).

Uso, com MARKETDATA_ROOT na pasta do projeto, pelo conferir (uma por vez, teto 4 GB):
    python -m marketdata conferir --esperar --teto 4 versionado/audits/fase_e_20261213/e9n/e9n_regras_comparativo_copiado.py <saida>
"""
import json
import sys
from pathlib import Path

import polars as pl

from marketdata.live import comparativo_copiado as cc, vintage
from marketdata.utils.paths import project_root

BUCKETS = 64  # E9n: 16 passed the 4 GB of the conferir (4,79 GB); the cut is by company, so the result does not change
PATTERNS = ("data/research/round*/**/accounting_released/*.parquet", "versionado/research/round*/**/accounting_released/*.parquet")
BLOCK = cc.BLOCK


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
    rule = cc.settings(root)
    if rule is None:
        raise SystemExit(f"falta {cc.RULE}")
    wide = rule | {"min_accounts": 1}  # every copied block, for the count by number of accounts; the rules keep the rule's minimum
    paths = released(root)
    print(f"accounting_released: {len(paths)} arquivos")
    founds, read = [], 0
    for bucket in range(BUCKETS):
        parts = [pl.scan_parquet(path).filter(pl.col("statement_type").is_in(rule["statements"]) & (pl.col("company_id").hash(7) % BUCKETS == bucket))
                 .select(cc.COLUMNS).with_columns(pl.col("document_id").cast(pl.String), pl.col("filing_version").cast(pl.Int64)).collect() for path in paths]
        rows = pl.concat(parts, how="vertical_relaxed").unique("canonical_id", keep="first", maintain_order=True)
        read += rows.height
        if rows.height:
            founds.append(cc.copied(rows, wide))
        print(f"lote {bucket + 1}/{BUCKETS}: {rows.height} linhas, {founds[-1].height if rows.height else 0} linhas copiadas", flush=True)
        del rows, parts
    found = pl.concat(founds, how="vertical_relaxed").with_columns((pl.col("bloco_contas_nao_zero") >= rule["min_accounts"]).alias("na_regra"))
    found.drop([c for c in found.columns if found[c].dtype == pl.List]).write_csv(out / "e9n_linhas.csv")
    ruled = {r["match"].get("canonical_id") for r in vintage.release_catalog(root)["rules"]}
    review = f"{rule['version'][-8:-4]}-{rule['version'][-4:-2]}-{rule['version'][-2:]}"
    inside = found.filter(pl.col("na_regra"))
    rules = cc.rules(inside, rule, review, ruled)
    (out / "e9n_regras_propostas.json").write_text(json.dumps({"version": rule["version"], "rules": rules}, ensure_ascii=False, indent=1), encoding="utf8")
    blocks = found.unique(BLOCK)
    summary = {"arquivos": len(paths), "linhas_lidas": read, "min_accounts": rule["min_accounts"],
               "blocos_por_contas_nao_zero": {str(n): k for n, k in blocks.group_by("bloco_contas_nao_zero").len().sort("bloco_contas_nao_zero").iter_rows()},
               "na_regra": {"blocos": inside.unique(BLOCK).height, "linhas": inside.height, "companhias": inside["company_id"].n_unique(),
                            "documentos": inside.select("document_id", "filing_version").unique().height, "regras_novas": len(rules),
                            "linhas_ja_com_regra": inside.filter(pl.col("canonical_id").is_in(list(ruled))).height,
                            "por_companhia": dict(inside.group_by("company_id").len().sort("len", descending=True).iter_rows()),
                            "distancia_meses": dict(inside.unique(BLOCK).with_columns(
                                ((pl.col("posterior_data").str.to_date() - pl.col("end_date").str.to_date()).dt.total_days() // 30).alias("meses"))
                                .group_by("meses").len().sort("meses").iter_rows())}}
    (out / "e9n_resumo.json").write_text(json.dumps(summary, ensure_ascii=False, indent=1, default=str), encoding="utf8")
    print(json.dumps(summary, ensure_ascii=False, indent=1, default=str))


if __name__ == "__main__":
    main(sys.argv[1:])
