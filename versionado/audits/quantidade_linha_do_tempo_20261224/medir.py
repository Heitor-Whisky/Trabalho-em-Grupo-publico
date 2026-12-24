"""Quantidade de ações de cada linha mensal contra a linha do tempo do capital social do FRE (dados abertos da CVM). Só leitura.

Uso: python medir.py <tabela de linhas (.parquet ou .csv.gz)> <pasta com fre_cia_aberta_AAAA.zip> <saida.csv>

Linha do tempo de uma companhia: cada data em que o capital emitido foi aprovado, com o total de ações, em qualquer versão de qualquer FRE. Para o fim de cada mês
vale a última aprovação até ele. É caso o bloco de meses em que a linha difere mais de 5% desse total e a própria série chega a ele (até 1%) em no máximo 18 meses,
sem outra aprovação no meio: sinal de que a mudança já existia e entrou tarde. A conferência usa documento posterior ao mês e não corrige nada: a data do FRE pode ser
a da deliberação, e não a da homologação, então cada caso pede leitura.
"""
import io
import re
import sys
import zipfile
from pathlib import Path

import pandas as pd

LIMITE, CHEGADA, MESES = 0.05, 0.01, 18


def fre(pasta: Path) -> pd.DataFrame:
    partes = []
    for arquivo in sorted(pasta.glob("fre_cia_aberta_*.zip")):
        ano = re.search(r"(\d{4})", arquivo.stem).group(1)
        z = zipfile.ZipFile(arquivo)
        nome = f"fre_cia_aberta_capital_social_{ano}.csv"
        if nome not in z.namelist():
            continue
        ler = lambda n: pd.read_csv(io.BytesIO(z.read(n)), sep=";", encoding="latin1", dtype=str)
        partes.append(ler(nome).merge(ler(f"fre_cia_aberta_{ano}.csv")[["ID_DOC", "CD_CVM", "DT_RECEB"]], left_on="ID_Documento", right_on="ID_DOC"))
    d = pd.concat(partes)
    d = d[d.Tipo_Capital == "Capital Emitido"].copy()
    d["total"] = pd.to_numeric(d.Quantidade_Total_Acoes, errors="coerce")
    d["data"] = pd.to_datetime(d.Data_Autorizacao_Aprovacao, errors="coerce")
    d["company_id"] = "BR_CVM_" + d.CD_CVM.str.zfill(6)
    d = d[(d.total > 0) & d.data.notna()].sort_values("DT_RECEB")
    return d.drop_duplicates(["company_id", "data", "total"])[["company_id", "data", "total", "ID_DOC", "DT_RECEB"]]


def main(tabela: str, pasta: str, saida: str) -> None:
    cap = pd.read_parquet(tabela) if tabela.endswith(".parquet") else pd.read_csv(tabela, low_memory=False)
    cap = cap[cap.finalidade == "mensal"].copy()
    cap["emit"] = cap.emitidas_ON.fillna(cap.q_ON).fillna(0) + cap.emitidas_PN.fillna(cap.q_PN_total).fillna(0)
    cap["circ"] = cap.q_ON.fillna(0) + cap.q_PN_total.fillna(0)
    cap = cap[cap.emit > 0].sort_values(["company_id", "ano_mes"])
    grupos = {k: g for k, g in fre(Path(pasta)).groupby("company_id")}
    perto = lambda r, t, x: min(abs(r.emit / t - 1), abs(r.circ / t - 1)) <= x
    casos, medidas = [], 0
    for cia, linhas in cap.groupby("company_id"):
        g = grupos.get(cia)
        if g is None:
            continue
        aprov = []
        L = list(linhas.itertuples())
        for r in L:
            ate = g[g.data <= pd.Period(str(r.ano_mes), "M").to_timestamp("M")]
            aprov.append(ate[ate.data == ate.data.max()] if len(ate) else None)
        medidas += sum(a is not None for a in aprov)
        for i, (r, a) in enumerate(zip(L, aprov)):
            if a is None or any(perto(r, t, LIMITE) for t in a.total):
                continue
            for j in range(i + 1, min(i + 1 + MESES, len(L))):
                if aprov[j] is None or aprov[j].data.iloc[0] != a.data.iloc[0]:
                    break
                certo = [t for t in a.total if perto(L[j], t, CHEGADA)]
                if certo:
                    doc = a[a.total == certo[0]].iloc[0]
                    casos.append({"company_id": cia, "ano_mes": r.ano_mes, "acoes_da_linha": r.emit, "acoes_aprovadas": certo[0], "razao": round(r.emit / certo[0], 4),
                                  "aprovado_em": doc.data.date(), "fre": doc.ID_DOC, "fre_recebido": doc.DT_RECEB, "serie_chega_em": L[j].ano_mes,
                                  "valor_da_linha": r.me_documental, "documento_da_linha": r.doc_ON, "causa_sem_valor": getattr(r, "causa_sem_valor", "")})
                    break
    c = pd.DataFrame(casos)
    c.to_csv(saida, index=False, lineterminator="\n")
    v = c[c.valor_da_linha.notna()]
    print(f"linhas: {len(cap)}; medidas: {medidas}; casos: {len(c)} em {c.company_id.nunique()} companhias; com valor: {len(v)} em {v.company_id.nunique()}")


if __name__ == "__main__":
    main(*sys.argv[1:4])
