"""Marcas por linha da base v16.2: as camadas da v16 (data/audits/didatico_v16_20261028/montar_marcas_v16.py: v15, v15.2, v15.3 e a
marca janela_apos_cancelamento_registro da Rumo Logística) sobre a formação v16.2, a trilha PIT v16.2 e as revisões conhecidas v16.2.
Trava contra as marcas da v16.1, que a base v16.1 lê: as mesmas chaves; formacao_2011 e as de capitalização iguais; qualquer outra marca que
muda só em companhia com mudança documentada no release-panel v16.2 (allowed_changes); nenhuma marca de sinal de mercado muda.
Executar da raiz, depois de revisoes_conhecidas_v16_2.py: python data/audits/didatico_v16_2_20261030/montar_marcas_v16_2.py
Saídas: marcas_v16_2.csv e resumo_marcas_v16_2.json nesta pasta.
"""
import json

import polars as pl

from _v16_2 import D161, FORMATION, O, PIT, RELEASE, RUMO, RUMO_CANCELLATION, load

K = load("data/audits/didatico_v16_20261028/montar_marcas_v16.py")
K.O, K.FORMATION, K.PIT = O, FORMATION, PIT
FK = K.FK
OLD = D161 / "marcas_v16_1.csv"


def layer_v15_2(marks):
    """The v16 layer, reading this folder's known revisions (v16.2)."""
    hits = (pl.read_csv(O / "revisoes_conhecidas_por_linha_v16_2.csv", infer_schema_length=0).select(FK).unique()
            .with_columns(pl.lit("true").alias("revisao_conhecida_nao_usada")))
    if hits.join(marks, on=FK, how="anti").height:
        raise SystemExit("revisão conhecida fora da tabela de marcas")
    return marks.join(hits, on=FK, how="left").with_columns(
        pl.when(pl.col("formation_date").str.starts_with("2011")).then(pl.lit("true")).otherwise(pl.lit("false")).alias("formacao_2011"),
        pl.col("revisao_conhecida_nao_usada").fill_null("false"))


def main():
    marks, s15 = K.layer_v15()
    marks = layer_v15_2(marks)
    marks, s153 = K.layer_v15_3(marks)
    after = (pl.col("company_id") == RUMO) & (pl.col("formation_date") > RUMO_CANCELLATION)
    marks = marks.with_columns(pl.when(after).then(pl.lit("true")).otherwise(pl.col("janela_apos_cancelamento_registro"))
                               .alias("janela_apos_cancelamento_registro"))
    old = pl.read_csv(OLD, infer_schema_length=0)
    if marks.columns != old.columns:
        raise SystemExit(f"colunas das marcas diferentes das da v16.1: {set(marks.columns) ^ set(old.columns)}")
    if not marks.select(FK).sort(FK).equals(old.select(FK).sort(FK)):
        raise SystemExit("chaves das marcas diferentes das da v16.1")
    allowed = set(json.loads(RELEASE.read_text("utf8"))["allowed_changes"])
    j = old.join(marks, on=FK, suffix="__v16_2")
    changes, bad = {}, []
    for c in [c for c in old.columns if c not in FK]:
        d = j.filter(pl.col(c) != pl.col(c + "__v16_2"))
        if not d.height:
            continue
        changes[c] = {"linhas": d.height, "companhias": sorted(d["company_id"].unique().to_list())}
        ok = pl.lit(False) if c in K.FIXED or c in K.MARKET else pl.col("company_id").is_in(sorted(allowed))
        bad += [f"{c}|{r[0]}|{r[1]}" for r in d.filter(~ok).select(FK).rows()]
    marks.sort(FK).write_csv(O / "marcas_v16_2.csv")
    res = {"linhas": marks.height, "linhas_v16_1": old.height, "mudancas_nas_linhas_da_v16_1": changes, "sem_causa": bad[:50],
           "camada_v15": {k: v for k, v in s15.items() if k not in ("inputs", "code_sha256")},
           "camada_v15_3": {k: v for k, v in s153.items() if k != "linhas_marcadas"}}
    (O / "resumo_marcas_v16_2.json").write_text(json.dumps(res, ensure_ascii=False, indent=1, default=str), encoding="utf8", newline="\n")
    print(json.dumps({k: v for k, v in res.items() if not k.startswith("camada")}, ensure_ascii=False, default=str))
    if bad:
        raise SystemExit(f"{len(bad)} marcas mudam sem causa (resumo_marcas_v16_2.json)")


if __name__ == "__main__":
    main()
