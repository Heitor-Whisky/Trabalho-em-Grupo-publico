"""Decisões das linhas que esperavam documento na auditoria de 28/11/2026, com os documentos da CVM baixados em 28/11/2026.

Executar da raiz: python data/audits/auditoria_20261128/documentos/decisoes_documentos.py
Lê composicao_documentos.csv e fontes/fontes.json (desta pasta) e a capitalização do Bloco 8; grava decisoes_documentos.csv, no formato de
curadoria_capitalizacao/decisoes_quantidade.csv. Não lê pacote nenhum: as quantidades vêm da tabela, que guarda o sha256 de cada arquivo.

A regra é a da auditoria, igual para todas as companhias: na formação vale a quantidade do documento da CVM entregue até a data com a posição
de capital mais recente (data de referência do ITR ou da DFP, data do capital no FRE), como no precedente NEXP3 da curadoria da v17; ela
substitui a usada quando as quantidades totais (ON mais PN) diferem em mais de 15%. Ações em circulação = capital integralizado (ou o quadro de capital do FRE) menos a
tesouraria. O valor proposto é a quantidade de cada classe vezes o preço da mesma classe que a capitalização já usa.
Um IPE (ata, fato relevante) serve de prova, e um documento entregue no próprio dia da formação conta, como no SHUL4 da curadoria da v17.
Travas (SystemExit): documento ausente da tabela ou do índice, sha256 diferente entre os dois, entrega depois da formação, frase do IPE
ausente do texto extraído, linha já corrigida antes, valor atual que não é quantidade vezes preço, diferença dentro do limite.
Substitui, nas mesmas linhas, a decisão `anular` da MBRF3 de 30/09/2025 e as entradas `manter` de decisoes_quantidade.csv.
"""
import csv
import json
import math
from pathlib import Path

import pandas as pd

ROOT = Path.cwd()
HERE = ROOT / "data/audits/auditoria_20261128/documentos"
TABLE, INDEX, OUT = HERE / "composicao_documentos.csv", HERE / "fontes/fontes.json", HERE / "decisoes_documentos.csv"
CAP = ROOT / "data/research/ff3_capitalizacao_bloco8_20261126/capitalizacao_documental_contemporanea.parquet"
LIMIT = math.log(1.15)

# (company_id, formação, regra, confiança, documento que dá a quantidade, documentos de apoio, frases exigidas {sequência: [trecho]}, evidência)
DECISOES = [
    ("BR_CVM_008575", "2012-06-30", "evento_ja_contido_no_documento", "alta", "16301", ["17019"], {},
     "O FRE 16301 v12 (19/04/2012) traz 128.308.500 ON integralizadas em 10/04/2012, já depois do desdobramento de 1 para 3. O FF3 aplicou o "
     "desdobramento de novo e chegou a 384.925.500. O ITR 1T12 (17019) traz 42.769.500 em 31/03/2012, que vezes 3 dá o mesmo número."),
    ("BR_CVM_008575", "2012-09-30", "evento_ja_contido_no_documento", "alta", "20132", ["16301"], {},
     "ITR 2T12 (20132, entregue em 06/08/2012): 128.308.500 ON, sem tesouraria. O FF3 usou 384.925.500, o FRE 16301 com o desdobramento aplicado de novo."),
    ("BR_CVM_008575", "2012-12-31", "evento_ja_contido_no_documento", "alta", "22194", ["16301"], {},
     "ITR 3T12 (22194, entregue em 07/11/2012): 128.308.500 ON, sem tesouraria. O FF3 usou 384.925.500, o FRE 16301 com o desdobramento aplicado de novo."),
    ("BR_CVM_008575", "2013-03-31", "evento_ja_contido_no_documento", "alta", "24838", ["16301", "26409"], {},
     "DFP 2012 (24838, entregue em 11/03/2013): 128.308.500 ON, sem tesouraria. O FRE 26409 (29/04/2013) repete o número."),
    ("BR_CVM_008656", "2015-12-31", "documento_mais_novo_ignorado", "alta", "52231", ["52121", "51172"], {},
     "FRE 52231 v10 (29/11/2015): capital de 17/11/2015 com 306.923.979 ON e 605.757.559 PN, e 6.258.200 PN em tesouraria. O número muda no FRE "
     "52121 v9 (20/11/2015). O FF3 ficou no FRE 46662 v4 (08/05/2015), com 137.618.994 ON e 275.062.544 PN."),
    ("BR_CVM_008656", "2016-03-31", "documento_mais_novo_ignorado", "alta", "54056", ["52231"], {},
     "DFP 2015 (54056, entregue em 15/03/2016): 306.923.979 ON e 605.757.559 PN, com 6.258.200 PN em tesouraria. O FF3 ficou no FRE 46662 v4 (08/05/2015)."),
    ("BR_CVM_011258", "2018-03-31", "evento_ja_contido_no_documento", "media", "72594", ["72151", "72293", "73539", "69736"], {},
     "DFP 2017 v3 (72594, entregue em 23/03/2018), igual às v1 e v2: 39.272.779 ON (193 em tesouraria) e 10.332.711 PN. O FF3 usou 18.565.123 PN, "
     "que é 10.332.711 + (10.332.711 − 2.100.299 do ITR 3T17): o aumento de capital de 11/01/2018, já contido na DFP, foi somado de novo."),
    ("BR_CVM_004537", "2020-06-30", "campo_do_formulario_errado", "alta", "91592", ["94077", "94518", "94671"], {},
     "DFP 2019 (91592, entregue em 16/03/2020): 23.100 ON e 297.600 PN em tesouraria. O FF3 usou 582.361 ON e 7.350.361 PN em tesouraria, do ITR "
     "1T20 v1 (94518, entregue em 30/06/2020 às 20h48), que pôs no campo de quantidade o saldo em reais da nota da DFP 2019. A v2 (94671, 09/07/2020) "
     "corrige para 23.100 e 297.600. O FRE 94077 v5 (17/06/2020) dá o mesmo capital, 8.174.413 ON e 11.926.570 PN."),
    ("BR_CVM_021636", "2022-12-31", "documento_mais_novo_ignorado", "alta", "121745", ["120326", "122502"], {},
     "ITR 3T22 v1 (121745, entregue em 10/11/2022): 122.073.879 ON e 122.073.867 PN, sem tesouraria. O FRE v6 (120326, 30/08/2022) já trazia esse "
     "capital, de 29/08/2022. O FF3 ficou no FRE 115485 v6 (17/05/2022), com 55.521.868 ON e 53.958.180 PN."),
    ("BR_CVM_021636", "2023-03-31", "documento_mais_novo_ignorado", "alta", "123434", ["124707"], {},
     "FRE 123434 v11 (09/02/2023): capital de 02/02/2023 com 124.741.981 ON e 124.741.975 PN, sem tesouraria. É a posição mais recente: a DFP 2022 v1 "
     "(124707, entregue em 28/03/2023) traz 122.073.879 e 122.073.867, mas retrata 31/12/2022. O FF3 ficou no FRE 115485 v6 (17/05/2022)."),
    ("BR_CVM_002437", "2025-12-31", "documento_mais_novo_ignorado", "alta", "154078", ["1460667", "1454311", "1459593"],
     {"1460667": ["4.361 ações preferenciais classe A1, 7.362.600 ações preferenciais classe B1 e 15.813.915 preferenciais classe C mantidas em tesouraria"]},
     "FRE 154078 v13 (29/12/2025): capital de 19/12/2025 com 2.028.544.286 ON e, por classe, 146.920 PNA, 279.941.393 PNB e 606.796.117 PNC, a "
     "bonificação aprovada em 08/12 e efetivada na AGE de 19/12. Tesouraria por classe no fato relevante de 22/12/2025 (IPE 1460667): 4.361 PNA, "
     "7.362.600 PNB e 15.813.915 PNC; ON 52.799.078, como no FRE. O FF3 estimou 1.593.265.442 PNC a partir do ITR 3T25."),
    ("BR_CVM_020788", "2025-09-30", "fluxo_ja_contido_no_documento", "alta", "152077", ["1425514", "1426142", "152072"],
     {"1425514": ["dividido em 1.437.644.362"], "1426142": ["há 6 (seis) ações atualmente em tesouraria"]},
     "Ata do conselho de 22/09/2025 (IPE 1425514): emissão de 602.799.006 ações na incorporação da BRF, capital dividido em 1.437.644.362 ON. "
     "Tesouraria de 6 ações no fato relevante de 24/09/2025 (IPE 1426142) e nos FRE v3 (152072) e v4 (152077), entregues em 30/09/2025. O FF3 somou "
     "as ações da incorporação pela vigência e chegou a 2.199.654.223. Substitui a decisão anular de decisoes_quantidade.csv."),
]

# Classes de PN que a capitalização separa, por companhia (coluna q_<classe> e p_<classe>); as demais usam q_PN e p_PN.
CLASSES_AXIA = {"PNA": ("146.920", "4.361", "1 = 146.920"), "PNB": ("279.941.393", "7.362.600", "2 = 279.941.393"),
                "PNC": ("606.796.117", "15.813.915", "3 = 606.796.117")}


def num(text):
    return int(text.replace(".", ""))


def outstanding(row):
    """Ações em circulação (ON, PN) de uma linha da tabela, na escala de unidades."""
    scale = 1000 if (row["escala"] or "").startswith("MIL") else 1
    if row["tipo_documento"] == "FRE":
        on, pn = row["q_ON_capital_social"], row["q_PN_capital_social"]
    else:
        on, pn = row["q_ON_integralizado"], row["q_PN_integralizado"]
    if not on:
        raise SystemExit(f"{row['sequencia']}: documento sem quantidade")
    return ((float(on) - float(row["q_ON_tesouraria"] or 0)) * scale, (float(pn or 0) - float(row["q_PN_tesouraria"] or 0)) * scale)


def main():
    table = {r["sequencia"]: r for r in csv.DictReader(TABLE.open(encoding="utf8", newline=""))}
    index = {str(e["sequencia"]): e for e in json.loads(INDEX.read_text("utf8")) if e.get("sequencia")}
    cap = pd.read_parquet(CAP)
    cap = cap[cap["finalidade"] == "mensal"]
    rows = []
    for cid, formacao, regra, confianca, doc, apoio, frases, evidencia in DECISOES:
        for seq in [doc, *apoio]:
            if seq not in table or seq not in index or table[seq]["sha256"] != index[seq]["sha256"] or table[seq]["company_id"] != cid:
                raise SystemExit(f"{cid} {formacao}: documento {seq} ausente, de outra companhia ou com sha256 diferente")
        for seq, trechos in frases.items():
            for t in trechos:
                if t not in table[seq]["observacao"]:
                    raise SystemExit(f"{cid} {formacao}: trecho ausente do IPE {seq}: {t}")
        used = [doc, *frases]
        entrega = max(table[s]["entrega"][:10] for s in used)
        if entrega > formacao:
            raise SystemExit(f"{cid} {formacao}: documento entregue depois da formação")
        hit = cap[(cap["company_id"] == cid) & (cap["ano_mes"] == formacao[:7])]
        if len(hit) != 1:
            raise SystemExit(f"{cid} {formacao}: linha mensal ausente ou repetida")
        r = hit.iloc[0]
        if isinstance(r.correcao_v17, str) or isinstance(r.correcao_bloco8, str):
            raise SystemExit(f"{cid} {formacao}: linha já corrigida")
        q_on, q_pn = outstanding(table[doc])
        if cid == "BR_CVM_002437":
            obs = table[doc]["observacao"]
            parts = {}
            for cls, (gross, tes, tag) in CLASSES_AXIA.items():
                if tag not in obs:
                    raise SystemExit(f"{cid}: classe {cls} ausente do quadro do FRE")
                parts[cls] = num(gross) - num(tes)
            if abs(sum(parts.values()) - q_pn) > 10:  # a tesouraria do IPE (23.180.876) difere da do FRE (23.180.871) em 5 ações
                raise SystemExit(f"{cid}: classes não somam a PN do FRE")
            atual = r.q_ON * r.p_ON + sum(r[f"q_{c}"] * r[f"p_{c}"] for c in parts)
            proposto = q_on * r.p_ON + sum(q * r[f"p_{c}"] for c, q in parts.items())
            q_pn = sum(parts.values())
        else:
            pn_col = "q_PNA" if pd.notna(r.get("q_PNA")) and r.get("q_PNA") else "q_PN"
            pn_used = 0.0 if not r.q_PN_total else r[pn_col]
            if r.q_PN_total and abs(r.q_PN_total - pn_used) > 1e-6 * r.q_PN_total:
                raise SystemExit(f"{cid} {formacao}: mais de uma classe de PN")
            atual = r.q_ON * r.p_ON + (pn_used * r.p_PN if pn_used else 0.0)
            proposto = q_on * r.p_ON + (q_pn * r.p_PN if q_pn else 0.0)
        if abs(atual - r.me_documental) > 1e-6 * r.me_documental:
            raise SystemExit(f"{cid} {formacao}: o valor atual não é quantidade vezes preço")
        if abs(math.log((q_on + q_pn) / (r.q_ON + (r.q_PN_total or 0)))) <= LIMIT:  # o limite vale para a quantidade total, como na triagem
            raise SystemExit(f"{cid} {formacao}: diferença dentro do limite de 15%")
        d = table[doc]
        rows.append(dict(company_id=cid, ticker=d["caso"], formacao=formacao, ano_mes=formacao[:7], me_atual=f"{r.me_documental:.2f}",
                         me_proposto=f"{proposto:.2f}", decisao="corrigir", regra=regra, evidencia=evidencia, documento=doc,
                         tipo_documento=d["tipo_documento"], referencia=d["referencia"], entrega=entrega, q_ON_usada=round(r.q_ON),
                         q_PN_usada=round(r.q_PN_total or 0), q_ON_documento=round(q_on), q_PN_documento=round(q_pn), q_ON_seguinte="", q_PN_seguinte="",
                         zip=f"data/audits/auditoria_20261128/documentos/fontes/{d['arquivo']}", zip_sha256=d["sha256"], confianca=confianca,
                         apoio=";".join(apoio)))
    out = pd.DataFrame(rows)
    out.to_csv(OUT, index=False, lineterminator="\n")
    print(out[["ticker", "formacao", "regra", "me_atual", "me_proposto", "q_ON_usada", "q_ON_documento", "q_PN_usada", "q_PN_documento", "entrega"]].to_string())


if __name__ == "__main__":
    main()
