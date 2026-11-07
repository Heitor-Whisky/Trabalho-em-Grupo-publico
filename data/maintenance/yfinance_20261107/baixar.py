"""Baixa uma amostra pelo adaptador Yahoo do projeto com a versão de yfinance que estiver no sys.path.

Uso, da raiz do projeto: python baixar.py <saida>. A guarda de versão do adaptador é contornada só aqui, para comparar 1.7.0 e 1.8.0.
"""
import json
import sys
from pathlib import Path

import yfinance

import marketdata.sources.yahoo as yahoo
from marketdata.services.extraction_service import ExtractionRequest

yahoo.version = lambda name: "1.7.0"  # só para o teste: o adaptador recusa outra versão
OUT = Path(sys.argv[1])
OUT.mkdir(parents=True, exist_ok=True)
CASES = {
    "PETR4.SA": ("2018-01-01", "2026-10-30"),
    "VALE3.SA": ("2018-01-01", "2026-10-30"),
    "MGLU3.SA": ("2018-01-01", "2026-10-30"),  # desdobramentos em 2019, 2020 e grupamento em 2025
    "ITUB4.SA": ("2018-01-01", "2026-10-30"),  # bonificações
    "^BVSP": ("2018-01-01", "2026-10-30"),
    "WEGE3.SA": ("2018-01-01", "2026-10-30"),
    "VVAR3.SA": ("2018-01-01", "2026-10-30"),  # símbolo antigo da Via, hoje BHIA3
    "XXXX3.SA": ("2024-01-01", "2024-03-31"),  # não existe
    "PETR4.SA|fds": ("2024-06-01", "2024-06-02"),  # só fim de semana
}
report = {"yfinance": yfinance.__version__, "casos": {}}
for case, (start, end) in CASES.items():
    symbol = case.split("|")[0]
    root = OUT / case.replace("^", "_").replace("|", "_")
    tables, diagnostics = yahoo.YahooSource(root).fetch(ExtractionRequest(source="yahoo", identifiers=[symbol], start=start, end=end))
    manifests = [json.loads(p.read_text("utf8")) for p in root.rglob("manifest.json")]
    report["casos"][case] = {"status": sorted({m.get("status") for m in manifests}), "erros": sorted({m.get("error_type") for m in manifests if m.get("error_type")}),
                             "tentativas": [m.get("attempts") for m in manifests], **{k: v.height for k, v in tables.items()}}
    for name, frame in tables.items():
        frame.write_parquet(root / f"tabela_{name}.parquet")
    print(case, report["casos"][case], flush=True)
(OUT / "relatorio.json").write_text(json.dumps(report, ensure_ascii=False, indent=1), encoding="utf8")
