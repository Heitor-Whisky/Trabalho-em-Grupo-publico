"""Marcas por linha da base v15.2: as da v15.1 (data/audits/didatico_v15_1_20261026/marcas_v15_1.csv), sem mudança, mais duas marcas novas.

Executar da raiz, depois de revisoes_conhecidas_v15_2.py: python data/audits/didatico_v15_2_20261026/montar_marcas_v15_2.py
- formacao_2011: formação em 2011 (30/06 e 30/09/2011; não há linha em 31/12/2011). Cenário sem_formacao_2011, o recorte contínuo desde
  2012 (desde_2012 na estimação);
- revisao_conhecida_nao_usada: alguma regressora contábil usa um trimestre de versão que já tinha versão posterior entregue até a formação
  (convenção do primeiro divulgado; revisoes_conhecidas_por_linha_v15_2.csv). Cenário sem_revisao_conhecida_nao_usada.
Nenhuma marca exclui linha. Saídas: marcas_v15_2.csv e resumo_marcas_v15_2.json nesta pasta. Falha se as chaves mudarem.
"""
import json
from pathlib import Path

import polars as pl

ROOT = Path.cwd()
O = Path(__file__).resolve().parent
SRC = ROOT / "data/audits/didatico_v15_1_20261026/marcas_v15_1.csv"
HITS = O / "revisoes_conhecidas_por_linha_v15_2.csv"
FK = ["company_id", "formation_date"]


def main():
    m = pl.read_csv(SRC, infer_schema_length=0)
    hits = pl.read_csv(HITS, infer_schema_length=0).select(FK).unique().with_columns(pl.lit("true").alias("revisao_conhecida_nao_usada"))
    out = (m.join(hits, on=FK, how="left")
           .with_columns(pl.when(pl.col("formation_date").str.starts_with("2011")).then(pl.lit("true")).otherwise(pl.lit("false")).alias("formacao_2011"),
                         pl.col("revisao_conhecida_nao_usada").fill_null("false")))
    if out.height != m.height or out.select(FK).is_duplicated().any():
        raise SystemExit("chaves das marcas mudaram")
    if hits.join(m, on=FK, how="anti").height:
        raise SystemExit("linha marcada fora da tabela de marcas da v15.1")
    out.write_csv(O / "marcas_v15_2.csv")
    res = {"linhas": out.height, "formacao_2011": int((out["formacao_2011"] == "true").sum()),
           "revisao_conhecida_nao_usada": int((out["revisao_conhecida_nao_usada"] == "true").sum()),
           "colunas_da_v15_1": len(m.columns) - 2, "colunas": len(out.columns) - 2}
    (O / "resumo_marcas_v15_2.json").write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf8")
    print(json.dumps(res, ensure_ascii=False))


if __name__ == "__main__":
    main()
