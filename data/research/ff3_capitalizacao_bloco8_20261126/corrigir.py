"""Capitalização documental do Bloco 8 (26/11/2026): a da v17 com a curadoria estendida ao mês de 2026-09 (formação de 30/09/2026), pelo critério
da curadoria da v17. Decisão do pesquisador de 26/11/2026: o arquivo congelado da v17 vale para os sinais de 30/09, com a curadoria de setembro.

Executar da raiz: python data/research/ff3_capitalizacao_bloco8_20261126/corrigir.py
Origem: data/research/ff3_capitalizacao_v17_20261030/capitalizacao_documental_contemporanea.parquet (não é alterada; sha256 conferido).
Decisões: data/audits/bloco8_20261126/curadoria_capitalizacao/decisoes_setembro.csv (triagem em triagem_setembro.py) e decisoes_brisanet.csv
(decisão do pesquisador de 26/11/2026, Brisanet pela regra D1). Em cada linha `corrigir`, a linha mensal (company_id, ano_mes) passa de me_atual a
me_proposto em me_documental; em cada linha `anular`, me_documental fica nulo (valor sem documento até a data: NA, com causa). Como na v17, as
quantidades e o valor por classe ficam como o FF3 os leu.
Histórico: a primeira gravação (16915c59) tinha só a Schulz; a Tenda (campo_do_formulario_errado, nota 17.3 do ITR 2T26 baixado do RAD) e a Brisanet
entraram em 26/11/2026, na etapa 8.5.
Colunas de registro acrescentadas ao fim: me_documental_antes_bloco8 e correcao_bloco8.
Travas (SystemExit):
- sha256 da origem diferente;
- linha `corrigir` fora de 2026-09, sem documento entregue até 30/09/2026 ou com zip de outro sha256; linha `anular` sem evidência;
- linha mensal ausente ou repetida;
- me_documental diferente de me_atual;
- contagem por regra diferente de EXPECTED;
- coluna fora de me_documental e das de registro alterada, linha fora das decididas alterada ou ordem das linhas alterada.
Saídas: capitalizacao_documental_contemporanea.parquet, correcoes_capitalizacao_bloco8.csv e manifest.json. Idempotente.
"""
import json
from pathlib import Path

import polars as pl

from marketdata.utils.files import compute_file_sha256

ROOT = Path.cwd()
O = Path(__file__).resolve().parent
SRC = ROOT / "data/research/ff3_capitalizacao_v17_20261030/capitalizacao_documental_contemporanea.parquet"
SRC_SHA256 = "7bc1b0b9bcf424e9cd3e6e57a2617b5652cd48fbc2a217bcb25ea2bf54f4e29b"
DECISIONS = ROOT / "data/audits/bloco8_20261126/curadoria_capitalizacao/decisoes_setembro.csv"
DECISIONS_BRISANET = ROOT / "data/audits/bloco8_20261126/curadoria_capitalizacao/decisoes_brisanet.csv"
OUT, CSV, MANIFEST = O / "capitalizacao_documental_contemporanea.parquet", O / "correcoes_capitalizacao_bloco8.csv", O / "manifest.json"
MONTH, DATE = "2026-09", "2026-09-30"
EXPECTED = {"classe_pn_fora_da_soma": 1, "campo_do_formulario_errado": 1, "quantidade_anterior_a_reorganizacao": 1}
RECORD = ["me_documental_antes_bloco8", "correcao_bloco8"]
TOL = 1e-6


def build():
    if compute_file_sha256(SRC) != SRC_SHA256:
        raise SystemExit("origem com outro sha256")
    src = pl.read_parquet(SRC)
    dec = pl.concat([pl.read_csv(p, infer_schema_length=0) for p in (DECISIONS, DECISIONS_BRISANET)], how="diagonal").filter(pl.col("decisao").is_in(["corrigir", "anular"]))
    counts = dict(dec.group_by("regra").len().iter_rows())
    if counts != EXPECTED:
        raise SystemExit(f"contagem por regra {counts} != {EXPECTED}")
    for r in dec.iter_rows(named=True):
        if r["decisao"] == "anular":
            if not (r["evidencia"] or "").strip() or r["me_proposto"]:
                raise SystemExit(f"{r['company_id']}: anular sem evidência ou com valor proposto")
            continue
        if r["ano_mes"] != MONTH or not r["entrega"] or r["entrega"] > DATE:
            raise SystemExit(f"{r['company_id']}: fora de {MONTH} ou sem documento até {DATE}")
        if compute_file_sha256(ROOT / r["zip"]) != r["zip_sha256"]:
            raise SystemExit(f"{r['company_id']}: zip com outro sha256")
    fix = dec.select("company_id", "ano_mes", pl.lit("mensal").alias("finalidade"), pl.col("me_atual").cast(pl.Float64), pl.col("me_proposto").cast(pl.Float64), "regra",
                     (pl.col("decisao") == "anular").alias("anular"))
    out = src.with_row_index("_i").join(fix, on=["company_id", "ano_mes", "finalidade"], how="left")
    decided = pl.col("me_proposto").is_not_null() | pl.col("anular").fill_null(False)
    hit = out.filter(decided)
    if hit.height != fix.height:
        raise SystemExit("linha mensal ausente ou repetida")
    if ((hit["me_documental"] - hit["me_atual"]).abs() > TOL * hit["me_atual"].abs()).any():
        raise SystemExit("me_documental diferente de me_atual: a correção não casa")
    out = out.with_columns(
        pl.when(decided).then(pl.col("me_documental")).otherwise(None).alias("me_documental_antes_bloco8"),
        pl.when(decided).then(pl.col("regra")).otherwise(None).alias("correcao_bloco8"),
        pl.when(pl.col("anular").fill_null(False)).then(None).otherwise(pl.coalesce("me_proposto", "me_documental")).alias("me_documental")
    ).sort("_i").drop("_i", "me_atual", "me_proposto", "regra", "anular")
    out = out.select(*src.columns, *RECORD)
    same = out.select(src.columns).drop("me_documental").equals(src.drop("me_documental"))
    changed = out.with_row_index().filter(pl.col("me_documental").ne_missing(src["me_documental"]))
    if not same or changed.height != fix.height:
        raise SystemExit("alteração fora das linhas decididas")
    return out, changed.select("company_id", "ano_mes", "me_documental_antes_bloco8", "me_documental", "correcao_bloco8")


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
                                    "decisoes": {p.relative_to(ROOT).as_posix(): compute_file_sha256(p) for p in (DECISIONS, DECISIONS_BRISANET)},
                                    "linhas": out.height, "corrigidas": changed.height, "por_regra": EXPECTED,
                                    "saida_sha256": compute_file_sha256(OUT)}, ensure_ascii=False, indent=1) + "\n", encoding="utf8")
    print(changed)


if __name__ == "__main__":
    main()
