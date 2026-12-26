"""Tira do painel da Base 4.0 as células que a errata usa e grava o insumo que `montar.py` lê.

Entram as células do painel que já estão na errata e as que as medições dos PRs 219 a 239 mostram erradas na v17.
O painel da Base 4.0 e as medições não estão no git, por isso só o extrato é versionado.

    python versionado/audits/errata_v17_20261224/comparar_com_a_base_4_0.py --painel <pasta base40> --medicoes <pasta>
"""

from __future__ import annotations

import argparse
import re
from pathlib import Path

import numpy as np
import pandas as pd

RAIZ = Path(__file__).resolve().parents[3]
AQUI = Path(__file__).resolve().parent
SAIDA = AQUI / "insumos" / "base_4_0_contra_v17.csv"
CHAVE = ["visao", "company_id", "reference_date", "variavel"]
MEDICOES = ["sinal_trocado_pr219", "soma_das_partes_pr222", "lucro_dos_controladores_pr222",
            "divisao_e_complemento_pr226_pr231_pr238", "erros_de_conta_pr221_pr231", "depreciacao_zerada_pr239"]


def indexar(caminho: Path) -> pd.DataFrame:
    dados = pd.read_parquet(caminho)
    dados["reference_date"] = dados["reference_date"].astype(str).str[:10]
    return dados.set_index(["company_id", "reference_date"])


def valor(tabela: pd.DataFrame, chave: tuple[str, str], *colunas: str) -> float | None:
    """None quando a linha ou a coluna não existe; NaN quando a célula está vazia."""
    coluna = next((c for c in colunas if c in tabela.columns), None)
    if coluna is None or chave not in tabela.index:
        return None
    return float(pd.to_numeric(tabela.at[chave, coluna], errors="coerce"))


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--painel", type=Path, required=True)
    parser.add_argument("--medicoes", type=Path, required=True)
    args = parser.parse_args()
    v17 = indexar(RAIZ / "versionado/exports/v17_20261030/painel_fundamentos.parquet")
    nova = {"pit": indexar(args.painel / "painel_fundamentos.parquet"),
            "restated": indexar(args.painel / "painel_reapresentado.parquet")}

    lista = pd.read_csv(AQUI / "errata_v17.csv", low_memory=False)
    lista = lista[lista["onde"] != "base"]
    origem: dict[tuple[str, str, str, str], list[str]] = {}
    for r in lista.itertuples():
        origem[("restated" if r.onde == "painel, reapresentado" else "pit", r.company_id, r.data_referencia, r.variavel)] = []
    if SAIDA.exists():  # células que a comparação anterior já tirou da lista continuam no extrato
        for r in pd.read_csv(SAIDA, keep_default_na=False).itertuples():
            origem.setdefault((r.visao, r.company_id, r.reference_date, r.variavel), [])
    ja_listadas = set(origem)
    for nome in MEDICOES:
        medidas = pd.read_csv(args.medicoes / f"{nome}.csv", low_memory=False)
        prs = re.findall(r"pr(\d+)", nome)
        for r in medidas.itertuples():
            if not r.variable.startswith("round7__"):
                origem.setdefault((r.visao, r.company_id, r.reference_date, r.variable), []).extend(prs)

    linhas, sem_coluna = [], 0
    for (visao, company_id, referencia, variavel), prs in sorted(origem.items()):
        chave = (company_id, referencia)
        colunas = (variavel,) if visao == "pit" else (variavel, variavel + "_restated")
        depois = valor(nova[visao], chave, *colunas)
        if depois is None:
            continue
        antes = valor(v17, chave, colunas[-1])
        if prs and antes is None:
            sem_coluna += 1
        # A célula só medida entra quando a v17 tem um valor e a Base 4.0 dá outro, ou nenhum.
        nao_e_erro = antes is None or np.isnan(antes) or np.isclose(antes, depois, rtol=1e-6)
        if nao_e_erro and (visao, company_id, referencia, variavel) not in ja_listadas:
            continue
        linhas.append([visao, company_id, referencia, variavel, depois, " ".join(dict.fromkeys(prs))])
    dados = pd.DataFrame(linhas, columns=CHAVE + ["valor_base_4_0", "prs"])
    dados.to_csv(SAIDA, index=False, lineterminator="\n", float_format="%.12g")
    print(len(dados), "células;", sem_coluna, "medidas sem coluna no painel da v17")
    print(dados.groupby(["visao", dados["prs"] != ""]).size())


if __name__ == "__main__":
    main()
