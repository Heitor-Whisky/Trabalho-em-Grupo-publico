"""E9g, passo 5: separa os zeros desmentidos (passo 2) em dois tipos, pelo bloco do documento comparativo (documento, demonstração, escopo, janela):
- bloco_todo_zero: todas as linhas do bloco são zero (comparativo não apresentado, o caso da E9b: 020540 2010-12 e 023140 2012-12);
- linha_isolada: o bloco tem outras linhas diferentes de zero (reclassificação na reapresentação, por exemplo a conta que mudou de código).
E as células do painel (passo 3, reclassificadas como no passo 4) por tipo. Saída: e9g_blocos.json. Uso: python e9g_5_blocos.py <trilha> <saida>"""
import json, sys
from pathlib import Path
import polars as pl
c = pl.col
trilha, saida = Path(sys.argv[1]), Path(sys.argv[2])
B = ["document_id", "statement_type", "consolidated", "start_date", "end_date"]
res = {}
for visao, suf in (("pit", ""), ("restated", "_reapresentado")):
    scans = [pl.scan_parquet(trilha / "insumos" / f"{n}_candidate_accounts_v17{suf}.parquet").select(B + ["canonical_id", "analytic_value", "equity_column", "account_code"])
             for n in ("basic", "current", "legacy")]
    z = pl.read_parquet(saida / f"e9g_zeros_{visao}.parquet")
    des = z.filter(c("confirmacao") == "desmentido")
    blocos = (pl.concat(scans).filter(c("equity_column").is_null() | (c("equity_column") == "")).filter(~c("account_code").str.starts_with("3.99"))
              .unique("canonical_id").join(des.lazy().select(B).unique(), on=B, how="semi", nulls_equal=True)
              .group_by(B).agg((c("analytic_value") != 0).sum().alias("nao_zero")).collect())
    des = des.join(blocos, on=B, how="left", nulls_equal=True).with_columns(
        pl.when(c("nao_zero") == 0).then(pl.lit("bloco_todo_zero")).otherwise(pl.lit("linha_isolada")).alias("tipo_bloco"))
    tipo = dict(des.select("canonical_id", "tipo_bloco").iter_rows())
    d = pl.read_parquet(saida / f"e9g_celulas_{visao}.parquet").with_columns(
        c("zeros").list.eval(pl.element().replace_strict(tipo, default=None)).list.drop_nulls().alias("t")).filter(c("t").list.len() > 0)
    d = d.with_columns(pl.when(c("t").list.contains("bloco_todo_zero")).then(pl.lit("bloco_todo_zero")).otherwise(pl.lit("linha_isolada")).alias("tipo_bloco"))
    tz = d.filter(c("tipo_bloco") == "bloco_todo_zero")
    tz.select("company_id", "reference_date", "knowledge_date", "variable", "value", "formula", "controle_existente_marcou").write_csv(saida / f"e9g_bloco_todo_zero_{visao}.csv")
    res[visao] = {"zeros_desmentidos": dict(des.group_by("tipo_bloco").len().iter_rows()),
                  "documentos_bloco_todo_zero": des.filter(c("tipo_bloco") == "bloco_todo_zero")["document_id"].n_unique(),
                  "companhias_bloco_todo_zero": des.filter(c("tipo_bloco") == "bloco_todo_zero")["company_id"].n_unique(),
                  "blocos_todo_zero_por_demonstracao": dict(sorted(des.filter(c("tipo_bloco") == "bloco_todo_zero").unique(B).group_by("statement_type").len().iter_rows())),
                  "celulas_por_tipo": dict(d.group_by("tipo_bloco").len().iter_rows()),
                  "celulas_bloco_todo_zero_companhias": tz["company_id"].n_unique(),
                  "celulas_bloco_todo_zero_valor_numerico": tz.filter(c("value").is_not_null()).height,
                  "celulas_bloco_todo_zero_ja_marcadas": int(tz["controle_existente_marcou"].sum()),
                  "celulas_bloco_todo_zero_por_companhia": dict(tz.group_by("company_id").len().sort("len", descending=True).head(25).iter_rows()),
                  "celulas_bloco_todo_zero_por_variavel": dict(tz.group_by("variable").len().sort("len", descending=True).head(12).iter_rows())}
    print(visao, json.dumps(res[visao], ensure_ascii=False))
(saida / "e9g_blocos.json").write_text(json.dumps(res, ensure_ascii=False, indent=1), "utf8")
