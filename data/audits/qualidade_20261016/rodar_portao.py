"""Portão de qualidade (marketdata quality-gate) sobre a base v11.3.1 (antes) e a v11.4 (depois), com o painel de fundamentos v11.2.

Executar da raiz: python data/audits/qualidade_20261016/rodar_portao.py
Usa todos os insumos opcionais: as contas candidatas da etapa current da rodada v11.2 (transições de escala), os controles contábeis
revisados (identidade contábil), as células de lacuna do painel (lacunas_final) e o retorno diário do projeto Fama 3 Fatores (terceira
fonte do retorno). Grava qualidade.json e as tabelas dos casos em saida_v11_3_1/ e saida_v11_4/. Não muda nenhuma entrega.
"""
import json
from pathlib import Path

from marketdata.validation.research_gate import run

ROOT = Path.cwd()
HERE = Path(__file__).resolve().parent
V11_2 = ROOT / "data/audits/v11_2_20261005"


def main():
    for label, base in (("v11_3_1", "mestrado_didatico_v11_3_1_20261016"), ("v11_4", "mestrado_didatico_v11_4_20261016")):
        result = run(base=ROOT / "data/exports" / base, panel=ROOT / "data/exports/v11_2_20261005", output=HERE / f"saida_{label}",
                     accounts=V11_2 / "current_candidate_accounts_v11_2.parquet", controls=V11_2 / "account_controls_reviewed_v7.parquet",
                     gaps=V11_2 / "pit/lacunas_final/celulas.parquet", ff3_daily=ROOT.parent / "Trabalho Fama 3 Fatores/ff3_v2_23/dados/retorno_diario.parquet")
        print(label, json.dumps({k: result[k] for k in ("situacao", "falhas", "alertas")}, ensure_ascii=False))


if __name__ == "__main__":
    main()
