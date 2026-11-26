"""Bloco 8, etapa 8.5: documentos do RAD da CVM para duas curadorias, autorizados pelo pesquisador em 26/11/2026. Dados não confiáveis:
ficam em fontes/ com o sha256 (marketdata.evidence.sources.SourceRegistry), são lidos com python -I e nunca executados.

Executar da raiz: python data/research/documentos_rad_bloco8_20261126/baixar.py
- Brisanet Serviços (027693), provento de 22/12/2025 do BRST3 sem registro na B3: o aviso aos acionistas e o relatório de proventos de
  16/12/2025, achados no índice IPE de 2025 que a v15 baixou (data/research/eventos_documentados_v15_20261024/ipe, só leitura).
- Tenda (021148), quantidade de ações de 30/09/2026: o pacote do ITR de 30/06/2026 no RAD (a listagem dá a sequência da versão ativa).
"""
from pathlib import Path

from marketdata.evidence.sources import SourceRegistry, rad_url
from marketdata.sources.cvm.rad_versions import DOWNLOAD_URL, RadClient

HERE = Path(__file__).resolve().parent
IPE = [("1458037", "982749", "1", "brisanet_aviso_acionistas_20251216", "Aviso aos Acionistas, Dividendos/JCP, entregue em 16/12/2025 (027693)"),
       ("1458103", "982815", "1", "brisanet_relatorio_proventos_20251216", "Relatório Proventos, entregue em 16/12/2025 (027693)")]


def main():
    registry = SourceRegistry(HERE)
    try:
        for protocol, sequence, version, name, description in IPE:
            if registry.entry(name + ".pdf") or registry.entry(name + ".zip"):
                continue
            entry = registry.fetch(rad_url(protocol, sequence, version), name + ".bin", description, available_on="2025-12-16")
            print(entry["arquivo"], entry["tipo_conferido"], entry["bytes"])
        client = RadClient()
        try:
            listing = [r for r in client.list_documents("021148", "ITR") if r["reference_date"] == "2026-06-30"]
        finally:
            client.close()
        for r in sorted(listing, key=lambda r: r["version"]):
            name = f"tenda_itr_20260630_v{r['version']}.zip"
            entry = registry.fetch(DOWNLOAD_URL.format(sequence=r["sequence"]), name,
                                   f"ITR 30/06/2026 da Tenda, versão {r['version']} ({r['status']}, {r['presentation']}), entregue em {r['delivered_at']}",
                                   available_on=r["filing_date"], expected="zip")
            print(entry["arquivo"], entry["tipo_conferido"], entry["bytes"], r["status"], r["delivered_at"])
    finally:
        registry.close()
    print(registry.verify())


if __name__ == "__main__":
    main()
