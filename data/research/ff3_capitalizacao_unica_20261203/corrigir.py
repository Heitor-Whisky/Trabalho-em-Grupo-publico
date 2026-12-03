"""Capitalização única da base viva (plano de melhorias de 28/11/2026, combinada com o pesquisador em 29/11/2026): a capitalização da auditoria de
28/11/2026 com as decisões de quantidade de ações tomadas depois dela, numa só passada, por regra igual para todas as companhias.

Executar da raiz: python data/research/ff3_capitalizacao_unica_20261203/corrigir.py [--parte A]
Origem: data/research/ff3_capitalizacao_auditoria_20261128/capitalizacao_documental_contemporanea.parquet (não é alterada; sha256 conferido).

Partes:
- A, erros provados de 2011 a 2019 e das linhas vizinhas (data/audits/capital_2011_2019_20261129/revisao_36.csv, veredito erro_provado; os vereditos
  foram conferidos por revisao/scripts/decidir.py contra os documentos baixados da CVM, com as regras escolhidas pelo pesquisador em 29 e 30/11/2026:
  ata como prova, linha vazia ganha valor quando provado, tesouraria pela data de posição). Na linha mensal (company_id, ano_mes da formação),
  me_documental passa de valor_de_mercado_antes a valor_de_mercado_depois. Linha sem preço continua vazia (Renova, 31/12/2012 e 31/03/2013).
  base_certa e sem_prova não mudam nada.
- B, o recuo do valor de mercado até 12/2010 com os FREs de 2010 a 2012, e C, a regra da escala de preço que contradiz o capital: entram quando as
  regras pendentes forem decididas (data/audits/capitalizacao_unica_20261203/LEIA_ME.md). Sem elas, o script grava só com --parte A, numa pasta
  de rascunho, e a capitalização única não é publicada.

Só a linha mensal muda: a formação lê apenas finalidade == "mensal" (marketdata/services/market_signals.py). As quantidades e o valor por classe
ficam como o FF3 os leu, como na v17, no Bloco 8 e na auditoria.
Colunas de registro acrescentadas ao fim: me_documental_antes_unica e correcao_unica (a parte e o veredito).
Travas (SystemExit): sha256 da origem ou da decisão diferente; linha decidida sem documento ou sha256; linha mensal ausente ou repetida;
me_documental da origem diferente de valor_de_mercado_antes (vazio só com vazio); contagem diferente de EXPECTED; alteração fora das linhas
decididas ou em outra coluna; ordem das linhas alterada.
Saídas: capitalizacao_documental_contemporanea.parquet, correcoes_capitalizacao_unica.csv e manifest.json. Idempotente.
"""
import argparse
import json
from pathlib import Path

import polars as pl

from marketdata.utils.files import compute_file_sha256

ROOT = Path.cwd()
O = Path(__file__).resolve().parent
SRC = ROOT / "data/research/ff3_capitalizacao_auditoria_20261128/capitalizacao_documental_contemporanea.parquet"
SRC_SHA256 = "2b6d4b36bde2e7245874dba6d037b4d86efb5a97da4d8dd5e2b07eec0fa7246e"
REVIEW = ROOT / "data/audits/capital_2011_2019_20261129/revisao_36.csv"
REVIEW_SHA256 = "054e415e8219fec1a27bf1b2f186d75182902f5809dac1899e53488c2790de4c"
PARTS = ("A",)  # B e C entram quando decididas
# Parte A: (antes, depois) por tipo de mudança
EXPECTED = {"A": {"valor_para_valor": 119, "vazio_para_valor": 5, "vazio_continua_vazio": 2}}
RECORD = ["me_documental_antes_unica", "correcao_unica"]
TOL = 1e-6
KEY = ["company_id", "ano_mes", "finalidade"]


def part_a() -> pl.DataFrame:
    if compute_file_sha256(REVIEW) != REVIEW_SHA256:
        raise SystemExit("revisao_36.csv com outro sha256")
    r = pl.read_csv(REVIEW, infer_schema_length=0).filter(pl.col("veredito") == "erro_provado")
    for x in r.iter_rows(named=True):
        if not (x["documentos"] or "").strip() or not (x["sha256"] or "").strip() or not (x["motivo"] or "").strip():
            raise SystemExit(f"{x['company_id']} {x['formacao']}: erro provado sem documento, sha256 ou motivo")
    return r.select("company_id", pl.col("formacao").str.slice(0, 7).alias("ano_mes"), pl.lit("mensal").alias("finalidade"),
                    pl.col("valor_de_mercado_antes").cast(pl.Float64).alias("@antes"), pl.col("valor_de_mercado_depois").cast(pl.Float64).alias("@depois"),
                    pl.lit("A:erro_provado").alias("@correcao"))


def kind(before: pl.Expr, after: pl.Expr) -> pl.Expr:
    return (pl.when(before.is_null() & after.is_null()).then(pl.lit("vazio_continua_vazio")).when(before.is_null()).then(pl.lit("vazio_para_valor"))
            .when(after.is_null()).then(pl.lit("valor_para_vazio")).otherwise(pl.lit("valor_para_valor")))


def build(parts=PARTS):
    if compute_file_sha256(SRC) != SRC_SHA256:
        raise SystemExit("origem com outro sha256")
    src = pl.read_parquet(SRC)
    makers = {"A": part_a}
    fix = pl.concat([makers[p]() for p in parts])
    if fix.select(KEY).is_duplicated().any():
        raise SystemExit("linha decidida em mais de uma parte")
    for p in parts:
        got = dict(fix.filter(pl.col("@correcao").str.starts_with(p + ":")).group_by(kind(pl.col("@antes"), pl.col("@depois"))).len().iter_rows())
        if got != EXPECTED[p]:
            raise SystemExit(f"parte {p}: contagem {got} != {EXPECTED[p]}")
    out = src.with_row_index("_i").join(fix, on=KEY, how="left")
    decided = pl.col("@correcao").is_not_null()
    hit = out.filter(decided)
    if hit.height != fix.height or out.height != src.height:
        raise SystemExit("linha mensal ausente ou repetida")
    both = hit.filter(pl.col("me_documental").is_not_null() | pl.col("@antes").is_not_null())
    if both["me_documental"].null_count() or both["@antes"].null_count() or ((both["me_documental"] - both["@antes"]).abs() > TOL * both["@antes"].abs()).any():
        raise SystemExit("me_documental da origem diferente do valor antes da decisão: a correção não casa")
    out = out.with_columns(pl.when(decided).then(pl.col("me_documental")).otherwise(None).alias("me_documental_antes_unica"),
                           pl.col("@correcao").alias("correcao_unica"),
                           pl.when(decided).then(pl.col("@depois")).otherwise(pl.col("me_documental")).alias("me_documental")).sort("_i")
    out = out.select(*src.columns, *RECORD)
    same = out.select(src.columns).drop("me_documental").equals(src.drop("me_documental"))
    changed = out.filter(pl.col("me_documental").ne_missing(src["me_documental"]))
    if not same or changed.height != fix.filter(pl.col("@antes").ne_missing(pl.col("@depois"))).height:
        raise SystemExit("alteração fora das linhas decididas")
    record = (out.filter(pl.col("correcao_unica").is_not_null())
              .select("company_id", "ano_mes", "me_documental_antes_unica", "me_documental", "correcao_unica",
                      kind(pl.col("me_documental_antes_unica"), pl.col("me_documental")).alias("mudanca")))
    return out, record


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--parte", action="append", choices=PARTS)
    a = ap.parse_args()
    parts = tuple(a.parte or PARTS)
    out_dir = O if parts == PARTS and PARTS == ("A", "B", "C") else O / ("rascunho_" + "".join(parts))
    out, record = build(parts)
    path = out_dir / "capitalizacao_documental_contemporanea.parquet"
    if path.exists() and pl.read_parquet(path).equals(out):
        print("já gravado, igual ao recalculado")
        return
    if path.exists():
        raise SystemExit("saída existente diferente do recalculado")
    out_dir.mkdir(exist_ok=True)
    out.write_parquet(path, compression="zstd")
    record.write_csv(out_dir / "correcoes_capitalizacao_unica.csv")
    (out_dir / "manifest.json").write_text(json.dumps({
        "origem": SRC.relative_to(ROOT).as_posix(), "origem_sha256": SRC_SHA256, "partes": list(parts),
        "decisoes": {REVIEW.relative_to(ROOT).as_posix(): REVIEW_SHA256}, "linhas": out.height, "decididas": record.height,
        "por_parte_e_mudanca": {f"{c}|{k}": n for c, k, n in record.group_by("correcao_unica", "mudanca").len().sort("correcao_unica", "mudanca").iter_rows()},
        "saida_sha256": compute_file_sha256(path)}, ensure_ascii=False, indent=1) + "\n", encoding="utf8")
    print(record)


if __name__ == "__main__":
    main()
