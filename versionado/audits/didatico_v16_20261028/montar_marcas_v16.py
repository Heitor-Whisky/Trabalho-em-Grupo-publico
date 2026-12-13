"""Marcas por linha da base v16, refeitas camada por camada sobre a formação v16, a trilha PIT v16 e as revisões conhecidas v16:
1. as da v15 (data/audits/didatico_v15_20261025/montar_marcas_v15.py: v12.4 fixas, v14, v14.1 e as de capitalização da v15), como a
   v15.1 fez sobre as dela; as linhas fora da tabela fixa da v12.4 (as da Rumo Logística) ficam false nas marcas da v12.4, como desde a v14;
2. as da v15.2 (formacao_2011 e revisao_conhecida_nao_usada, de revisoes_conhecidas_por_linha_v16.csv);
3. a da v15.3 (capitalizacao_corrigida pela capitalização v15.3; a trava de 39 linhas em 11 companhias da v15.3 vale igual);
4. v16: janela_apos_cancelamento_registro verdadeira nas formações da Rumo Logística depois do cancelamento do registro na CVM
   (19/12/2016), a regra da marca (a linha da Smiles S.A. original em 2017-06-30 é o outro caso).
Trava contra as marcas da v15.3, que a base v15.5 lê: as chaves são as da v15.3 mais as formações da Rumo Logística; formacao_2011 e as
de capitalização iguais nas linhas da v15.3; qualquer outra marca que muda só em companhia com mudança documentada no release-panel v16
(allowed_changes) ou, nas marcas de sinal de mercado, numa sucessora da correção 5.
Executar da raiz, depois de revisoes_conhecidas_v16.py: python data/audits/didatico_v16_20261028/montar_marcas_v16.py
Saídas: marcas_v16.csv e resumo_marcas_v16.json nesta pasta.
"""
import json

import polars as pl

from _v16 import FORMATION, O, PIT, RELEASE, ROOT, RUMO, RUMO_CANCELLATION, load

FK = ["company_id", "formation_date"]
V153 = ROOT / "data/audits/didatico_v15_3_20261027/marcas_v15_3.csv"
SUCCESSORS = {"BR_CVM_023264", "BR_CVM_023574", "BR_CVM_018970", "BR_CVM_017450"}
FIXED = ["formacao_2011", "capitalizacao_pos_documento", "capitalizacao_direitos_economicos", "capitalizacao_corrigida", "capitalizacao_restrita",
         "capitalizacao_unit", "capitalizacao_unit_alupar", "capitalizacao_quantidade_documental"]
MARKET = {"sinal_mercado_ajustado"}


def layer_v15():
    M = load("data/audits/didatico_v15_20261025/montar_marcas_v15.py")
    M.O, M.FORMATION, M.PIT = O, FORMATION, PIT
    M.main()  # marcas_v15.csv / resumo_marcas_v15.json in this folder
    marks = pl.read_csv(O / "marcas_v15.csv", infer_schema_length=0)
    summary = json.loads((O / "resumo_marcas_v15.json").read_text("utf8"))
    (O / "marcas_v15.csv").unlink()
    (O / "resumo_marcas_v15.json").unlink()
    return marks, summary


def layer_v15_2(marks):
    hits = (pl.read_csv(O / "revisoes_conhecidas_por_linha_v16.csv", infer_schema_length=0).select(FK).unique()
            .with_columns(pl.lit("true").alias("revisao_conhecida_nao_usada")))
    if hits.join(marks, on=FK, how="anti").height:
        raise SystemExit("revisão conhecida fora da tabela de marcas")
    return marks.join(hits, on=FK, how="left").with_columns(
        pl.when(pl.col("formation_date").str.starts_with("2011")).then(pl.lit("true")).otherwise(pl.lit("false")).alias("formacao_2011"),
        pl.col("revisao_conhecida_nao_usada").fill_null("false"))


def layer_v15_3(marks):
    M = load("data/audits/didatico_v15_3_20261027/montar_marcas_v15_3.py")
    marks.write_csv(O / "_marcas_v16_camada_v15_2.csv")
    M.SRC, M.O = O / "_marcas_v16_camada_v15_2.csv", O
    try:
        M.main()  # marcas_v15_3.csv / resumo_marcas_v15_3.json in this folder
    finally:
        (O / "_marcas_v16_camada_v15_2.csv").unlink()
    out = pl.read_csv(O / "marcas_v15_3.csv", infer_schema_length=0)
    summary = json.loads((O / "resumo_marcas_v15_3.json").read_text("utf8"))
    (O / "marcas_v15_3.csv").unlink()
    (O / "resumo_marcas_v15_3.json").unlink()
    return out, summary


def main():
    marks, s15 = layer_v15()
    marks = layer_v15_2(marks)
    marks, s153 = layer_v15_3(marks)
    after = (pl.col("company_id") == RUMO) & (pl.col("formation_date") > RUMO_CANCELLATION)
    marks = marks.with_columns(pl.when(after).then(pl.lit("true")).otherwise(pl.col("janela_apos_cancelamento_registro"))
                               .alias("janela_apos_cancelamento_registro"))
    old = pl.read_csv(V153, infer_schema_length=0)
    if marks.columns != old.columns:
        raise SystemExit(f"colunas das marcas diferentes das da v15.3: {set(marks.columns) ^ set(old.columns)}")
    formation = pl.read_parquet(FORMATION, columns=FK).with_columns(pl.col("formation_date").cast(pl.String).str.slice(0, 10))
    rumo = formation.filter(pl.col("company_id") == RUMO)
    expected = pl.concat([old.select(FK), rumo]).sort(FK)
    if not marks.select(FK).sort(FK).equals(expected):
        raise SystemExit("chaves das marcas diferentes das da v15.3 mais as formações da Rumo Logística")
    allowed = set(json.loads(RELEASE.read_text("utf8"))["allowed_changes"])
    j = old.join(marks, on=FK, suffix="__v16")
    changes, bad = {}, []
    for c in [c for c in old.columns if c not in FK]:
        d = j.filter(pl.col(c) != pl.col(c + "__v16"))
        if not d.height:
            continue
        changes[c] = {"linhas": d.height, "companhias": d["company_id"].n_unique()}
        ok = (pl.col("company_id").is_in(sorted(SUCCESSORS))) if c in MARKET else pl.col("company_id").is_in(sorted(allowed))
        if c in FIXED:
            ok = pl.lit(False)
        bad += [f"{c}|{r[0]}|{r[1]}" for r in d.filter(~ok).select(FK).rows()]
    marks.sort(FK).write_csv(O / "marcas_v16.csv")
    flags = [c for c in marks.columns if c not in FK]
    res = {"linhas": marks.height, "linhas_v15_3": old.height, "linhas_rumo": rumo.height,
           "marcas_da_rumo": {c: int((marks.filter(pl.col("company_id") == RUMO)[c] == "true").sum()) for c in flags},
           "mudancas_nas_linhas_da_v15_3": changes, "sem_causa": bad[:50],
           "camada_v15": {k: v for k, v in s15.items() if k not in ("inputs", "code_sha256")}, "camada_v15_3": {k: v for k, v in s153.items() if k != "linhas_marcadas"}}
    (O / "resumo_marcas_v16.json").write_text(json.dumps(res, ensure_ascii=False, indent=1, default=str), encoding="utf8", newline="\n")
    print(json.dumps({k: v for k, v in res.items() if not k.startswith("camada")}, ensure_ascii=False, default=str))
    if bad:
        raise SystemExit(f"{len(bad)} marcas mudam sem causa (resumo_marcas_v16.json)")


if __name__ == "__main__":
    main()
