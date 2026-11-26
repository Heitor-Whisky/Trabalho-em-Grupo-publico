"""Bloco 8, etapa 8.3: triagem da capitalização de 2026-09 (formação de 30/09/2026) pelo critério da curadoria da v17
(data/audits/v17_20261030/curadoria/capitalizacao/LEIA_ME.md), sobre o arquivo congelado da v17.

Executar da raiz: python data/audits/bloco8_20261126/curadoria_capitalizacao/triagem_setembro.py
Entram na triagem as linhas mensais de 2026-09 com valor ou com série de mercado que caiam em pelo menos um critério:
- porta da v17: |ln(me_documental / mktcap_serie_v2)| > ln 2;
- regra persistente da v17: classe_pn_fora_do_conjunto com quantidade material (a Schulz, código 21), ou companhia com linha `corrigir` em
  data/audits/v17_20261030/curadoria/capitalizacao/decisoes.csv;
- salto de quantidade: q_ON + q_PN_total de setembro fora de 0,8 a 1,25 vezes a de junho.
Cada linha triada é posta ao lado da composição do capital do último ITR ou DFP entregue até 30/09/2026 (CSV aberto da CVM, safra
data/raw/safras/20261124, só documentos com DT_RECEB até a data; a CVM publica só a última versão de cada documento, e uma versão entregue
depois da data some da conferência), com o valor documental = Σ (integralizadas − tesouraria) × preço da classe em 30/09 (os preços do FF3; PN
sem preço usa o da classe mais líquida, a convenção do FF3).
Saída: triagem_setembro.csv (uma linha por companhia triada). Nada é corrigido aqui: as decisões vão em decisoes_setembro.csv.
"""
import io
import math
import zipfile
from pathlib import Path

import polars as pl

from marketdata.utils.files import compute_file_sha256

ROOT = Path.cwd()
O = Path(__file__).resolve().parent
CAP = ROOT / "data/research/ff3_capitalizacao_v17_20261030/capitalizacao_documental_contemporanea.parquet"
V17_DECISIONS = ROOT / "data/audits/v17_20261030/curadoria/capitalizacao/decisoes.csv"
SAFRA = ROOT / "data/raw/safras/20261124"
ZIPS = [SAFRA / "itr/itr_cia_aberta_2026.zip", SAFRA / "dfp/dfp_cia_aberta_2025.zip", SAFRA / "itr/itr_cia_aberta_2025.zip"]
MONTH, DATE = "2026-09", "2026-09-30"
CAD = ROOT / "data/raw/safras/20261124/cad/cad_cia_aberta.csv"


def composition():
    frames = []
    for z in ZIPS:
        kind = "DFP" if z.name.startswith("dfp") else "ITR"
        with zipfile.ZipFile(z) as a:
            (name,) = [n for n in a.namelist() if "composicao_capital" in n.lower()]
            comp = pl.read_csv(io.BytesIO(a.read(name)), separator=";", encoding="latin1", infer_schema=False)
            meta = pl.read_csv(io.BytesIO(a.read(z.name.replace(".zip", ".csv"))), separator=";", encoding="latin1", infer_schema=False)
        comp = comp.join(meta.select("CNPJ_CIA", "DT_REFER", "VERSAO", "CD_CVM", "ID_DOC", "DT_RECEB").unique(["CNPJ_CIA", "DT_REFER", "VERSAO"]),
                         on=["CNPJ_CIA", "DT_REFER", "VERSAO"], how="left")
        frames.append(comp.with_columns(pl.lit(kind).alias("tipo"), pl.lit(z.relative_to(ROOT).as_posix()).alias("zip"), pl.lit(compute_file_sha256(z)).alias("zip_sha256")))
    c = pl.concat(frames, how="diagonal").with_columns(
        ("BR_CVM_" + pl.col("CD_CVM").str.zfill(6)).alias("company_id"),
        *[pl.col(x).cast(pl.Float64) for x in ["QT_ACAO_ORDIN_CAP_INTEGR", "QT_ACAO_PREF_CAP_INTEGR", "QT_ACAO_ORDIN_TESOURO", "QT_ACAO_PREF_TESOURO"]])
    usable = c.filter(pl.col("DT_RECEB") <= DATE).sort("company_id", "DT_REFER", "DT_RECEB")
    return usable.group_by("company_id", maintain_order=True).last()


def main():
    cap = pl.read_parquet(CAP).filter(pl.col("finalidade") == "mensal")
    sep = cap.filter(pl.col("ano_mes") == MONTH)
    jun = cap.filter(pl.col("ano_mes") == "2026-06").select("company_id", (pl.col("q_ON").fill_null(0) + pl.col("q_PN_total").fill_null(0)).alias("q_jun"),
                                                             pl.col("me_documental").alias("me_jun"))
    corrected = set(pl.read_csv(V17_DECISIONS, infer_schema_length=0).filter(pl.col("decisao") == "corrigir")["company_id"])
    s = sep.join(jun, on="company_id", how="left").with_columns(
        (pl.col("q_ON").fill_null(0) + pl.col("q_PN_total").fill_null(0)).alias("q_set"),
        (pl.col("me_documental") / pl.col("mktcap_serie_v2")).alias("razao_serie"))
    s = s.with_columns(
        (pl.col("razao_serie").log().abs() > math.log(2)).fill_null(False).alias("porta_v17"),
        ((pl.col("classe_pn_fora_do_conjunto").fill_null(0) > 1000) | pl.col("company_id").is_in(sorted(corrected))).alias("regra_persistente"),
        ((pl.col("q_set") / pl.col("q_jun") > 1.25) | (pl.col("q_set") / pl.col("q_jun") < 0.8)).fill_null(False).alias("salto_quantidade"))
    t = s.filter(pl.col("porta_v17") | pl.col("regra_persistente") | pl.col("salto_quantidade"))
    doc = composition()
    t = t.join(doc.select("company_id", pl.col("tipo").alias("doc_conf_tipo"), pl.col("ID_DOC").alias("doc_conf_id"), pl.col("DT_REFER").alias("doc_conf_ref"),
                          pl.col("DT_RECEB").alias("doc_conf_entrega"), pl.col("VERSAO").alias("doc_conf_versao"),
                          (pl.col("QT_ACAO_ORDIN_CAP_INTEGR") - pl.col("QT_ACAO_ORDIN_TESOURO")).alias("circ_on_doc"),
                          (pl.col("QT_ACAO_PREF_CAP_INTEGR") - pl.col("QT_ACAO_PREF_TESOURO")).alias("circ_pn_doc"), "zip", "zip_sha256"),
               on="company_id", how="left")
    pn_price = pl.coalesce("p_PN", "p_PNA", "p_PNB", "preco_mais_liquida")
    on_price = pl.coalesce("p_ON", "preco_mais_liquida")
    t = t.with_columns((pl.col("circ_on_doc") * on_price + pl.col("circ_pn_doc").fill_null(0) * pl.when(pl.col("circ_pn_doc") > 0).then(pn_price).otherwise(0)).alias("me_doc_conf"))
    t = t.with_columns((pl.col("me_documental") / pl.col("me_doc_conf")).alias("razao_doc"), (pl.col("me_doc_conf") / pl.col("mktcap_serie_v2")).alias("razao_doc_serie"))
    names = pl.read_csv(CAD, separator=";", encoding="latin1", infer_schema=False).select(("BR_CVM_" + pl.col("CD_CVM").str.zfill(6)).alias("company_id"),
                                                                                         pl.col("DENOM_COMERC").alias("nome")).unique("company_id")
    out = t.join(names, on="company_id", how="left").select(
        "company_id", "nome", "porta_v17", "regra_persistente", "salto_quantidade", "me_documental", "mktcap_serie_v2", "razao_serie", "me_jun",
        "q_jun", "q_set", "q_ON", "q_PN_total", "classe_pn_fora_do_conjunto", "p_ON", "p_PN", "preco_mais_liquida", "doc_ON", "tipo_doc_ON", "ref_ON", "pub_ON",
        "doc_conf_tipo", "doc_conf_id", "doc_conf_ref", "doc_conf_entrega", "doc_conf_versao", "circ_on_doc", "circ_pn_doc", "me_doc_conf", "razao_doc",
        "razao_doc_serie", "zip", "zip_sha256").sort("company_id")
    out.write_csv(O / "triagem_setembro.csv")
    print("linhas de 2026-09:", sep.height, "com valor:", sep.filter(pl.col("me_documental").is_not_null()).height, "triadas:", out.height,
          {k: int(out[k].sum()) for k in ["porta_v17", "regra_persistente", "salto_quantidade"]})
    with pl.Config(tbl_rows=100, tbl_cols=12, fmt_str_lengths=22, tbl_width_chars=250):
        print(out.select("company_id", "nome", "porta_v17", "regra_persistente", "salto_quantidade", "razao_serie", "razao_doc", "razao_doc_serie", "tipo_doc_ON", "pub_ON", "doc_conf_ref", "doc_conf_entrega"))


if __name__ == "__main__":
    main()
