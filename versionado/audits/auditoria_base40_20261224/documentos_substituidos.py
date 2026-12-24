"""As linhas cujo documento foi substituído: a CVM só publica as contas da última versão, e as anteriores estão nos pacotes do RAD.

Parte de conferir_base.py. Com contas_rad.parquet e janelas_rad.parquet (extrair_rad.py) na pasta dos dados da CVM, a versão substituída entra nas mesmas
conferências das outras (valor_* e doze_meses_*), com o mesmo rigor. O que ainda não tem pacote se compara aqui com a versão que sobrou, só como indício:
quando a reapresentação não mexeu na conta, os dois números são iguais. A lista do que falta sai em pacotes_do_rad.csv, pronta para extrair_rad.py.
"""
import pandas as pd
from comum import VER, perto


def junta_rad(cvm):
    """Soma às contas dos dados abertos as das versões que só o RAD tem. A mesma versão nos dois lados fica com os dados abertos."""
    for nome in ("contas", "janelas"):
        if f"{nome}_rad" in cvm and nome in cvm:
            chave = ["company_id", "tipo", "DT_REFER", "VERSAO"]
            nos_abertos = pd.MultiIndex.from_frame(cvm[nome][chave]).unique()
            rad = cvm[f"{nome}_rad"]
            cvm[nome] = pd.concat([cvm[nome], rad[~pd.MultiIndex.from_frame(rad[chave]).isin(nos_abertos)]], ignore_index=True)
    return cvm


def substituidos(b, cvm, r, sobrou, parcelas):
    """``sobrou``: {nome: (valor da base, valor da versão que sobrou)} nas linhas da base; ``parcelas``: versões que doze_meses.py pediu e não achou."""
    tem = pd.MultiIndex.from_frame(cvm["contas"][["company_id", "tipo", "DT_REFER", "VERSAO"]]).unique()
    d = cvm["documentos"].drop_duplicates("ID_DOC").set_index("ID_DOC")
    d = d.assign(com_contas=pd.MultiIndex.from_frame(d[["company_id", "tipo", "DT_REFER", "VERSAO"]]).isin(tem))
    ids = b["observation_document"].str.rsplit("|", n=1).str[-1]
    sem_contas = ids.map(d["com_contas"]).eq(False)
    linhas = b.loc[sem_contas, VER].assign(documento=b["observation_document"])
    difere = pd.Series("", linhas.index)
    comparados = pd.Series(0, linhas.index)
    for nome, (base, valor) in sobrou.items():
        base, valor = base.loc[linhas.index], valor.loc[linhas.index]
        ha = base.notna() & valor.notna()
        comparados += ha.astype(int)
        # a versão antiga e a nova podem vir em escalas diferentes
        ruim = ha & ~perto(base, valor, abs_=1000) & ~perto(base, valor * 1000, abs_=1000) & ~perto(base * 1000, valor, abs_=1000)
        difere = difere.where(~ruim, difere + nome + " ")
    linhas = linhas.assign(comparados=comparados, difere=difere.str.strip())
    com_rad = set(cvm["contas_rad"][["company_id", "tipo", "DT_REFER", "VERSAO"]].itertuples(index=False, name=None)) if "contas_rad" in cvm else set()
    lidas = int(ids.map(pd.Series([k in com_rad for k in d[["company_id", "tipo", "DT_REFER", "VERSAO"]].itertuples(index=False, name=None)], index=d.index)).eq(True).sum())
    total = lidas + len(linhas)
    r.grava("substituido_difere_da_que_sobrou", "Sem o pacote do RAD, o valor é o da versão que sobrou?", total, linhas[linhas["difere"] != ""], grave=False,
            nota="indício: a reapresentação mudou a conta, ou o valor está errado; só o pacote decide")
    r.grava("substituido_sem_pacote", "O documento substituído foi lido no pacote do RAD?", total, linhas, grave=False,
            nota=f"{lidas} linhas de documento substituído conferidas pelo pacote; as que faltam estão em pacotes_do_rad.csv")
    falta = pd.DataFrame([*((i, "linha") for i in ids[linhas.index]), *((i, "parcela dos doze meses") for i in parcelas)], columns=["ID_DOC", "uso"])
    falta = falta.groupby("ID_DOC")["uso"].agg(vezes="size", uso=lambda u: " e ".join(sorted(set(u)))).reset_index()
    decide = set(ids[linhas.index[linhas["difere"] != ""]])
    falta = falta.assign(mudou_na_reapresentacao=falta["ID_DOC"].isin(decide)).join(d[["company_id", "tipo", "DT_REFER", "VERSAO", "DT_RECEB"]], on="ID_DOC")
    falta.sort_values(["mudou_na_reapresentacao", "vezes"], ascending=False).to_csv(r.saida / "pacotes_do_rad.csv", index=False)
    print(f"faltam {len(falta)} pacotes do RAD: pacotes_do_rad.csv")
