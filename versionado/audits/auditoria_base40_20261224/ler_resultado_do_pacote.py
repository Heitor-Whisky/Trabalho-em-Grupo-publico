"""Mostra a DRE inteira e o lucro que abre o fluxo de caixa de cada pacote do RAD: a prova, dentro do próprio documento, de um lucro com sinal trocado.

Uso: python -I ler_resultado_do_pacote.py <pasta dos pacotes> <saida.csv> <número do documento> [<número> ...]

Não importa o pacote marketdata. A leitura é a de extrair_rad.py (nada do pacote é executado). Uma linha por conta, janela e escopo, em reais, com o sha256 do
arquivo da companhia. ``refeito`` é a soma das contas filhas: onde difere de ``valor``, a conta não fecha com as próprias filhas.
"""
import re
import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))  # python -I não põe a pasta do script no caminho
from extrair_rad import abre  # noqa: E402

LUCRO_NO_FLUXO = re.compile(r"lucro|preju|resultado", re.I)


def ler(caminho):
    sha, identidade, linhas = abre(caminho)
    t = pd.DataFrame(linhas, columns=["quadro", "escopo", "conta", "nome", "coluna", "inicio", "fim", "valor"]).drop(columns="coluna").drop_duplicates()
    t = t[(t["fim"] == identidade[1]) & ((t["quadro"] == "DRE") | (t["quadro"].str.startswith("DFC") & t["conta"].str.startswith("6.01") & t["nome"].str.contains(LUCRO_NO_FLUXO)))]
    t = t[t["valor"] != 0]
    chave = ["quadro", "escopo", "inicio"]
    filhas = t.assign(conta=t["conta"].str.rpartition(".")[0]).groupby([*chave, "conta"])["valor"].sum().rename("refeito")
    t = t.merge(filhas.reset_index(), on=[*chave, "conta"], how="left")
    return t.assign(documento=Path(caminho).stem, companhia=identidade[0], referencia=identidade[1], versao=identidade[2], sha256=sha)


def principal(pasta, saida, *numeros):
    partes, faltam = [], []
    for numero in numeros:
        achado = next((p for ext in (".zip", ".itr", ".dfp") if (p := Path(pasta) / f"{numero}{ext}").is_file()), None)
        partes.append(ler(achado)) if achado else faltam.append(numero)
    if partes:
        pd.concat(partes, ignore_index=True).to_csv(saida, index=False)
    print(len(partes), "documentos lidos; faltam:", " ".join(faltam) or "nenhum")
    return int(bool(faltam))


if __name__ == "__main__":
    raise SystemExit(principal(*sys.argv[1:]))
