"""Extrai dos zips de dados abertos da CVM (DFP e ITR) o que a auditoria compara com a base.

Uso: python -I extrair_cvm.py <pasta dos zips> <pasta de saída>

Não importa o pacote marketdata, de propósito: a leitura é independente da do motor.
Saída: documentos.parquet (cada entrega, com a data de recebimento) e contas.parquet (contas do próprio
período do documento, em reais, por escopo) e capital.parquet (ações emitidas e em tesouraria do quadro de
composição do capital, que os dados abertos só trazem de 2020 em diante).
"""
import io
import sys
import zipfile
from pathlib import Path

import pandas as pd

CONTAS = {
    "BPA": {"1", "1.01.01", "1.01.02"},
    "BPP": {"2", "2.01.04", "2.01.04.03", "2.02.01", "2.02.01.03", "2.03", "2.03.09"},
    "DRE": {"3.01", "3.11"},
    "DFC_MD": {"6.01"},
    "DFC_MI": {"6.01"},
}
ESCALA = {"MIL": 1000.0, "UNIDADE": 1.0}


def ler(z, nome, **kw):
    return pd.read_csv(io.BytesIO(z.read(nome)), sep=";", encoding="latin-1", dtype=str, quoting=3, **kw)


def principal(pasta, saida):
    documentos, contas, capital = [], [], []
    for caminho in sorted(Path(pasta).glob("*_cia_aberta_20??.zip")):
        tipo, ano = caminho.name[:3].upper(), caminho.stem[-4:]
        with zipfile.ZipFile(caminho) as z:
            nomes = z.namelist()
            indice = ler(z, f"{tipo.lower()}_cia_aberta_{ano}.csv")
            indice["tipo"] = tipo
            documentos.append(indice[["CD_CVM", "CNPJ_CIA", "DT_REFER", "VERSAO", "ID_DOC", "DT_RECEB", "tipo"]])
            nome = f"{tipo.lower()}_cia_aberta_composicao_capital_{ano}.csv"
            if nome in nomes:
                capital.append(ler(z, nome).assign(tipo=tipo))
            for quadro, codigos in CONTAS.items():
                for escopo in ("con", "ind"):
                    nome = f"{tipo.lower()}_cia_aberta_{quadro}_{escopo}_{ano}.csv"
                    if nome not in nomes:
                        continue
                    t = ler(z, nome)
                    t = t[t["CD_CONTA"].isin(codigos) & t["ORDEM_EXERC"].str.startswith("ÚLT")]
                    t = t.assign(
                        valor=pd.to_numeric(t["VL_CONTA"]) * t["ESCALA_MOEDA"].map(ESCALA), escopo=escopo, tipo=tipo, quadro=quadro[:3],
                        inicio=t["DT_INI_EXERC"] if "DT_INI_EXERC" in t else None)
                    contas.append(t[["CD_CVM", "DT_REFER", "VERSAO", "tipo", "escopo", "quadro", "CD_CONTA", "DS_CONTA", "inicio", "DT_FIM_EXERC", "valor"]])
            for escopo in ("con", "ind"):
                nome = f"{tipo.lower()}_cia_aberta_DMPL_{escopo}_{ano}.csv"
                if nome not in nomes:
                    continue
                t = ler(z, nome)
                # saldo final do patrimônio na mutação: serve de segunda testemunha quando a linha 2.03 do balanço vem errada
                t = t[t["CD_CONTA"].eq("5.07") & t["ORDEM_EXERC"].str.startswith("ÚLT") & t["COLUNA_DF"].isin(["Patrimônio Líquido Consolidado", "Patrimônio Líquido"])]
                t = t.sort_values("COLUNA_DF", key=lambda c: c.eq("Patrimônio Líquido")).drop_duplicates(["CD_CVM", "DT_REFER", "VERSAO"])
                t = t.assign(valor=pd.to_numeric(t["VL_CONTA"]) * t["ESCALA_MOEDA"].map(ESCALA), escopo=escopo, tipo=tipo, quadro="DMPL", inicio=t["DT_INI_EXERC"])
                contas.append(t[["CD_CVM", "DT_REFER", "VERSAO", "tipo", "escopo", "quadro", "CD_CONTA", "DS_CONTA", "inicio", "DT_FIM_EXERC", "valor"]])
        print(caminho.name, flush=True)
    documentos = pd.concat(documentos, ignore_index=True)
    contas = pd.concat(contas, ignore_index=True)
    capital = pd.concat(capital, ignore_index=True)
    codigo = documentos.drop_duplicates("CNPJ_CIA", keep="last").set_index("CNPJ_CIA")["CD_CVM"]
    capital["CD_CVM"] = capital["CNPJ_CIA"].map(codigo)
    capital = capital.dropna(subset=["CD_CVM"])
    for t in (documentos, contas, capital):
        t["company_id"] = "BR_CVM_" + t["CD_CVM"].str.strip().str.zfill(6)
        t["VERSAO"] = t["VERSAO"].astype(int)
    saida = Path(saida)
    saida.mkdir(parents=True, exist_ok=True)
    documentos.to_parquet(saida / "documentos.parquet")
    contas.to_parquet(saida / "contas.parquet")
    capital.to_parquet(saida / "capital.parquet")
    print(len(documentos), len(contas), "escala sem leitura:", int(contas["valor"].isna().sum()))


if __name__ == "__main__":
    principal(sys.argv[1], sys.argv[2])
