"""Confere o sha256 de cada fonte registrada em fontes.json e completa a data de disponibilidade dos documentos da B3
(data impressa no próprio documento). Não baixa nada. Idempotente.

Executar da raiz do projeto:
  python data/audits/revisao_v11_20261004/evidencias/E09_instrumentos_gol_azul/completar_fontes.py
"""
import hashlib
import json
from pathlib import Path

O = Path(__file__).resolve().parent
REG = O / "fontes.json"
# arquivo -> (data impressa no documento, onde está)
DATAS_B3 = {
    "fontes/B3_OC_005-2025-VPE_GOL.pdf": ("2025-06-06", "cabeçalho: '6 de junho de 2025, 005/2025-VPE'"),
    "fontes/B3_OC_004-2026-VNC_AZUL_Conversao_PN_ON.pdf": ("2026-01-09", "cabeçalho: '9 de janeiro de 2026 004/2026-VNC'"),
    "fontes/B3_CL_024-2025-VPE_AZUL_Oferta_EN.pdf": ("2025-12-22", "cabeçalho: 'December 22, 2025 024/2025-VPE'"),
    "fontes/B3_GOL_OPA_Anexo2A_Aditamento_Edital.pdf": ("2026-02-09", "fecho do aditamento: 'São Paulo, 9 de fevereiro de 2026'"),
}


def main():
    reg = json.loads(REG.read_text("utf8"))
    for r in reg:
        h = hashlib.sha256((O / r["arquivo"]).read_bytes()).hexdigest()
        if h != r["sha256"]:
            raise SystemExit(f"sha256 diverge: {r['arquivo']}")
        if r["arquivo"] in DATAS_B3 and not r.get("data_disponibilidade"):
            r["data_disponibilidade"], r["data_disponibilidade_origem"] = DATAS_B3[r["arquivo"]]
    REG.write_text(json.dumps(reg, ensure_ascii=False, indent=1), encoding="utf8")
    print(len(reg), "fontes conferidas;", sum(1 for r in reg if not r.get("data_disponibilidade")), "sem data de disponibilidade")


if __name__ == "__main__":
    main()
