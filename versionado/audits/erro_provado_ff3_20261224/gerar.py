"""O desfecho das linhas em que o registro do erro provado e a FF3 2.25 (rodada final4, código 5cef5375) dão valores diferentes, pela regra do pesquisador de 24/12/2026 ("O documento
mais novo na data"). Lê a tabela da rodada e o registro, acha a divergência com o próprio passo 1 da capitalização e escreve o desfecho de cada linha lida em
versionado/live/capitalizacao/erro_provado_contra_base.csv. Só as linhas de documentos_da_base.csv (os documentos que a rodada leu em cada uma) foram lidas; uma divergência fora dela vai a
nao_lidas.csv, e segue parando a base inteira.

A causa sai das datas e das quantidades; os casos que elas não decidem estão em LEITURAS, um a um.

Uso, na raiz do repositório: python versionado/audits/erro_provado_ff3_20261224/gerar.py <linhas_e04_final4.csv.gz>, depois de montar_documentos.py
"""
import sys
from pathlib import Path

import polars as pl

from marketdata.live import capitalizacao as cap

REGRAS, AQUI = Path("versionado/live/capitalizacao"), Path(__file__).resolve().parent
BASE, REGISTRO, ESTRUTURA = cap.VALE_BASE, cap.VALE_REGISTRO, cap.VALE_ESTRUTURA
# (companhia, meses ou None para todos): (vale, causa, motivo)
LEITURAS = {
    ("005983", None): (BASE, "prova_incompleta", "as duas leem 4.500.000 ON e 9.000.000 PN, mas a conta do registro dobra o valor: dividiu o valor da linha inteira por cada classe e "
                                                 "somou as duas; a base usa o preço de cada classe e tira as 948.000 PN em tesouraria"),
    ("011991", None): (BASE, "prova_incompleta", "o registro corrigiu só a tesouraria da ON (107 ações, e não 107 mil) e deixou a PN fora do valor; a base corrige as duas e soma a PN"),
    ("020788", ("2017-01",)): (BASE, "prova_incompleta", "as duas contam o aumento homologado em 26/01/2017; o registro ainda desconta 509.301 ações em tesouraria, e o ITR de 30/09/2016 tem 1.281"),
    ("021334", ("2011-12",)): (BASE, "prova_incompleta", "as duas contam 5.217.268 ON em 31/12/2011; o registro não descontou as 5.000 em tesouraria da DFP de 2011"),
    ("021490", None): (REGISTRO, "leitura_da_base", "a mesma quantidade; só a unit negociava, e a base não usa o preço dela nesta linha"),
    ("021636", ("2013-08",)): (REGISTRO, "leitura_da_base", "a base não tem o aumento de 12/08/2013 nem o preço pela unit"),
    ("021636", None): (REGISTRO, "leitura_da_base", "a mesma quantidade; só a unit negociava, e a base não usa o preço dela nesta linha"),
    ("008672", ("2018-02",)): (REGISTRO, "leitura_da_base", "a base não tem a conversão das PN em ON, da assembleia de 18/01/2018"),
    ("019615", ("2019-10", "2019-11", "2019-12", "2020-01")): (REGISTRO, "leitura_da_base", "o ITR de 30/09/2019 traz 130 mil ações em tesouraria em escala trocada, e o balanço dele, R$ 956 mil, "
                                                                                          "mostra a certa (R$ 7,35 por ação); a base recua ao ITR de junho, sem nenhuma"),
    ("022349", ("2020-12", "2021-01", "2021-02")): (REGISTRO, "leitura_da_base", "a nota 18.2 do ITR de 30/09/2020 traz 3.679 ações em tesouraria; a base ainda tira as 65.000 do ITR de junho"),
    ("019569", None): (ESTRUTURA, "estrutura", "a quantidade da base já é a do documento; falta a fração da ON (1/35 da PN), que a regra da companhia em estruturais.json aplica"),
    ("014664", None): (ESTRUTURA, "estrutura", "falta somar a PN de classe U, que a regra da companhia em estruturais.json aplica"),
    ("016861", None): (BASE, "prova_incompleta", "as duas contam o aumento de 11/11/2011 (715.094.432 ações, metade de cada classe), mas o registro pôs as ações novas a R$ 9,02, a soma "
                                                 "das duas classes; o preço de cada uma é R$ 4,51"),
}
MOTIVOS = {"arredondamento": "a mesma quantidade; a diferença é o arredondamento de milhares",
           "documento_mais_novo": "a base já traz a correção do registro e lê posição mais recente",
           "prova_depois_da_data": "a base já traz a correção pelo documento que havia na data; o documento do registro chegou depois"}
PROPRIOS = {("021180", "2022-06"): "a base conta o aumento de 54.246.650 ações homologado em 25/03/2022; o ITR 114969, do registro, ainda trazia o capital de antes",
            ("000094", "2018-11"): "a ata do aumento de 27/11/2018 só foi entregue em 18/12/2018; na data vale a quantidade de antes",
            ("017973", "2012-09"): "a ata do aumento e da conversão de 28/09/2012 só foi entregue em 03/10/2012; na data vale a quantidade de antes",
            ("017973", "2012-11"): "as duas contam 364.549.255 ON e 575.914.320 PN; a base tira a tesouraria do ITR de setembro, e o registro ficou com uma mais antiga",
            ("023485", "2017-06"): "o registro conta as 368.046.576 ações da homologação entregue em 23/05/2017, e a base para em 366.490.593, do ITR de maio"}


# O documento que vale, quando não é o que a coluna da base mostra: a linha lê a quantidade curada dele
DOCUMENTOS = {("021180", "2022-06"): ("FRE 116643, entregue em 2022-05-31, com a ata da homologação (IPE 958971)", "2022-05-31"),
              **{("005983", m): ("demonstrações contábeis de 31/12/2009 (IPE 276088), entregue em 2011-02-14", "2011-02-14")
                 for m in ("2010-12", "2011-04", "2011-05", "2011-06", "2011-07", "2011-08")}}
# O documento da leitura, quando a base recua a um mais antigo que ele
LIDOS = {**{("019615", m): ("ITR 88803, entregue em 2019-10-24", "2019-10-24") for m in ("2019-10", "2019-11", "2019-12", "2020-01")},
         **{("022349", m): ("ITR 98404, entregue em 2020-11-12", "2020-11-12") for m in ("2020-12", "2021-01", "2021-02")}}
SAO_JOSE = "005983"  # três motivos: o registro sem valor, a tesouraria que ele não tira (2017) e, no resto, o valor em dobro


def motivo_da_sao_jose(depois) -> str:
    if depois is None:
        return "o registro deixa a linha vazia, e a base tem documento na data: 4.500.000 ON, 9.000.000 PN e as PN em tesouraria"
    if depois < 9e6:  # o valor sem erro é de R$ 5,6 a 6,1 milhões; o dobrado passa de 11
        return "as duas usam a mesma quantidade emitida e o mesmo preço; o registro não tira as PN em tesouraria"
    return LEITURAS[(SAO_JOSE, None)][2]


def desfecho(x: dict) -> tuple:
    cia, mes = x["company_id"][-6:], x["ano_mes"]
    fim = cap.data_da_linha(mes, x["finalidade"])
    na_data = [(x[p] or "", x[d], x[t]) for p, d, t in (("em_pub", "em_doc", "em_tipo"), ("t_pub", "t_doc", "t_tipo")) if (x[p] or "") <= fim]
    pub, doc, tipo = max(na_data) if na_data else ("", None, None)
    texto, v, depois = f"{tipo} {doc}, entregue em {pub}", x["me_linha_base"], x["depois"]
    if (cia, mes) in DOCUMENTOS:
        texto, pub = DOCUMENTOS[(cia, mes)]
        return BASE, "prova_incompleta", texto, pub, motivo_da_sao_jose(depois) if cia == SAO_JOSE else PROPRIOS[(cia, mes)]
    if v is None:
        return REGISTRO, "base_vazia", texto, pub, "a base deixa a linha sem valor, e o registro tem o valor com documento"
    if depois and abs(v / depois - 1) <= cap.ARREDONDAMENTO:
        return BASE, "arredondamento", texto, pub, MOTIVOS["arredondamento"]
    for chave in ((cia, True), (cia, None)):
        for (c, meses), lido in LEITURAS.items():
            if c == cia and (meses is None if chave[1] is None else meses is not None and mes in meses):
                texto, pub = LIDOS.get((cia, mes), (texto, pub))
                return lido[0], lido[1], texto, pub, motivo_da_sao_jose(depois) if cia == SAO_JOSE else lido[2]
    if x["destino_registro"]:
        t = max((p for p in na_data if p[1] == x["t_doc"]), default=(pub, doc, tipo))
        return REGISTRO, "documento_mais_novo", f"{t[2]} {t[1]}, entregue em {t[0]}", t[0], PROPRIOS.get(
            (cia, mes), "a tesouraria do documento do registro é mais recente que a do documento da base")
    causa = "prova_depois_da_data" if x["data_prova"] > fim else "documento_mais_novo"
    return BASE, causa, texto, pub, PROPRIOS.get((cia, mes), MOTIVOS[causa])


def main():
    tabela = pl.read_csv(sys.argv[1], infer_schema_length=0).with_columns(pl.col("me_documental").cast(pl.Float64))
    datas = pl.read_csv(REGRAS / cap.ERRO_PROVADO_DATAS, infer_schema_length=0)
    docs = pl.read_csv(AQUI / "documentos_da_base.csv", infer_schema_length=0)
    partes = []
    for arquivo, reg, finalidade in ((cap.ERRO_PROVADO, cap.ler_erro_provado(REGRAS), "mensal"), (cap.ERRO_PROVADO_DEZEMBRO, cap.ler_erro_provado_dezembro(REGRAS), "dezembro_formacao")):
        _, _, div, _ = cap.erro_provado_base_inteira(tabela, reg, finalidade)
        d = datas.filter(pl.col("arquivo") == arquivo).select("company_id", "ano_mes", pl.col("camada").alias("ultima"), "data_prova")
        partes.append(div.with_columns(pl.lit(finalidade).alias("finalidade"), pl.col("camada").str.split("+").list.last().alias("ultima")).join(d, on=["company_id", "ano_mes", "ultima"], how="left"))
    div = pl.concat(partes).join(docs, on=cap.KEY, how="left").with_columns(
        # lidas uma a uma: a tesouraria do documento do registro é a mais recente na data
        (pl.col("tesouraria_mais_nova") == "registro").fill_null(False).alias("destino_registro"))
    linhas, faltam = [], []
    for x in div.iter_rows(named=True):
        if x["em_doc"] is None and x["t_doc"] is None:
            faltam.append({k: x[k] for k in (*cap.KEY, "camada", "antes", "depois", "me_linha_base")})
        else:
            linhas.append(dict(zip(cap.CONTRA_BASE_COLUNAS, (*(x[k] for k in cap.KEY), x["me_linha_base"], *desfecho(x)))))
    saida = pl.DataFrame(linhas, schema={c: pl.Float64 if c == "me_linha_base" else pl.String for c in cap.CONTRA_BASE_COLUNAS}).sort(cap.KEY)
    saida.write_csv(REGRAS / cap.ERRO_PROVADO_CONTRA_BASE)
    if faltam:
        pl.DataFrame(faltam).sort(cap.KEY).write_csv(AQUI / "nao_lidas.csv")
    reg, dez = cap.ler_erro_provado(REGRAS), cap.ler_erro_provado_dezembro(REGRAS)
    lista = cap.ler_contra_base(REGRAS, reg, dez, cap.ler_erro_provado_datas(REGRAS, reg, dez))
    print(cap.contagem_contra_base(lista, tabela), "não lidas:", len(faltam))


if __name__ == "__main__":
    main()
