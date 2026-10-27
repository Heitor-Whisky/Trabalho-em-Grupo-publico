"""Marcas por linha da base v15.3: as da v15.2 (data/audits/didatico_v15_2_20261026/marcas_v15_2.csv), com capitalizacao_corrigida
também verdadeira nas linhas cujo valor de mercado vem de um mês corrigido na capitalização v15.3
(data/research/ff3_capitalizacao_v15_3_20261027/correcoes_capitalizacao_v15_3.csv: quantidade fora por potência de 10).

Executar da raiz, depois do corrigir.py da capitalização v15.3: python data/audits/didatico_v15_3_20261027/montar_marcas_v15_3.py
O valor de mercado da formação é o do mês da data de formação (marketdata.services.market_signals.market_value), por isso a linha é
marcada quando (companhia, ano e mês da formação) está no CSV. A marca é a mesma da v12.3 (erro de escala com evidência; cenário
sem_capitalizacao_corrigida, cap_fixed no Gretl): nenhuma coluna nova, nenhuma linha excluída. Travas: o CSV tem o sha256 do manifesto da
capitalização v15.3; as chaves e as outras colunas ficam iguais; as linhas novas são as esperadas (39 da tabela de marcas, 11 companhias;
8 delas na base v15.2). Saídas: marcas_v15_3.csv e resumo_marcas_v15_3.json nesta pasta.
"""
import json
from pathlib import Path

import polars as pl

from marketdata.utils.files import compute_file_sha256

ROOT = Path.cwd()
O = Path(__file__).resolve().parent
SRC = ROOT / "data/audits/didatico_v15_2_20261026/marcas_v15_2.csv"
CAP = ROOT / "data/research/ff3_capitalizacao_v15_3_20261027"
LOG = CAP / "correcoes_capitalizacao_v15_3.csv"
FK = ["company_id", "formation_date"]
EXPECTED_ROWS, EXPECTED_COMPANIES = 39, 11


def main():
    manifest = json.loads((CAP / "manifest.json").read_text("utf8"))
    if compute_file_sha256(LOG) != manifest["saida_sha256"][LOG.name]:
        raise SystemExit("correções da capitalização v15.3 diferentes das do manifesto (sha256)")
    m = pl.read_csv(SRC, infer_schema_length=0)
    log = pl.read_csv(LOG, infer_schema_length=0)
    if set(log["tipo"]) != {"escala_potencia_10"}:
        raise SystemExit(f"tipo de correção inesperado: {set(log['tipo'])}")
    months = log.select("company_id", "ano_mes").unique().with_columns(pl.lit(True).alias("_corrigido"))
    j = m.with_columns(pl.col("formation_date").str.slice(0, 7).alias("ano_mes")).join(months, on=["company_id", "ano_mes"], how="left")
    hit = j.filter(pl.col("_corrigido").fill_null(False))
    out = j.with_columns(pl.when(pl.col("_corrigido")).then(pl.lit("true")).otherwise(pl.col("capitalizacao_corrigida"))
                         .alias("capitalizacao_corrigida")).drop("ano_mes", "_corrigido")
    if out.height != m.height or out.columns != m.columns or not out.select(FK).equals(m.select(FK)):
        raise SystemExit("chaves ou colunas das marcas mudaram")
    if not out.drop("capitalizacao_corrigida").equals(m.drop("capitalizacao_corrigida")):
        raise SystemExit("marca diferente de capitalizacao_corrigida alterada")
    if hit.height != EXPECTED_ROWS or hit["company_id"].n_unique() != EXPECTED_COMPANIES:
        raise SystemExit(f"linhas marcadas pela capitalização v15.3: {hit.height} ({hit['company_id'].n_unique()} companhias), "
                         f"esperadas {EXPECTED_ROWS} ({EXPECTED_COMPANIES})")
    out.write_csv(O / "marcas_v15_3.csv")
    res = {"linhas": out.height, "capitalizacao_corrigida_v15_2": int((m["capitalizacao_corrigida"] == "true").sum()),
           "capitalizacao_corrigida_v15_3": int((out["capitalizacao_corrigida"] == "true").sum()),
           "marcadas_pela_capitalizacao_v15_3": hit.height, "ja_marcadas_na_v15_2": int((hit["capitalizacao_corrigida"] == "true").sum()),
           "companhias": sorted(hit["company_id"].unique().to_list()), "linhas_marcadas": [f"{c}|{d}" for c, d in hit.select(FK).sort(FK).rows()]}
    (O / "resumo_marcas_v15_3.json").write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf8", newline="\n")  # the same bytes on Windows and Linux
    print(json.dumps({k: v for k, v in res.items() if k != "linhas_marcadas"}, ensure_ascii=False))


if __name__ == "__main__":
    main()
