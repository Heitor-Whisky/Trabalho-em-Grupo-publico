"""Bloco 8, etapa 8.5: variante C da formação, "Brisanet como as outras sucessões D1", para a decisão do pesquisador. Adotada em 26/11/2026: as
camadas definitivas estão em data/research/formacao_viva_bloco8_20261126/montar.py; este script fica como o registro do que se mediu.

Executar da raiz: python data/audits/bloco8_20261126/formacao/variante_brisanet_d1.py
                  python -m marketdata formation C:/motor_execucoes/bloco8_formacao/C/formacao.json
Nas cinco sucessões D1 da v17 (TIM, AES Tietê, Omega, CESP, Smiles), a série da antecessora para no último pregão dela, e a sucessora
herda o histórico de liquidez desse papel por uma linha de sucessoes_liquidez_v17.csv (predecessor_company_id). A Brisanet não tem a
linha, e a série BRST3.B3 emenda o BRIT3 ao BRST3. A variante C parte da rodada A e muda só a Brisanet:
- a 026085 passa a ler BRIT3.B3: as barras de BRST3.B3 até 04/12/2024, nos preços suplementares e nos volumes de liquidez;
- linha de sucessão nova: 027693 BRST3.B3, antecessor BRIT3.B3 da 026085, em 05/12/2024.
Os insumos da variante ficam em C:/motor_execucoes/bloco8_formacao/C/insumos.
"""
import json
from pathlib import Path

import polars as pl

from marketdata.live import market

ROOT = Path.cwd()
A = Path("C:/motor_execucoes/bloco8_formacao/A/formacao.json")
C = Path("C:/motor_execucoes/bloco8_formacao/C")
FORMATION = ROOT / "data/audits/formacao_v17_20261030/formacao_v17.json"
CUT = pl.date(2024, 12, 4)


def main():
    if C.exists():
        raise SystemExit(f"{C} já existe")
    (C / "insumos").mkdir(parents=True)
    inputs = json.loads(A.read_text("utf8"))["inputs"]
    cand = pl.read_csv(inputs["candidates"], infer_schema_length=0)
    hit = (pl.col("company_id") == "BR_CVM_026085") & (pl.col("ticker") == "BRST3")
    assert cand.filter(hit).height == 1
    cand.with_columns(pl.when(hit).then(pl.lit("BRIT3.B3")).otherwise(pl.col("provider_symbol")).alias("provider_symbol")).write_csv(C / "insumos/candidatos.csv")
    for key, name in (("supplementary_prices", "series_b3_formacao.parquet"), ("liquidity_volumes", "volumes_liquidez.parquet")):
        frame = pl.read_parquet(inputs[key])
        old = frame.filter((pl.col("provider_symbol") == "BRST3.B3") & (pl.col("date") <= CUT)).with_columns(pl.lit("BRIT3.B3").alias("provider_symbol"))
        pl.concat([frame, old]).write_parquet(C / "insumos" / name)
    succ = pl.read_csv(inputs["liquidity_successions"], infer_schema_length=0)
    row = pl.DataFrame([{"company_id": "BR_CVM_027693", "provider_symbol": "BRST3.B3", "predecessor_symbol": "BRIT3.B3", "succession_date": "2024-12-05",
                         "successor_listed_before": "false", "predecessor_company_id": "BR_CVM_026085"}])
    pl.concat([succ, row.select(succ.columns)]).write_csv(C / "insumos/sucessoes.csv")
    new = {"candidates": str(C / "insumos/candidatos.csv"), "supplementary_prices": str(C / "insumos/series_b3_formacao.parquet"),
           "liquidity_volumes": str(C / "insumos/volumes_liquidez.parquet"), "liquidity_successions": str(C / "insumos/sucessoes.csv")}
    keep = {k: v for k, v in inputs.items() if k not in new}
    text = market.derive_configuration(FORMATION, C / "formacao.json", inputs={**keep, **new}, values={"formation_end": "2026-09-30"},
                                       output=str(C / "resultado"), absolute_paths=True)
    (C / "formacao.json").write_bytes(text)
    print(C / "formacao.json")


if __name__ == "__main__":
    main()
