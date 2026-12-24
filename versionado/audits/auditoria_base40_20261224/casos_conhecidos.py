"""Auditoria independente da base (F6, item 7): os casos de borda conhecidos, com o valor que o documento dá.

Uso: python -I casos_conhecidos.py --base <base_principal.parquet> --painel <painel_fundamentos.parquet> --reapresentado <painel_reapresentado.parquet>
         --saida <pasta> [--casos <casos_conhecidos.json>]

Cada caso de casos_conhecidos.json traz a tabela, a companhia, a data, a coluna, o teste e a fonte do valor esperado. Testes: igual (com folga relativa),
faixa, diferente_de, vazio, positivo. Linha que não está na tabela sai como ``ausente``: não conta como aprovação, e se lê o motivo da exclusão.
"""
import argparse
import json
import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))


def confere(c, v):
    teste, esperado = c["teste"], c.get("valor")
    vazio = v is None or v != v or v is pd.NA or v is pd.NaT
    if teste == "vazio":
        return vazio
    if vazio:
        return bool(c.get("aceita_vazio"))
    if isinstance(esperado, str):
        return (str(v)[:10] == esperado) == (teste == "igual")
    if teste == "positivo":
        return v > 0
    if teste == "faixa":
        return esperado[0] <= v <= esperado[1]
    igual = abs(v - esperado) <= c.get("folga", 1e-6) * abs(esperado)
    return igual if teste == "igual" else not igual


def principal(argv=None):
    a = argparse.ArgumentParser()
    a.add_argument("--base", required=True)
    a.add_argument("--painel")
    a.add_argument("--reapresentado")
    a.add_argument("--saida", required=True)
    a.add_argument("--casos", default=str(Path(__file__).resolve().parent / "casos_conhecidos.json"))
    a = a.parse_args(argv)
    casos = json.loads(Path(a.casos).read_text("utf8"))["casos"]
    linhas = []
    for nome, caminho in (("base", a.base), ("painel", a.painel), ("reapresentado", a.reapresentado)):
        meus = [c for c in casos if c["tabela"] == nome]
        t = pd.read_parquet(caminho) if caminho else None
        dia = "signal_date" if nome == "base" else "reference_date"
        if t is not None:
            t = t.assign(_dia=t[dia].astype(str).str[:10]).drop_duplicates(["company_id", "_dia"]).set_index(["company_id", "_dia"])
        for c in meus:
            chave = (c["company_id"], c["data"])
            if t is None or c["coluna"] not in t:
                situacao, v = "nao_rodou", None
            elif chave not in t.index:
                situacao, v = "ausente", None
            else:
                v = t.at[chave, c["coluna"]]
                situacao = "passa" if confere(c, v) else "reprova"
            linhas.append({**{k: c.get(k) for k in ("caso", "tabela", "company_id", "data", "coluna", "teste", "valor")}, "achado": v, "situacao": situacao, "fonte": c["fonte"]})
    r = pd.DataFrame(linhas)
    Path(a.saida).mkdir(parents=True, exist_ok=True)
    r.to_csv(Path(a.saida) / "casos_conhecidos.csv", index=False)
    print(r[["situacao", "caso", "company_id", "data", "coluna", "achado", "valor"]].to_string(index=False))
    print(r["situacao"].value_counts().to_dict())
    return int(r["situacao"].isin(["reprova", "nao_rodou"]).any())


if __name__ == "__main__":
    raise SystemExit(principal())
