"""Bloco 8, etapa 8.5: as configurações das duas rodadas da formação viva, derivadas de formacao_v17.json (market.derive_configuration),
com formation_end = 2026-09-30, numa pasta de C:/motor_execucoes.

Executar da raiz: python data/audits/bloco8_20261126/formacao/configurar.py [pasta]   (padrão C:/motor_execucoes/bloco8_formacao_2)
- A: os insumos de mercado da v17 (vão até 01/10/2026, o bastante para os sinais de 30/09), com as causas decididas: o painel do bloco8_1, a
  capitalização ff3_capitalizacao_bloco8_20261126 e as camadas de formacao_viva_bloco8_20261126 (candidatos, sucessões e correções de retorno da
  Brisanet pela regra D1, e o BRIT3.B3 nos arquivos congelados). Contra a v17, isola as causas decididas.
- B: a A com os insumos emendados de mercado_vivo_bloco8_20261126 (com o BRIT3.B3 em formacao_viva/emendado) e o CDI de cdi_bcb_20261126.
  Contra a A, isola a emenda. B é a formação viva.
A primeira rodada (C:/motor_execucoes/bloco8_formacao, 26/11/2026) foi antes das decisões da Brisanet e da Tenda.
Depois: python -m marketdata formation <pasta>/A/formacao.json (e B), uma de cada vez.
"""
import json
import sys
from pathlib import Path

from marketdata.live import market

ROOT = Path.cwd()
FORMATION = ROOT / "data/audits/formacao_v17_20261030/formacao_v17.json"
STAGING = Path(sys.argv[1]) if len(sys.argv) > 1 else Path("C:/motor_execucoes/bloco8_formacao_2")
R = ROOT / "data/research"
M = R / "mercado_vivo_bloco8_20261126"
V = R / "formacao_viva_bloco8_20261126"
COMMON = {"panel": ROOT / "data/live/bloco8_1/painel_fundamentos.parquet", "candidates": V / "candidatos.csv",
          "market_capitalization": R / "ff3_capitalizacao_bloco8_20261126/capitalizacao_documental_contemporanea.parquet",
          "liquidity_successions": V / "sucessoes_liquidez.csv", "return_corrections": V / "correcoes_retorno.parquet"}


def spliced_series():
    out = []
    for path in json.loads(FORMATION.read_text("utf8"))["inputs"]["signal_reference_series"]:
        origin = path.split("/research/")[1].rsplit("/", 1)[0]
        own = M / "series" / f"{origin.replace('/', '__')}.parquet"
        out.append(own if own.exists() else (FORMATION.parent / path).resolve())
    return [str(p) for p in out]


def main():
    market_a = {"liquidity_volumes": V / "congelado/volumes_liquidez.parquet", "supplementary_prices": V / "congelado/series_b3_formacao.parquet"}
    market_b = {"prices": M / "precos.parquet", "liquidity_volumes": V / "emendado/volumes_liquidez.parquet", "supplementary_prices": V / "emendado/series_b3_formacao.parquet",
                "risk_free": R / "cdi_bcb_20261126/cdi_diario.parquet"}
    runs = {"A": {**COMMON, **market_a}, "B": {**COMMON, **market_b, "signal_reference_series": spliced_series()}}
    for name, inputs in runs.items():
        folder = STAGING / name
        if folder.exists():
            raise SystemExit(f"{folder} já existe")
        folder.mkdir(parents=True)
        missing = [str(p) for v in inputs.values() for p in (v if isinstance(v, list) else [v]) if not Path(p).exists()]
        if missing:
            raise SystemExit(f"insumos ausentes: {missing}")
        text = market.derive_configuration(FORMATION, folder / "formacao.json", inputs={k: v if isinstance(v, list) else str(v) for k, v in inputs.items()},
                                           values={"formation_end": "2026-09-30"}, output=str(folder / "resultado"), absolute_paths=True)
        (folder / "formacao.json").write_bytes(text)
        print(name, folder / "formacao.json")


if __name__ == "__main__":
    main()
