"""Extrai dos zips de dados abertos da CVM (DFP, ITR e FRE) o que a auditoria compara com a base.

Uso: python -I extrair_cvm.py <pasta dos zips> <pasta de saída>

Não importa o pacote marketdata, de propósito: a leitura é independente da do motor.
Saída: documentos.parquet (cada entrega, com a data de recebimento) e contas.parquet (contas do próprio
período do documento, em reais, por escopo) e capital.parquet (ações emitidas e em tesouraria do quadro de
composição do capital, que os dados abertos só trazem de 2020 em diante). Com os zips do FRE (fre_cia_aberta_AAAA.zip, 2010 em diante) na mesma
pasta, também capital_fre.parquet (cada posição e cada aumento do capital, por formulário) e tesouraria_fre.parquet. Dos zips do FRE só se abrem
essas tabelas: as de pessoas nunca são lidas.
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


def extrair_fre(pasta, saida):
    """Posições do capital (item 17.1), eventos (17.3), aumentos (17.2) e saldo em tesouraria no fim do exercício, de cada FRE."""
    zips = sorted(Path(pasta).glob("fre_cia_aberta_20??.zip"))
    if not zips:
        return
    indices, capital, tesouraria = [], [], []
    for caminho in zips:
        ano = caminho.stem[-4:]
        with zipfile.ZipFile(caminho) as z:

            def tabela(nome):
                arquivo = f"fre_cia_aberta_{nome}{ano}.csv"
                return ler(z, arquivo) if arquivo in z.namelist() else None

            def soma(t, dia, sufixo, tipo, origem):
                capital.append(pd.DataFrame({"CNPJ_CIA": t["CNPJ_Companhia"], "dia": dia, "on": t["Quantidade_Acoes_Ordinarias" + sufixo], "pn": t["Quantidade_Acoes_Preferenciais" + sufixo],
                                             "tipo": tipo, "origem": origem, "ano_fre": int(ano), "ID_DOC": t["ID_Documento"]}))

            indices.append(tabela("")[["CNPJ_CIA", "CD_CVM"]])
            t = tabela("capital_social_")
            t = t[t["Tipo_Capital"] != "Capital Autorizado"]
            soma(t, t["Data_Autorizacao_Aprovacao"], "", "estado", t["Tipo_Capital"])
            if (t := tabela("capital_social_desdobramento_")) is not None:
                soma(t, t["Data_Aprovacao"], "_Depois_Aprovacao", "estado", t["Tipo_Evento"])
            if (t := tabela("capital_social_aumento_")) is not None:
                soma(t, t["Data_Emissao"].fillna(t["Data_Deliberacao"]), "", "aumento", "Aumento")
            if (t := tabela("valor_mobiliario_tesouraria_movimentacao_")) is not None:
                t = t[t["Valor_Mobiliario"].str.startswith("A", na=False)]
                tesouraria.append(pd.DataFrame({"CNPJ_CIA": t["CNPJ_Companhia"], "dia": t["Data_Fim_Exercicio_Social"], "especie": t["Especie_Acao"].str[:3].map({"Ord": "on", "Pre": "pn"}),
                                                "quantidade": t["Quantidade_Final"], "ano_fre": int(ano)}))
        print(caminho.name, flush=True)
    codigo = pd.concat(indices).drop_duplicates("CNPJ_CIA", keep="last").set_index("CNPJ_CIA")["CD_CVM"]
    capital, tesouraria = pd.concat(capital, ignore_index=True), pd.concat(tesouraria, ignore_index=True)
    for t in (capital, tesouraria):
        t["company_id"] = "BR_CVM_" + t["CNPJ_CIA"].map(codigo).str.strip().str.zfill(6)
        # há data digitada com o ano 3013: fora do calendário vira vazio e sai
        t["dia"] = pd.to_datetime(t["dia"].where(t["dia"].between("1900", "2100")), errors="coerce").astype("datetime64[ns]")
        for c in t.columns.intersection(["on", "pn", "quantidade"]):
            t[c] = pd.to_numeric(t[c])
    capital = capital.fillna({"on": 0.0, "pn": 0.0}).dropna(subset=["company_id", "dia"])
    capital = capital[capital["on"] + capital["pn"] > 0].drop_duplicates(["company_id", "tipo", "ano_fre", "dia", "on", "pn"])
    chave = ["company_id", "dia", "especie"]
    tesouraria = tesouraria.dropna().groupby([*chave, "ano_fre"])["quantidade"].sum().reset_index().sort_values("ano_fre").drop_duplicates(chave, keep="last")
    tesouraria = tesouraria.pivot(index=["company_id", "dia"], columns="especie", values="quantidade").fillna(0.0).reset_index()
    capital.to_parquet(saida / "capital_fre.parquet")
    tesouraria.to_parquet(saida / "tesouraria_fre.parquet")
    print("FRE:", len(capital), "posições e aumentos,", len(tesouraria), "saldos em tesouraria")


def principal(pasta, saida):
    documentos, contas, capital = [], [], []
    for caminho in sorted([*Path(pasta).glob("dfp_cia_aberta_20??.zip"), *Path(pasta).glob("itr_cia_aberta_20??.zip")]):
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
    extrair_fre(pasta, saida)
    print(len(documentos), len(contas), "escala sem leitura:", int(contas["valor"].isna().sum()))


if __name__ == "__main__":
    principal(sys.argv[1], sys.argv[2])
