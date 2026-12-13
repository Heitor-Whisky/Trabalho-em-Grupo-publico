"""Triagem da quantidade de ações do valor de mercado (auditoria de 28/11/2026) e decisões por linha.

Executar da raiz: python data/audits/auditoria_20261128/curadoria_capitalizacao/triagem_quantidade.py

Regra, igual para todas as companhias. Para cada linha da base viva com valor de mercado, desde a formação de 31/03/2020:
- usada: a quantidade em circulação da linha mensal da capitalização (ON mais PN);
- anterior: a composição do capital do ITR ou DFP de data de referência mais recente entre os entregues até a formação (DT_RECEB <= formação);
- seguinte: a composição do primeiro ITR ou DFP com data de referência igual ou posterior à formação, só para conferir.
A composição vem em unidades ou em milhares conforme a companhia; cada total é posto na escala da quantidade usada pela potência de 1000 mais
próxima. Uma razão fora de 1/1,15 a 1,15 conta como diferença.

Classes: usada_confere (usada e seguinte concordam); anterior_confere (a usada difere da seguinte e a anterior concorda com ela: há documento
entregue até a data com a quantidade certa); nenhuma_confere (as duas diferem da seguinte: houve mudança real depois do documento anterior, ou
não há documento anterior na safra); sem_seguinte.

A classe é só triagem. Cada decisão `corrigir` de DECISOES é conferida de novo aqui (classe anterior_confere, documento entregue até a data,
valor atual igual a quantidade vezes preço) e o valor proposto é a quantidade do documento anterior vezes o preço de cada classe. Uma linha com
grupamento ou desdobramento aplicado pelo motor só é corrigida quando a cadeia de documentos posteriores mostra que o evento já estava no
documento; a razão em potência de 10 e o salto do preço são conferidos caso a caso (ver LEIA_ME).

Entradas (sha256 conferido): a base viva, a capitalização do Bloco 8 e os ZIPs DFP e ITR de 2020 a 2026 da safra de 24/11/2026.
Saídas: triagem_quantidade.csv (as linhas fora de usada_confere e de sem_seguinte) e decisoes_quantidade.csv. Só lê CSV de dentro dos ZIPs.
"""
import hashlib
import io
import math
import zipfile
from pathlib import Path

import pandas as pd

ROOT = Path.cwd()
O = Path(__file__).resolve().parent
BASE = ROOT / "data/live/bases/viva_20261125/observacoes_auditadas.parquet"
BASE_SHA256 = "b44cde6de69103fc7d67b58854b10a2b2156b88010dde2d3101fc47cd248fd41"
CAP = ROOT / "data/research/ff3_capitalizacao_bloco8_20261126/capitalizacao_documental_contemporanea.parquet"
CAP_SHA256 = "4c3a08361abf6162e7ea3acf01b14e3613b53f729ed88ae681edf2752352eb4e"
SAFRA = "data/raw/safras/20261124"
ZIPS = {
    "itr_2020": "4ca11b431eb21aa98f813a3c18086ca600f234f5eb0dcec0c51a8641fccbca0a", "itr_2021": "c8723d5ccd4a6e99e9bc1566f2a558139cee1c2d96e4b940c4bcbedcb46a173a",
    "itr_2022": "7c6311c2a0a832e97e089843600cf4972b4ebe9a21efddc450705547f8c74f73", "itr_2023": "8edfee11a299f60cf9cf900f03ee4a0b263a3b64893c85d63cbc50a6665bb18b",
    "itr_2024": "c2fb52cb213cf5fc09e75a47aec60fffe027e0e49ad630744861907842237189", "itr_2025": "133fd24d15a60e19a4ada78499148370d561d8506a6daea851f292010f18a5b2",
    "itr_2026": "bc09a9809f77bb66966d0ceff22dda1abde87e2f84bfdb668adc44146cf8da14", "dfp_2020": "8fb97d1887aed1e1e2d85e54cb133baf9f65b9f46f60fa8720f09c1f7a74362e",
    "dfp_2021": "64b8693b709538a0357c5179ae02231cb380d0000956ee57a873a21d4efda2e4", "dfp_2022": "9eb49d92587a031b72017678630cecd438e85ac59fdb38fae62a35fe4960899d",
    "dfp_2023": "504b124cb4073ff9e156ffca977565f10cd62589dbf9b1a716d433cddfc6651d", "dfp_2024": "bbe832918cc3bf3bbfeea1feb1acc9126e398f8e69ada5193bf70b17a0352d2a",
    "dfp_2025": "d0364bf186449b89b4f91ad4fb2947dcfc6403926cbbbfc80dbc2d45b544ff6b", "dfp_2026": "83fd5169daa0acc930c0a75cd49bdff1a615a66fec26d373be2be42862b6ae52",
}
LIMIT = math.log(1.15)
START = "2020-03-31"

# Decisões da auditoria. Chave: (company_id, formação). corrigir: a quantidade do documento anterior; anular: valor sem documento até a data;
# manter com pendente_documento: a prova está em documento que a pasta não tem (a linha fica como está até o documento ser lido).
DECISOES = [
    ("BR_CVM_023574", "2022-06-30", "corrigir", "fre_defasado", "alta",
     "O FRE anual (116391, 31/05/2022) repete 194.993.030 ações, a quantidade anterior ao aumento de capital de 2020. O ITR 1T22 e o ITR 2T22 trazem 285.443.030."),
    ("BR_CVM_023574", "2023-06-30", "corrigir", "fre_defasado", "alta",
     "O FRE anual (127746, 31/05/2023) repete 194.993.030 ações. O ITR 1T23 e o ITR 2T23 trazem 285.443.030."),
    ("BR_CVM_023574", "2024-06-30", "corrigir", "fre_defasado", "alta",
     "O FRE (135495, 04/04/2024) repete 194.993.030 ações. O ITR 1T24 e o ITR 2T24 trazem 285.443.030."),
    ("BR_CVM_021180", "2021-06-30", "corrigir", "fre_defasado", "alta",
     "O FRE (103723, 11/05/2021) traz 35.481.300 ações. O ITR 1T21, entregue três dias depois, traz 77.734 mil, e o ITR 2T21 traz 77.941 mil. Mesmo padrão da linha de 2022-06, corrigida na v17."),
    ("BR_CVM_025399", "2021-06-30", "corrigir", "fre_defasado", "alta",
     "O FRE (103758, 11/05/2021) traz 161.286.439 ações. O ITR 1T21 traz 236.286.439 e o ITR 2T21, 236.735.439."),
    ("BR_CVM_015253", "2021-03-31", "corrigir", "campo_do_formulario_errado", "alta",
     "A primeira versão da DFP 2020 (100862) traz 250.588.254 ON em circulação. O ITR 3T20, entregue antes, e o ITR 1T21 trazem 755.993.938 ON e 1.058.567.972 PN, sem evento no intervalo."),
    ("BR_CVM_012572", "2023-09-30", "corrigir", "evento_ja_contido_no_documento", "alta",
     "O motor aplica um grupamento de 2 para 1 sobre a quantidade do ITR 2T23 (130490). Os ITR 3T23 e 1T24 repetem 42.655 mil ON e 84.634 mil PN, e o grupamento de 4 para 1 de 2024 parte dessa quantidade (10.663 mil e 21.158 mil no ITR 2T24): o evento já estava no documento."),
    ("BR_CVM_020990", "2022-03-31", "corrigir", "fluxo_ja_contido_no_documento", "alta",
     "O motor soma 355,4 milhões de ações da incorporação da Lojas Americanas à quantidade da DFP 2021 (112049). A DFP 2021 traz 899.098.783 e o ITR 1T22, 899.856.948: a quantidade já incluía a incorporação."),
    ("BR_CVM_026620", "2024-12-31", "corrigir", "fluxo_ja_contido_no_documento", "media",
     "O motor soma 407,7 milhões de ações da incorporação da AES Brasil à quantidade do ITR 3T24 (142438, 1.000.000 mil). A DFP 2024 traz 1.044.978 mil: a emissão foi de 45 milhões. Vale a quantidade do último documento entregue até a data, 4,3% abaixo da DFP."),
    ("BR_CVM_025011", "2021-09-30", "corrigir", "fluxo_ja_contido_no_documento", "alta",
     "O motor soma 253,1 milhões de ações da incorporação da Hering à quantidade do ITR 2T21 (107668, 485.603.062). O ITR 3T21 traz 486.978.164."),
    ("BR_CVM_020788", "2025-09-30", "anular", "fluxo_de_incorporacao_sem_documento", "alta",
     "O motor soma 1.364,8 milhões de ações da incorporação da BRF à quantidade do ITR 2T25 (151373, 834.845.356), e chega a 2.199.654.000. O ITR 3T25, entregue depois da formação, traz 1.429.599.056. Nenhum documento da safra entregue até 30/09/2025 dá a quantidade nova: o valor fica NA, com causa (critério da Brisanet, Bloco 8). Volta com o documento da incorporação."),
]
PENDENTES = [
    ("BR_CVM_008575", "LEVE3", "2012-06-30;2012-09-30;2012-12-31;2013-03-31", "evento_ja_contido_no_documento",
     "Desdobramento de 1 para 3 de maio de 2012 aplicado sobre o FRE 16301 v12 (19/04/2012): 384.925.500 = 3 x 128.308.500. O FRE 26409 (29/04/2013) traz 128.308.500 sem evento no intervalo, e o fechamento bruto da B3 vai de 62,00 a 20,50 no desdobramento. Valor 3 vezes maior. Falta ler o quadro de capital do FRE 16301 v12 ou a composição do ITR 2T12: os ZIPs de 2011 a 2019 não trazem a composição do capital."),
    ("BR_CVM_008656", "GOAU3", "2015-12-31;2016-03-31", "nao_examinado",
     "me_documental de 0,654 bi contra me_reconstruida de 1,459 bi, do próprio insumo. Sem composição do capital na safra para 2015 e 2016."),
    ("BR_CVM_011258", "TELB4", "2018-03-31", "nao_examinado",
     "q_PN de 18.565.123 contra 10.332.711 nos meses vizinhos. Sem composição do capital na safra para 2018."),
    ("BR_CVM_004537", "CGRA3", "2020-06-30", "campo_do_formulario_errado",
     "O FRE 94077 v5 (17/06/2020) traz 7.350.361 PN em tesouraria. Os ITR de 2020 trazem 297.600, mas a versão do ITR 1T20 que a safra guarda é a 2, entregue em 09/07/2020, depois da formação. Falta a versão 1 do ITR 1T20 ou a DFP 2019."),
    ("BR_CVM_021636", "RNEW3", "2022-12-31;2023-03-31", "documento_mais_novo_ignorado",
     "Usadas 55.521.868 ON e 53.958.180 PN, da DFP 2021. O ITR 3T22 traz 122.073.879 e 122.073.867, mas a safra só guarda a versão 2, entregue em 12/05/2023. Falta a versão 1 do ITR 3T22."),
    ("BR_CVM_002437", "AXIA3", "2025-12-31", "nao_examinado",
     "Usadas 1.872.255.663 PN. O ITR 3T25 traz 272.721 mil e a DFP 2025, 863.703 mil. Houve emissão de PN em dezembro de 2025; falta o documento da emissão para saber a quantidade na data e a classe."),
]


def sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for block in iter(lambda: f.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


def composition():
    parts = []
    for key, expected in ZIPS.items():
        kind, year = key.split("_")
        path = ROOT / SAFRA / kind / f"{kind}_cia_aberta_{year}.zip"
        if sha256(path) != expected:
            raise SystemExit(f"{path.name} com outro sha256")
        with zipfile.ZipFile(path) as z:
            index = pd.read_csv(io.BytesIO(z.read(f"{kind}_cia_aberta_{year}.csv")), sep=";", encoding="latin-1", dtype=str)
            cap = pd.read_csv(io.BytesIO(z.read(f"{kind}_cia_aberta_composicao_capital_{year}.csv")), sep=";", encoding="latin-1", dtype=str)
        cap = cap.merge(index[["CNPJ_CIA", "DT_REFER", "VERSAO", "CD_CVM", "ID_DOC", "DT_RECEB"]].drop_duplicates(), on=["CNPJ_CIA", "DT_REFER", "VERSAO"], how="left")
        cap["kind"], cap["zip"] = kind.upper(), f"{SAFRA}/{kind}/{path.name}"
        parts.append(cap)
    k = pd.concat(parts, ignore_index=True)
    k = k[k["DT_RECEB"].notna()].copy()
    for c in [c for c in k.columns if c.startswith("QT_")]:
        k[c] = pd.to_numeric(k[c])
    k["company_id"] = "BR_CVM_" + k["CD_CVM"].str.zfill(6)
    k["ON"] = k["QT_ACAO_ORDIN_CAP_INTEGR"] - k["QT_ACAO_ORDIN_TESOURO"]
    k["PN"] = k["QT_ACAO_PREF_CAP_INTEGR"] - k["QT_ACAO_PREF_TESOURO"]
    return k.sort_values(["company_id", "DT_REFER", "VERSAO"])


def scale(total, reference):
    """Potência de 1000 que põe o total do documento na escala da quantidade usada."""
    if not (total and reference and total > 0 and reference > 0):
        return float("nan")
    return min([1e-6, 1e-3, 1.0, 1e3, 1e6], key=lambda s: abs(math.log(total * s / reference)))


def last(rows):
    return rows.sort_values("VERSAO").iloc[-1]


def triage():
    if sha256(BASE) != BASE_SHA256 or sha256(CAP) != CAP_SHA256:
        raise SystemExit("base viva ou capitalização com outro sha256")
    b = pd.read_parquet(BASE, columns=["company_id", "ticker", "formation_date", "market_value", "market_value_date", "complete_mercado"])
    b = b[b["market_value"].notna()].copy()
    b["formacao"] = pd.to_datetime(b["formation_date"]).dt.strftime("%Y-%m-%d")
    b["ano_mes"] = pd.to_datetime(b["market_value_date"]).dt.strftime("%Y-%m")
    b = b[b["formacao"] >= START]
    cols = ["company_id", "ano_mes", "q_ON", "q_PN", "q_PN_total", "p_ON", "p_PN", "me_documental", "doc_ON", "tipo_doc_ON", "ref_ON", "n_eventos_ON", "n_fluxos_ON",
            "n_conversoes_ON", "n_eventos_PN", "n_fluxos_PN", "n_conversoes_PN", "correcao_v17", "correcao_bloco8"]
    c = pd.read_parquet(CAP)
    m = b.merge(c.loc[c["finalidade"] == "mensal", cols], on=["company_id", "ano_mes"], how="left")
    m["usada"] = m["q_ON"].fillna(0) + m["q_PN_total"].fillna(0)
    m["eventos_do_motor"] = m[[x for x in cols if x.startswith("n_")]].fillna(0).sum(axis=1).astype(int)
    k = composition()
    by_company = {cid: g for cid, g in k.groupby("company_id")}
    out = []
    for r in m.itertuples():
        g = by_company.get(r.company_id)
        row = dict.fromkeys(["ant_doc", "ant_tipo", "ant_ref", "ant_versao", "ant_entrega", "ant_zip", "ant_ON", "ant_PN", "seg_ref", "seg_entrega", "seg_ON", "seg_PN"])
        if g is not None:
            before = g[g["DT_RECEB"] <= r.formacao]
            if len(before):
                d = last(before[before["DT_REFER"] == before["DT_REFER"].max()])
                s = scale(d.ON + d.PN, r.usada)
                row.update(ant_doc=d.ID_DOC, ant_tipo=d.kind, ant_ref=d.DT_REFER, ant_versao=d.VERSAO, ant_entrega=d.DT_RECEB, ant_zip=d.zip, ant_ON=d.ON * s, ant_PN=d.PN * s)
            after = g[g["DT_REFER"] >= r.formacao]
            if len(after):
                d = last(after[after["DT_REFER"] == after["DT_REFER"].min()])
                s = scale(d.ON + d.PN, r.usada)
                row.update(seg_ref=d.DT_REFER, seg_entrega=d.DT_RECEB, seg_ON=d.ON * s, seg_PN=d.PN * s)
        out.append(row)
    m = pd.concat([m.reset_index(drop=True), pd.DataFrame(out)], axis=1)
    for c in ["ant_ON", "ant_PN", "seg_ON", "seg_PN"]:
        m[c] = pd.to_numeric(m[c])
    m["anterior"], m["seguinte"] = m["ant_ON"] + m["ant_PN"], m["seg_ON"] + m["seg_PN"]

    def classe(r):
        if not (r.usada > 0 and r.seguinte > 0):
            return "sem_seguinte"
        if abs(math.log(r.usada / r.seguinte)) <= LIMIT:
            return "usada_confere"
        if r.anterior > 0 and abs(math.log(r.anterior / r.seguinte)) <= LIMIT:
            return "anterior_confere"
        return "nenhuma_confere"
    m["classe"] = m.apply(classe, axis=1)
    m["usada_sobre_seguinte"] = m["usada"] / m["seguinte"]
    return m


def decisions(m):
    rows = []
    for cid, formacao, decisao, regra, confianca, evidencia in DECISOES:
        hit = m[(m["company_id"] == cid) & (m["formacao"] == formacao)]
        if len(hit) != 1:
            raise SystemExit(f"{cid} {formacao}: linha ausente ou repetida")
        r = hit.iloc[0]
        if isinstance(r.correcao_v17, str) or isinstance(r.correcao_bloco8, str):
            raise SystemExit(f"{cid} {formacao}: linha já corrigida")
        pn = 0.0 if not r.q_PN_total else r.q_PN_total * r.p_PN
        if abs(r.q_ON * r.p_ON + pn - r.me_documental) > 1e-6 * r.me_documental or (r.q_PN_total and r.q_PN_total != r.q_PN):
            raise SystemExit(f"{cid} {formacao}: o valor atual não é quantidade vezes preço de ON e de uma PN")
        if not r.ant_entrega or r.ant_entrega > formacao:
            raise SystemExit(f"{cid} {formacao}: sem documento entregue até a data")
        proposto = ""
        if decisao == "corrigir":
            if r.classe != "anterior_confere":
                raise SystemExit(f"{cid} {formacao}: classe {r.classe}")
            proposto = f"{r.ant_ON * r.p_ON + (0.0 if not r.ant_PN else r.ant_PN * r.p_PN):.2f}"
        elif r.classe != "nenhuma_confere":
            raise SystemExit(f"{cid} {formacao}: anular com classe {r.classe}")
        zip_path = r.ant_zip
        rows.append(dict(company_id=cid, ticker=r.ticker, formacao=formacao, ano_mes=r.ano_mes, me_atual=f"{r.me_documental:.2f}", me_proposto=proposto, decisao=decisao,
                         regra=regra, evidencia=evidencia, documento=r.ant_doc, tipo_documento=r.ant_tipo, referencia=r.ant_ref, entrega=r.ant_entrega,
                         q_ON_usada=round(r.q_ON), q_PN_usada=round(r.q_PN_total or 0), q_ON_documento=round(r.ant_ON), q_PN_documento=round(r.ant_PN),
                         q_ON_seguinte=round(r.seg_ON), q_PN_seguinte=round(r.seg_PN), zip=zip_path, zip_sha256=sha256(ROOT / zip_path), confianca=confianca))
    for cid, ticker, formacoes, regra, evidencia in PENDENTES:
        rows.append(dict(company_id=cid, ticker=ticker, formacao=formacoes, decisao="manter", regra="pendente_documento:" + regra, evidencia=evidencia, confianca="media"))
    return pd.DataFrame(rows)


def main():
    m = triage()
    print(m["classe"].value_counts().to_string())
    keep = ["company_id", "ticker", "formacao", "ano_mes", "complete_mercado", "classe", "usada", "anterior", "seguinte", "usada_sobre_seguinte", "tipo_doc_ON", "doc_ON", "ref_ON",
            "eventos_do_motor", "ant_tipo", "ant_ref", "ant_doc", "ant_entrega", "seg_ref", "seg_entrega", "correcao_v17", "correcao_bloco8", "me_documental"]
    flagged = m[m["classe"].isin(["anterior_confere", "nenhuma_confere"])].sort_values(["company_id", "formacao"])
    flagged[keep].to_csv(O / "triagem_quantidade.csv", index=False, float_format="%.6g", lineterminator="\n")
    d = decisions(m)
    d.to_csv(O / "decisoes_quantidade.csv", index=False, lineterminator="\n")
    print(d[["ticker", "formacao", "decisao", "regra", "me_atual", "me_proposto"]].to_string(index=False))


if __name__ == "__main__":
    main()
