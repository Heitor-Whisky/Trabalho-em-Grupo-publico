"""Capitalização documental depois da auditoria de 28/11/2026: a do Bloco 8 com as decisões de quantidade de ações da auditoria.
Decisão do pesquisador de 28/11/2026: a v17 fica como está, com errata, e a correção entra só na base viva, por regra igual para todas as companhias.

Executar da raiz: python data/research/ff3_capitalizacao_auditoria_20261128/corrigir.py
Origem: data/research/ff3_capitalizacao_bloco8_20261126/capitalizacao_documental_contemporanea.parquet (não é alterada; sha256 conferido).
Decisões: data/audits/auditoria_20261128/curadoria_capitalizacao/decisoes_quantidade.csv (triagem e conferência em triagem_quantidade.py) e
data/audits/auditoria_20261128/documentos/decisoes_documentos.csv (as linhas que esperavam documento, com os documentos da CVM baixados em
28/11/2026; conferência em decisoes_documentos.py). Na mesma linha, a decisão do segundo arquivo substitui a do primeiro (a MBRF3 de 30/09/2025
passa de anular a corrigir).
Em cada linha `corrigir`, a linha mensal (company_id, ano_mes) passa de me_atual a me_proposto em me_documental; em cada linha `anular`,
me_documental fica nulo (valor sem documento até a data: NA, com causa). As linhas `manter` não mudam nada. Como na v17 e no Bloco 8, as
quantidades e o valor por classe ficam como o FF3 os leu.
Colunas de registro acrescentadas ao fim: me_documental_antes_auditoria e correcao_auditoria.
Travas (SystemExit):
- sha256 da origem diferente;
- linha `corrigir` sem documento entregue até a formação ou com zip de outro sha256 (o zip é conferido quando está na pasta; na ausência, vale o
  sha256 registrado nas decisões, que tem de ser o esperado em ZIPS de triagem_quantidade.py); linha `anular` sem evidência ou com valor proposto;
- linha mensal ausente ou repetida;
- me_documental diferente de me_atual;
- contagem por regra diferente de EXPECTED;
- coluna fora de me_documental e das de registro alterada, linha fora das decididas alterada ou ordem das linhas alterada.
Saídas: capitalizacao_documental_contemporanea.parquet, correcoes_capitalizacao_auditoria.csv e manifest.json. Idempotente.
"""
import json
from pathlib import Path

import polars as pl

from marketdata.utils.files import compute_file_sha256

ROOT = Path.cwd()
O = Path(__file__).resolve().parent
SRC = ROOT / "data/research/ff3_capitalizacao_bloco8_20261126/capitalizacao_documental_contemporanea.parquet"
SRC_SHA256 = "4c3a08361abf6162e7ea3acf01b14e3613b53f729ed88ae681edf2752352eb4e"
DECISIONS = [ROOT / "data/audits/auditoria_20261128/curadoria_capitalizacao/decisoes_quantidade.csv",
             ROOT / "data/audits/auditoria_20261128/documentos/decisoes_documentos.csv"]
OUT, CSV, MANIFEST = O / "capitalizacao_documental_contemporanea.parquet", O / "correcoes_capitalizacao_auditoria.csv", O / "manifest.json"
EXPECTED = {"fre_defasado": 5, "campo_do_formulario_errado": 2, "evento_ja_contido_no_documento": 6, "fluxo_ja_contido_no_documento": 4,
            "documento_mais_novo_ignorado": 5}
RECORD = ["me_documental_antes_auditoria", "correcao_auditoria"]
TOL = 1e-6


def build():
    if compute_file_sha256(SRC) != SRC_SHA256:
        raise SystemExit("origem com outro sha256")
    src = pl.read_parquet(SRC)
    first, second = (pl.read_csv(p, infer_schema_length=0).filter(pl.col("decisao").is_in(["corrigir", "anular"])) for p in DECISIONS)
    dec = pl.concat([first.join(second, on=["company_id", "ano_mes"], how="anti"), second.select(first.columns)])
    counts = dict(dec.group_by("regra").len().iter_rows())
    if counts != EXPECTED:
        raise SystemExit(f"contagem por regra {counts} != {EXPECTED}")
    for r in dec.iter_rows(named=True):
        if not (r["evidencia"] or "").strip() or not r["entrega"] or r["entrega"] > r["formacao"]:
            raise SystemExit(f"{r['company_id']} {r['formacao']}: sem evidência ou sem documento entregue até a formação")
        if (r["decisao"] == "anular") == bool(r["me_proposto"]):
            raise SystemExit(f"{r['company_id']} {r['formacao']}: corrigir sem valor proposto ou anular com valor proposto")
        if (ROOT / r["zip"]).exists() and compute_file_sha256(ROOT / r["zip"]) != r["zip_sha256"]:
            raise SystemExit(f"{r['company_id']} {r['formacao']}: zip com outro sha256")
    fix = dec.select("company_id", "ano_mes", pl.lit("mensal").alias("finalidade"), pl.col("me_atual").cast(pl.Float64), pl.col("me_proposto").cast(pl.Float64), "regra",
                     (pl.col("decisao") == "anular").alias("anular"))
    out = src.with_row_index("_i").join(fix, on=["company_id", "ano_mes", "finalidade"], how="left")
    decided = pl.col("regra").is_not_null()
    hit = out.filter(decided)
    if hit.height != fix.height or out.height != src.height:
        raise SystemExit("linha mensal ausente ou repetida")
    if ((hit["me_documental"] - hit["me_atual"]).abs() > TOL * hit["me_atual"].abs()).any() or hit["me_documental"].null_count():
        raise SystemExit("me_documental diferente de me_atual: a correção não casa")
    out = out.with_columns(
        pl.when(decided).then(pl.col("me_documental")).otherwise(None).alias("me_documental_antes_auditoria"),
        pl.when(decided).then(pl.col("regra")).otherwise(None).alias("correcao_auditoria"),
        pl.when(pl.col("anular").fill_null(False)).then(None).otherwise(pl.coalesce("me_proposto", "me_documental")).alias("me_documental")
    ).sort("_i").drop("_i", "me_atual", "me_proposto", "regra", "anular")
    out = out.select(*src.columns, *RECORD)
    same = out.select(src.columns).drop("me_documental").equals(src.drop("me_documental"))
    changed = out.with_row_index().filter(pl.col("me_documental").ne_missing(src["me_documental"]))
    if not same or changed.height != fix.height:
        raise SystemExit("alteração fora das linhas decididas")
    return out, changed.select("company_id", "ano_mes", "me_documental_antes_auditoria", "me_documental", "correcao_auditoria")


def main():
    out, changed = build()
    if OUT.exists() and pl.read_parquet(OUT).equals(out):
        print("já gravado, igual ao recalculado")
        return
    if OUT.exists():
        raise SystemExit("saída existente diferente do recalculado")
    out.write_parquet(OUT, compression="zstd")
    changed.write_csv(CSV)
    MANIFEST.write_text(json.dumps({"origem": SRC.relative_to(ROOT).as_posix(), "origem_sha256": SRC_SHA256,
                                    "decisoes": {p.relative_to(ROOT).as_posix(): compute_file_sha256(p) for p in DECISIONS},
                                    "linhas": out.height, "corrigidas": changed.height, "por_regra": EXPECTED,
                                    "saida_sha256": compute_file_sha256(OUT)}, ensure_ascii=False, indent=1) + "\n", encoding="utf8")
    print(changed)


if __name__ == "__main__":
    main()
