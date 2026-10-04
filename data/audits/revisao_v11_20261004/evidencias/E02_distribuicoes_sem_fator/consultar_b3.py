# -*- coding: utf-8 -*-
"""Consulta pontual às listas públicas da B3 (cadastro do emissor e proventos em dinheiro) para os
ativos distribuídos que não estão na coleta de 02-03/10/2026: EXCO (BDR do Éxito), AMOB (Automob),
AZTE (Azevedo & Travassos Energia) e CCTY (RDVC City). As respostas ficam em fontes/ e são
registradas em fontes.json. Não consulta de novo o que já existe. Rodar da raiz do projeto:
    python data/audits/revisao_v11_20261004/evidencias/E02_distribuicoes_sem_fator/consultar_b3.py
"""
import base64
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from baixar import baixar, FONTES  # noqa: E402

BASE = "https://sistemaswebb3-listados.b3.com.br/listedCompaniesProxy/CompanyCall/"
CODIGOS = ["EXCO", "AMOB", "AZTE", "CCTY"]


def url(metodo, payload):
    return BASE + metodo + "/" + base64.b64encode(json.dumps(payload).encode()).decode()


for c in CODIGOS:
    nome = f"b3_supplement_{c}.json"
    baixar(url("GetListedSupplementCompany", {"issuingCompany": c, "language": "pt-br"}), nome,
           f"B3 listagem pública: cadastro e eventos em ações do emissor {c} (GetListedSupplementCompany)")
    txt = (FONTES / nome).read_text("utf8").strip()
    info = (json.loads(txt) or [None])[0] if txt else None
    trading = " ".join(((info or {}).get("tradingName") or "").replace("/", "").split())
    print(c, "tradingName:", trading or "(sem cadastro)")
    if not trading:
        continue
    pagina, paginas = 1, 1
    while pagina <= paginas:
        nome = f"b3_cash_{c}_{pagina}.json"
        baixar(url("GetListedCashDividends", {"language": "pt-br", "pageNumber": pagina, "pageSize": 120, "tradingName": trading}),
               nome, f"B3 listagem pública: proventos em dinheiro de {trading} ({c}), página {pagina} (GetListedCashDividends)")
        txt = (FONTES / nome).read_text("utf8").strip()
        j = json.loads(txt) if txt else {}
        paginas = (j or {}).get("page", {}).get("totalPages", 0) or 0
        print(c, "página", pagina, "de", paginas, "registros:", len((j or {}).get("results", []) or []))
        pagina += 1
