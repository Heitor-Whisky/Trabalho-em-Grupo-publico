"""E9i: compara a saída do gerador com o código de 23ff9ec (o próprio período entregue depois do comparativo também desmente, desde a entrega do
mais recente dos dois: data_regra) com a da E9h (1decf527). Blocos, linhas, regras, documentos e companhias nas duas; os blocos que entram e saem;
os blocos com data_regra posterior à entrega do comparativo (o próprio veio depois), por companhia e documento; a 003190.
Uso: python e9i_comparar.py <dir_e9h> <dir_e9i> <saida>"""
import json, sys
from pathlib import Path
import polars as pl
c = pl.col
e9h, e9i, saida = (Path(a) for a in sys.argv[1:4])
BLOCO = ["company_id", "document_id", "filing_version", "statement_type", "consolidated", "currency", "start_date", "end_date", "exercise_order"]


def ler(d: Path):
    linhas = pl.read_csv(d / "e9h_linhas.csv", infer_schema_length=0)
    regras = json.loads((d / "e9h_regras_propostas.json").read_text("utf8"))
    regras = regras.get("rules", regras) if isinstance(regras, dict) else regras
    return linhas, regras


h, rh = ler(e9h)
i, ri = ler(e9i)


def blocos(t: pl.DataFrame) -> pl.DataFrame:
    extra = [x for x in ("data_regra", "entrega", "proprio_documento", "proprio_versao", "proprio_entrega", "bloco_linhas", "so_arredondamento") if x in t.columns]
    return t.group_by(BLOCO).agg(pl.len().alias("linhas_zero"), *[c(x).first() for x in extra]).sort(BLOCO)


bh, bi = blocos(h), blocos(i)


def resumo(t, b, r):
    return {"blocos": b.height, "linhas_zero": t.height, "regras_novas": len(r), "documentos": t["document_id"].n_unique(),
            "companhias": t["company_id"].n_unique()}


so_i = bi.join(bh, on=BLOCO, how="anti", nulls_equal=True)
so_h = bh.join(bi, on=BLOCO, how="anti", nulls_equal=True)
ambos = bi.join(bh.select(*BLOCO, c("proprio_documento").alias("proprio_documento_e9h"), c("proprio_versao").alias("proprio_versao_e9h")), on=BLOCO, nulls_equal=True)
depois = bi.filter(c("data_regra") > c("entrega"))
mudou_prova = ambos.filter((c("proprio_documento") != c("proprio_documento_e9h")) | (c("proprio_versao") != c("proprio_versao_e9h")))
# as regras: mesma linha (canonical_id) com data diferente
def datas(r):
    out = {}
    for x in r:
        k = x.get("match", {}).get("canonical_id") or json.dumps(x.get("match", x.get("selector", {})), sort_keys=True)
        out[k] = x.get("evidence_available_date")
    return out


dh, di = datas(rh), datas(ri)
datas_mudaram = sum(1 for k in di.keys() & dh.keys() if di[k] != dh[k])
res = {"e9h": resumo(h, bh, rh), "e9i": resumo(i, bi, ri),
       "blocos_nos_dois": ambos.height, "blocos_so_e9i": so_i.height, "blocos_so_e9h": so_h.height,
       "linhas_so_e9i": int(so_i["linhas_zero"].cast(pl.Int64).sum() or 0), "linhas_so_e9h": int(so_h["linhas_zero"].cast(pl.Int64).sum() or 0),
       "blocos_nos_dois_com_outra_prova": mudou_prova.height,
       "regras_nos_dois_com_outra_data": datas_mudaram, "regras_so_e9i": len(di.keys() - dh.keys()), "regras_so_e9h": len(dh.keys() - di.keys()),
       "blocos_com_data_regra_depois_da_entrega_do_comparativo": depois.height,
       "linhas_com_data_regra_depois": int(depois["linhas_zero"].cast(pl.Int64).sum() or 0),
       "por_companhia_documento_data_regra_depois": depois.group_by("company_id", "document_id", "filing_version", "entrega", "data_regra", "proprio_documento",
                                                                   "proprio_versao").agg(pl.len().alias("blocos"), c("linhas_zero").cast(pl.Int64).sum().alias("linhas"),
                                                                                          c("statement_type").unique().sort().str.join("+").alias("demonstracoes"))
           .sort("company_id", "document_id").to_dicts(),
       "so_e9i_por_companhia": dict(so_i.group_by("company_id").len().sort("company_id").iter_rows()),
       "so_e9h_por_companhia": dict(so_h.group_by("company_id").len().sort("company_id").iter_rows()),
       "003190": bi.filter(c("company_id") == "BR_CVM_003190").select(*BLOCO, "linhas_zero", "entrega", "data_regra", "proprio_documento", "proprio_versao",
                                                                       "proprio_entrega").to_dicts()}
for nome, t in (("blocos_e9i", bi), ("blocos_so_e9i", so_i), ("blocos_so_e9h", so_h), ("blocos_data_regra_depois", depois)):
    t.write_csv(saida / f"{nome}.csv")
(saida / "comparacao_e9h.json").write_text(json.dumps(res, ensure_ascii=False, indent=1, default=str), "utf8")
print(json.dumps({k: v for k, v in res.items() if k != "por_companhia_documento_data_regra_depois"}, ensure_ascii=False, indent=1, default=str))
