"""Marcas por linha da base v12.4 (inputs.row_flags): as da v12.3, mais a de preço bruto abaixo de R$ 1 pela COTAHIST.

Executar da raiz, depois da formação v12.4: python data/audits/didatico_v12_4_20261018/montar_marcas_v12_4.py
As marcas da v12.3 (data/audits/didatico_v12_3_20261018/marcas_v12_3.csv) não mudam. Acrescenta preco_bruto_abaixo_1: o fechamento bruto por
unidade cotada (close_per_unit da COTAHIST) do papel da linhagem no último pregão com negócio até a data de entrada da janela é menor que
R$ 1. A marca de qualidade preco_abaixo_1 da preparação lê entry_close_3m, que é o fechamento do provedor (o Yahoo ajusta o histórico por
desdobramentos e grupamentos posteriores: PDGR3 aparece a R$ 250 em 12/2024, quando negociava a centavos), e por isso não mede o tique;
o LEIA_ME da v12.3 dizia que ela usava o fechamento bruto. O papel da linhagem e a data vêm de inputs.liquidity_volumes da formação
(source_ticker de cada pregão do candidato; os tickers renomeados, como AXIA3 = ELET3, ficam com o código da época); a marca é calculada
para todas as linhas da formação com papel e data de entrada, e é nula quando não há negócio da linhagem nos 10 dias anteriores.
Saídas: marcas_v12_4.csv e resumo_marcas_v12_4.json.
"""
import glob
import json
from pathlib import Path

import polars as pl

from marketdata.utils.files import compute_file_sha256

ROOT = Path.cwd()
O = Path(__file__).resolve().parent
V123 = ROOT / "data/audits/didatico_v12_3_20261018/marcas_v12_3.csv"
FORMATION = ROOT / "data/audits/formacao_v12_4_20261018/resultado/painel_formacao.parquet"
VOLUMES = ROOT / "data/audits/formacao_v12_1_20261017/volumes_liquidez_v12_1.parquet"
COTAHIST = ROOT / "data/research/cotahist_vista_v11_20261004/anos"
KEY = ["company_id", "formation_date"]


def raw_entry_close():
    f = pl.read_parquet(FORMATION, columns=KEY + ["provider_symbol", "entry_3m"]).filter(pl.col("provider_symbol").is_not_null() & pl.col("entry_3m").is_not_null())
    v = pl.read_parquet(VOLUMES).filter(pl.col("quantity") > 0).select("provider_symbol", "date", "source_ticker", "bdi_code").sort("date")
    f = f.sort("entry_3m").join_asof(v.rename({"date": "trade_date"}), left_on="entry_3m", right_on="trade_date", by="provider_symbol", strategy="backward")
    f = f.filter((pl.col("entry_3m") - pl.col("trade_date")).dt.total_days() <= 10)
    files = sorted(glob.glob(str(COTAHIST / "*.parquet")))
    q = pl.scan_parquet(files).select(pl.col("ticker").alias("source_ticker"), pl.col("date").str.to_date().alias("trade_date"), "bdi_code", "close_per_unit").collect()
    return f.join(q, on=["source_ticker", "trade_date", "bdi_code"], how="left")


def main():
    marks = pl.read_csv(V123, infer_schema_length=0)
    flags = [c for c in marks.columns if c not in KEY]
    raw = raw_entry_close()
    if raw.select(KEY).is_duplicated().any():
        raise SystemExit("chave repetida no preço bruto")
    hit = raw.filter(pl.col("close_per_unit") < 1).select(pl.col("company_id"), pl.col("formation_date").cast(pl.String), pl.lit("true").alias("preco_bruto_abaixo_1"))
    out = marks.join(hit, on=KEY, how="full", coalesce=True).with_columns([pl.col(c).fill_null("false") for c in flags + ["preco_bruto_abaixo_1"]]).sort(KEY)
    same = out.select(marks.columns).join(marks, on=marks.columns, how="semi").height
    out.write_csv(O / "marcas_v12_4.csv")
    raw.select(KEY + ["provider_symbol", "entry_3m", "trade_date", "source_ticker", "bdi_code", "close_per_unit"]).write_parquet(O / "preco_bruto_entrada_v12_4.parquet")
    summary = {"linhas": out.height, "linhas_v12_3": marks.height, "linhas_v12_3_intactas": same, "preco_bruto_abaixo_1": hit.height,
               "linhas_com_preco_bruto": raw.filter(pl.col("close_per_unit").is_not_null()).height, "linhas_formacao_com_papel": raw.height,
               "inputs": {str(p.relative_to(ROOT)): compute_file_sha256(p) for p in [V123, FORMATION, VOLUMES]}, "code_sha256": compute_file_sha256(Path(__file__)),
               "output_sha256": compute_file_sha256(O / "marcas_v12_4.csv")}
    (O / "resumo_marcas_v12_4.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf8")
    print(json.dumps({k: v for k, v in summary.items() if k != "inputs"}, ensure_ascii=False, indent=1))
    if same != marks.height:
        raise SystemExit("marcas da v12.3 alteradas")


if __name__ == "__main__":
    main()
