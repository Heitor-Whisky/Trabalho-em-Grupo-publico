"""Bloco 8, etapa 8.6: controle da correção do cenário de deslistagem (services/quality_flags.py::delisting_rows, dentro do fecho de imports; decisão do
pesquisador de 26/11/2026: uma janela cujo horizonte ainda não venceu nunca é deslistagem).

A base v17 refeita pelo código corrigido, com a configuração da v17, tem de dar a entrega da v17: o controle antes da 8.0 (controle_antes.py), com as
mesmas causas fechadas, numa pasta própria e com saída própria (controle_antes.json, da 8.0, não é reescrito). Só a base é refeita: a correção só roda
na preparação, e a base lê a formação da v17.
Executar da raiz, em três passos (a rodada é pesada: sem testes durante ela):
    python data/audits/bloco8_20261126/base/controle_deslistagem.py configurar
    python -m marketdata prepare-estimation C:/motor_execucoes/bloco8_controle_deslistagem/base.json
    python data/audits/bloco8_20261126/base/controle_deslistagem.py comparar
Saída: controle_deslistagem.json nesta pasta.
"""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import controle_antes as C  # noqa: E402

O = Path(__file__).resolve().parent
C.STAGING = Path("C:/motor_execucoes/bloco8_controle_deslistagem")


def comparar():
    r = C._pasta(C.SAIDA_BASE_V17, C.STAGING / "base", 0.0)
    for nome, x in r["arquivos"].items():
        if not x["igual"] and ("base", nome) in C.CAUSAS:
            causa, conferir = C.CAUSAS[("base", nome)]
            x["causa"], x["causa_conferida"] = causa, bool(conferir(C.SAIDA_BASE_V17 / nome, C.STAGING / "base" / nome))
    r["aprovado"] = (all(x["igual"] or x.get("causa_conferida") for x in r["arquivos"].values()) and "sem razão" not in r["so_na_v17"].values()
                     and not r["so_no_novo"])
    (O / "controle_deslistagem.json").write_text(json.dumps(r, ensure_ascii=False, indent=1) + "\n", encoding="utf8")
    print(json.dumps({"aprovado": r["aprovado"], "diferentes": {n: x.get("causa", "SEM CAUSA") for n, x in r["arquivos"].items() if not x["igual"]}}, ensure_ascii=False, indent=1))
    if not r["aprovado"]:
        raise SystemExit("a base v17 refeita com a correção difere da v17")


if __name__ == "__main__":
    {"configurar": C.configurar, "comparar": comparar}[sys.argv[1]]()
