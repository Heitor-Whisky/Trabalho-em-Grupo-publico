"""Extrai dos zips de DFP e ITR dos dados abertos da CVM todas as janelas das contas que a auditoria refaz: o período do documento e o comparativo.

Uso: python -I extrair_janelas.py <pasta dos zips> <pasta de saída> [<processos, padrão 1>]

Complementa extrair_cvm.py, que guarda só o período do próprio documento. Não importa o pacote marketdata, de propósito.
Saída: janelas.parquet, em reais, uma linha por documento, escopo, conta e janela (``inicio`` vazio nos saldos).
"""
import sys
import zipfile
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))  # python -I não põe a pasta do script no caminho
from extrair_cvm import CONTAS, ESCALA, ler  # noqa: E402

COLUNAS = ["company_id", "tipo", "DT_REFER", "VERSAO", "escopo", "quadro", "CD_CONTA", "ordem", "inicio", "fim", "valor"]


def um_zip(caminho):
    tipo, ano = caminho.name[:3].upper(), caminho.stem[-4:]
    partes = []
    with zipfile.ZipFile(caminho) as z:
        for quadro, codigos in CONTAS.items():
            for escopo in ("con", "ind"):
                nome = f"{tipo.lower()}_cia_aberta_{quadro}_{escopo}_{ano}.csv"
                if nome not in z.namelist():
                    continue
                t = ler(z, nome)
                t = t[t["CD_CONTA"].isin(codigos)]
                partes.append(pd.DataFrame({
                    "company_id": "BR_CVM_" + t["CD_CVM"].str.strip().str.zfill(6), "tipo": tipo, "DT_REFER": t["DT_REFER"], "VERSAO": t["VERSAO"].astype(int),
                    "escopo": escopo, "quadro": quadro[:3], "CD_CONTA": t["CD_CONTA"], "ordem": t["ORDEM_EXERC"].str[:3],
                    "inicio": t["DT_INI_EXERC"] if "DT_INI_EXERC" in t else None, "fim": t["DT_FIM_EXERC"],
                    "valor": pd.to_numeric(t["VL_CONTA"]) * t["ESCALA_MOEDA"].map(ESCALA)}))
    return pd.concat(partes, ignore_index=True)[COLUNAS]


def principal(pasta, saida, processos=1):
    zips = sorted([*Path(pasta).glob("dfp_cia_aberta_20??.zip"), *Path(pasta).glob("itr_cia_aberta_20??.zip")])
    if processos == 1:
        partes = [um_zip(z) for z in zips]
    else:
        with ProcessPoolExecutor(processos) as fila:
            partes = list(fila.map(um_zip, zips))
    t = pd.concat(partes, ignore_index=True).drop_duplicates()
    Path(saida).mkdir(parents=True, exist_ok=True)
    t.to_parquet(Path(saida) / "janelas.parquet")
    print(len(zips), "zips,", len(t), "janelas; sem valor:", int(t["valor"].isna().sum()))


if __name__ == "__main__":
    principal(sys.argv[1], sys.argv[2], int(sys.argv[3]) if len(sys.argv) > 3 else 1)
