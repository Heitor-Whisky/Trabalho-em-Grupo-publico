"""Procura nas versões substituídas o lucro com sinal trocado: uma despesa que entrou somando e que a versão seguinte corrigiu.

Uso: python -I procurar_sinal_trocado.py <pasta dos zips da CVM> <pasta com contas_rad.parquet> <base_principal.parquet> <saida.csv>

Não importa o pacote marketdata. Compara o lucro (3.11) de cada versão substituída com o da versão que sobrou. Só olha documento em que o ativo, o patrimônio e
o caixa das operações são iguais nas duas versões: aí a mudança é só da demonstração do resultado. A prova é a conta: a diferença é o dobro exato de uma linha
da versão que sobrou, até 2 mil reais de arredondamento. Mudança sem essa coincidência sai com ``dobro_de`` vazio, para leitura: não é erro provado.
"""
import io
import sys
import zipfile
from pathlib import Path

import pandas as pd

CHAVE = ["company_id", "tipo", "DT_REFER", "escopo"]
FOLGA = 2000.0  # reais
SAIDA = ["documento", "escopo", "inicio", "lucro_publicado", "lucro_que_sobrou", "diferenca", "dobro_de", "linha_da_base"]


def resultado_que_sobrou(zips, documentos):
    """As linhas da DRE da versão que os dados abertos guardam, no período do próprio documento."""
    partes = []
    for (tipo, ano), g in documentos.groupby(["tipo", documentos["DT_REFER"].str[:4]]):
        with zipfile.ZipFile(Path(zips) / f"{tipo.lower()}_cia_aberta_{ano}.zip") as z:
            for escopo in ("con", "ind"):
                t = pd.read_csv(io.BytesIO(z.read(f"{tipo.lower()}_cia_aberta_DRE_{escopo}_{ano}.csv")), sep=";", encoding="latin-1", dtype=str, quoting=3)
                t = t[t["ORDEM_EXERC"].eq("ÚLTIMO")].assign(company_id=lambda x: "BR_CVM_" + x["CD_CVM"].str.zfill(6), tipo=tipo, escopo=escopo)
                t = t.merge(g[["company_id", "DT_REFER"]].drop_duplicates(), on=["company_id", "DT_REFER"])
                valor = t["VL_CONTA"].astype(float) * t["ESCALA_MOEDA"].eq("MIL").map({True: 1000.0, False: 1.0}).astype(float)
                partes.append(t.assign(v=valor, inicio=t["DT_INI_EXERC"])[[*CHAVE, "VERSAO", "CD_CONTA", "DS_CONTA", "inicio", "v"]])
    return pd.concat(partes, ignore_index=True)


def principal(zips, cvm, base, saida):
    rad = pd.read_parquet(Path(cvm) / "contas_rad.parquet")
    abertas = pd.read_parquet(Path(cvm) / "contas.parquet")
    rad, abertas = (t[(t["DT_FIM_EXERC"] == t["DT_REFER"]) & t["CD_CONTA"].isin(["1", "2.03", "3.11", "6.01"]) & (t["quadro"] != "DMPL")].assign(inicio=t["inicio"].fillna("")) for t in (rad, abertas))
    abertas = abertas.sort_values("VERSAO").drop_duplicates([*CHAVE, "CD_CONTA", "inicio"], keep="last")
    m = rad.merge(abertas[[*CHAVE, "CD_CONTA", "inicio", "valor"]], on=[*CHAVE, "CD_CONTA", "inicio"], suffixes=("", "_sobrou"))
    documento = [*CHAVE, "VERSAO"]
    # a versão antiga e a nova podem vir em escalas diferentes: o ativo diz o fator
    ativo = m[m["CD_CONTA"] == "1"].set_index(documento)
    fator = (ativo["valor_sobrou"] / ativo["valor"]).between(980, 1020).map({True: 1000.0, False: 1.0}).rename("fator")
    m = m.merge(fator.reset_index(), on=documento)
    m["diferenca"] = m["valor"] * m["fator"] - m["valor_sobrou"]
    outras = m[m["CD_CONTA"] != "3.11"]
    igual = outras["diferenca"].abs().le(FOLGA).groupby([outras[c] for c in documento]).all().rename("resto_igual")
    x = m[(m["CD_CONTA"] == "3.11") & (m["diferenca"].abs() > FOLGA)].merge(igual.reset_index(), on=documento)
    x = x[x["resto_igual"]].copy()
    if x.empty:
        pd.DataFrame(columns=SAIDA).to_csv(saida, index=False)
        print("nenhum lucro mudou com o resto igual")
        return 0
    dre = resultado_que_sobrou(zips, x[["company_id", "tipo", "DT_REFER"]].drop_duplicates())
    b = pd.read_parquet(base, columns=["observation_document", "source_scope_label"])
    usados = set(b["observation_document"].str.rsplit("|", n=1).str[0] + "|" + b["source_scope_label"].eq("Consolidado").map({True: "con", False: "ind"}))
    linhas = []
    for t in x.itertuples():
        d = dre[(dre["company_id"] == t.company_id) & (dre["tipo"] == t.tipo) & (dre["DT_REFER"] == t.DT_REFER) & (dre["escopo"] == t.escopo) & (dre["inicio"] == t.inicio)]
        d = d[(d["v"].abs() * 2 - abs(t.diferenca)).abs().le(FOLGA) & d["v"].ne(0)]
        chave = f"{t.company_id}|{t.tipo}|{t.DT_REFER}|{t.VERSAO}"
        linhas.append({"documento": chave, "escopo": t.escopo, "inicio": t.inicio, "lucro_publicado": t.valor * t.fator, "lucro_que_sobrou": t.valor_sobrou, "diferenca": t.diferenca,
                       "dobro_de": "; ".join(f"{c} {n}: {v:.0f}" for c, n, v in zip(d["CD_CONTA"], d["DS_CONTA"], d["v"])), "linha_da_base": f"{chave}|{t.escopo}" in usados})
    s = pd.DataFrame(linhas)[SAIDA].sort_values(["dobro_de", "linha_da_base", "documento"], ascending=[False, False, True])
    s.to_csv(saida, index=False)
    print(len(s), "lucros mudaram com o resto igual;", int(s["dobro_de"].ne("").sum()), "com sinal trocado")
    return 0


if __name__ == "__main__":
    raise SystemExit(principal(*sys.argv[1:]))
