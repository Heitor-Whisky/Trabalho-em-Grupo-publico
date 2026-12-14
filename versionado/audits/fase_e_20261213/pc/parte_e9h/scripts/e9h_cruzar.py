"""E9h, cruzamento por documento com a E9g (pedido (e) e (f) do coordenador, 14/12/2026).

Blocos da E9g: zeros comparativos desmentidos da visão reapresentada (e9g_zeros_restated.parquet) cujo bloco (documento, demonstração, escopo,
janela) tem todas as linhas candidatas do dicionário iguais a zero, recalculado como no passo 5 da E9g. Blocos da E9h: e9h_linhas.csv
(demonstração inteira das linhas liberadas, versão mais recente do próprio período entregue até o comparativo). Para cada bloco de um lado só,
lê as linhas liberadas do bloco e do próprio período e dá a causa:
- so_e9g: linha_nao_zero_fora_do_dicionario (o bloco inteiro tem conta não zero que o dicionário não usa); proprio_mais_recente_confirma_zero
  (a versão mais recente do próprio período entregue até o comparativo não tem valor não zero nas contas do bloco); proprio_entregue_depois;
  bloco_ausente_nas_liberadas;
- so_e9h: contas_do_dicionario_confirmadas (a E9g só olhou a mesma conta, e nas contas do dicionário o próprio período também é zero ou não
  tem a conta); fora_dos_insumos_rodada5 (companhia ou documento fora dos insumos da rodada5); outra.
Rodar duas vezes (a 1ª grava e9g_blocos_todo_zero.parquet). Uso: python e9h_cruzar.py <trilha_rodada5> <dir_e9g> <dir_e9h> <saida>"""
import json, sys
from pathlib import Path
import polars as pl
from marketdata.live import zero_comparativo as zc
from marketdata.utils.paths import project_root
c = pl.col
trilha, e9g_dir, e9h_dir, saida = (Path(a) for a in sys.argv[1:5])
B = ["document_id", "statement_type", "consolidated", "start_date", "end_date"]
# blocos da E9g
z = pl.read_parquet(e9g_dir / "e9g_zeros_restated.parquet")
cache = saida / "e9g_blocos_todo_zero.parquet"  # 1ª chamada: só os blocos da E9g (os insumos e as linhas liberadas juntos passam de 4 GB)
des = z.filter(c("confirmacao") == "desmentido")
scans = [pl.scan_parquet(trilha / "insumos" / f"{n}_candidate_accounts_v17_reapresentado.parquet").select(B + ["canonical_id", "analytic_value", "equity_column", "account_code"])
         for n in ("basic", "current", "legacy")]
blk = None if cache.exists() else (pl.concat(scans).filter(c("equity_column").is_null() | (c("equity_column") == "")).filter(~c("account_code").str.starts_with("3.99"))
       .unique("canonical_id").join(des.lazy().select(B).unique(), on=B, how="semi", nulls_equal=True)
       .group_by(B).agg((c("analytic_value") != 0).sum().alias("nao_zero")).collect())
g = pl.read_parquet(cache) if cache.exists() else None
if g is None:
  g = (des.join(blk.filter(c("nao_zero") == 0), on=B, how="semi", nulls_equal=True)
     .group_by(["company_id"] + B).agg(c("account_code").unique().sort().alias("contas_e9g"), c("valor_proprio").first(), c("documentos_proprios").first()))
  g.write_parquet(cache)
  print("blocos da E9g:", g.height, "; rode de novo para o cruzamento")
  sys.exit()
del blk
h = pl.read_csv(e9h_dir / "e9h_linhas.csv", infer_schema_length=0).with_columns(c("consolidated") == "true", c("so_arredondamento") == "true")
h = h.with_columns(*[pl.when(c(x) == "").then(None).otherwise(c(x)).alias(x) for x in ("start_date",)])
hb = h.group_by(["company_id"] + B).agg(c("filing_version").first(), c("bloco_linhas").first(), c("proprio_documento").first(), c("proprio_versao").first(),
                                        c("proprio_entrega").first(), c("proprio_conta").first(), c("proprio_valor").first(), c("so_arredondamento").first(),
                                        c("account_code").n_unique().alias("linhas_zero"))
K = ["company_id"] + B
both = g.join(hb, on=K, how="semi", nulls_equal=True)
so_g = g.join(hb, on=K, how="anti", nulls_equal=True)
so_h = hb.join(g, on=K, how="anti", nulls_equal=True)
# linhas liberadas dos documentos de um lado só e dos próprios períodos
docs = set(so_g["document_id"]) | set(so_h["document_id"])
cias = set(so_g["company_id"]) | set(so_h["company_id"])
root = project_root()
paths = {}
for pat in ("data/research/round*/**/accounting_released/*.parquet", "versionado/research/round*/**/accounting_released/*.parquet"):
    for p in sorted(root.glob(pat)):
        paths.setdefault(p.relative_to(root).as_posix().split("/", 1)[1], p)
parts = [pl.scan_parquet(p).filter(c("company_id").is_in(sorted(cias))).select(zc.COLUMNS + (["account_name"] if "account_name" in pl.scan_parquet(p).collect_schema().names() else []))
         .with_columns(c("document_id").cast(pl.String), c("filing_version").cast(pl.Int64)).collect() for p in paths.values()]
rel = pl.concat(parts, how="diagonal_relaxed").unique("canonical_id")
rel = rel.with_columns(*[c(x).cast(pl.String).str.slice(0, 10) for x in ("start_date", "end_date", "reference_date", "filing_date")], c("analytic_value").cast(pl.Float64))
money = rel.filter(c("equity_column").fill_null("").eq("") & ~c("account_code").str.starts_with("3.99") & c("analytic_value").is_not_null())
ins = pl.concat([pl.scan_parquet(trilha / "insumos" / f"{n}_candidate_accounts_v17_reapresentado.parquet").select("company_id", "document_id") for n in ("basic", "current", "legacy")]).unique().collect()
out_g, out_h = [], []
for r in so_g.iter_rows(named=True):
    bl = money.filter((c("document_id") == r["document_id"]) & (c("statement_type") == r["statement_type"]) & (c("consolidated") == r["consolidated"])
                      & (c("end_date") == r["end_date"]) & (c("exercise_order") != "ÚLTIMO")
                      & ((c("start_date") == r["start_date"]) if r["start_date"] else c("start_date").is_null()))
    bl = bl.filter(c("filing_version") == bl["filing_version"].max()) if bl.height else bl
    nz = bl.filter(c("analytic_value") != 0)
    own = money.filter((c("company_id") == r["company_id"]) & (c("statement_type") == r["statement_type"]) & (c("consolidated") == r["consolidated"])
                       & (c("end_date") == r["end_date"]) & (c("reference_date") == r["end_date"]) & (c("exercise_order") == "ÚLTIMO")
                       & ((c("start_date") == r["start_date"]) if r["start_date"] else c("start_date").is_null()))
    entrega = bl["filing_date"].max() if bl.height else None
    own_ok = own.filter(c("filing_date") <= entrega) if entrega else own.head(0)
    if own_ok.height:
        last = own_ok.sort("filing_date", "filing_version").tail(1).select("document_id", "filing_version").row(0)
        own_last = own_ok.filter((c("document_id") == last[0]) & (c("filing_version") == last[1]) & c("account_code").is_in(bl["account_code"].to_list()))
    else:
        own_last = own.head(0)
    if not bl.height:
        causa = "bloco_ausente_nas_liberadas"
    elif nz.height:
        causa = "linha_nao_zero_fora_do_dicionario"
    elif not own_ok.height:
        causa = "proprio_entregue_depois" if own.height else "proprio_ausente_nas_liberadas"
    elif not own_last.filter(c("analytic_value") != 0).height:
        causa = "proprio_mais_recente_confirma_zero"
    else:
        causa = "outra"
    out_g.append({**{k: r[k] for k in K}, "contas_e9g": " ".join(r["contas_e9g"]), "causa": causa,
                  "exemplo_nao_zero": " | ".join(f"{a} {n or ''} = {v:,.0f}" for a, n, v in nz.select("account_code", *(["account_name"] if "account_name" in nz.columns else [pl.lit(None)]), "analytic_value").head(3).rows()),
                  "proprio_ultima_versao": f"{own_last['document_id'][0]} v{own_last['filing_version'][0]}" if own_last.height else None,
                  "documentos_proprios_e9g": r["documentos_proprios"]})
for r in so_h.iter_rows(named=True):
    fora = ins.filter((c("company_id") == r["company_id"]) & (c("document_id") == r["document_id"])).height == 0
    gz = z.filter((c("document_id") == r["document_id"]) & (c("statement_type") == r["statement_type"]) & (c("consolidated") == r["consolidated"])
                  & (c("end_date") == r["end_date"]) & ((c("start_date") == r["start_date"]) if r["start_date"] else c("start_date").is_null()))
    if fora:
        causa = "fora_dos_insumos_rodada5"
    elif gz.height and gz.filter(c("confirmacao") == "desmentido").height == 0:
        causa = "contas_do_dicionario_nao_desmentidas"  # a E9g olhou conta a conta; nas contas do dicionário o próprio período é zero ou não tem a conta
    elif not gz.height:
        causa = "nenhuma_conta_do_dicionario_no_bloco"
    else:
        causa = "outra"
    out_h.append({**{k: r[k] for k in K}, "causa": causa, "linhas_zero": r["linhas_zero"], "proprio": f"{r['proprio_documento']} v{r['proprio_versao']} ({r['proprio_entrega']})",
                  "proprio_conta": r["proprio_conta"], "proprio_valor": r["proprio_valor"], "so_arredondamento": r["so_arredondamento"],
                  "confirmacao_e9g": ",".join(sorted(set(gz["confirmacao"].to_list()))) if gz.height else None})
og, oh = pl.DataFrame(out_g), pl.DataFrame(out_h)
og.write_csv(saida / "cruzamento_so_e9g.csv"); oh.write_csv(saida / "cruzamento_so_e9h.csv")
both.select(K + ["contas_e9g"]).with_columns(c("contas_e9g").list.join(" ")).write_csv(saida / "cruzamento_os_dois.csv")
hb.filter(c("so_arredondamento")).write_csv(saida / "blocos_so_arredondamento.csv")
alvo = ["BR_CVM_023140", "BR_CVM_020540", "BR_CVM_003190", "BR_CVM_011207"]
res = {"blocos_e9g": g.height, "documentos_e9g": g["document_id"].n_unique(), "companhias_e9g": g["company_id"].n_unique(),
       "blocos_e9h": hb.height, "documentos_e9h": hb["document_id"].n_unique(), "companhias_e9h": hb["company_id"].n_unique(),
       "blocos_nos_dois": both.height, "documentos_nos_dois": both["document_id"].n_unique(),
       "so_e9g": {"blocos": og.height, "por_causa": dict(og.group_by("causa").len().iter_rows()) if og.height else {}},
       "so_e9h": {"blocos": oh.height, "por_causa": dict(oh.group_by("causa").len().iter_rows()) if oh.height else {}},
       "arredondamento": {"blocos": hb.filter(c("so_arredondamento")).height, "linhas": h.filter(c("so_arredondamento")).height},
       "companhias_alvo": {a: {"os_dois": both.filter(c("company_id") == a).height, "so_e9g": og.filter(c("company_id") == a).select("document_id", "statement_type", "consolidated", "end_date", "causa").rows() if og.height else [],
                               "so_e9h": oh.filter(c("company_id") == a).select("document_id", "statement_type", "consolidated", "end_date", "causa").rows() if oh.height else []} for a in alvo}}
(saida / "cruzamento.json").write_text(json.dumps(res, ensure_ascii=False, indent=1, default=str), "utf8")
print(json.dumps(res, ensure_ascii=False, default=str))
