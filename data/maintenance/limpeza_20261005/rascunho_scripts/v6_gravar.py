# -*- coding: utf-8 -*-
"""Grava data/audits/revisao_v11_20261004/evidencias/E10_subscricoes_direitos/verificacao.json (verificação adversarial do E10)."""
import datetime as dt
import json
from pathlib import Path

import polars as pl

ROOT = Path.cwd()
E10 = ROOT / "data/audits/revisao_v11_20261004/evidencias/E10_subscricoes_direitos"
SP = Path(__file__).resolve().parent
R = pl.read_csv(E10 / "reconstrucoes.csv", infer_schema_length=0).with_columns(pl.col("formation_date", "entry", "exit").str.to_date(),
                                                                              pl.col("return_v9", "retorno_reconstruido", "retorno_sem_direito").cast(pl.Float64))
W = pl.read_parquet(SP / "v1_janelas.parquet")
EV = pl.read_parquet(SP / "v1_eventos.parquet")
Y4 = pl.read_parquet(SP / "v4_yahoo.parquet")
MANTER = json.loads((SP / "v7_manter.json").read_text("utf8")) if (SP / "v7_manter.json").exists() else {"itens": [], "amostra": []}


def pct(x, k=2):
    return "NA" if x is None else (f"{100 * x:.{k}f}%").replace(".", ",")


def g(x, k=6):
    return "NA" if x is None else f"{x:.{k}g}".replace(".", ",")


def key(cid, fd):
    return f"{cid}|{fd}"


wmap = {(r["company_id"], r["formation_date"]): r for r in W.iter_rows(named=True)}
rmap = {(r["company_id"], r["formation_date"]): r for r in R.iter_rows(named=True)}
emap = {}
for e in EV.iter_rows(named=True):
    emap.setdefault((e["company_id"], e["formation_date"]), []).append(e)
ymap = {}
for y in Y4.iter_rows(named=True):
    ymap.setdefault((y["company_id"], y["formation_date"]), []).append(y)

itens = []

# ------------------------------------------------------------------ corrigir (71)
OVR_C = {
    ("BR_CVM_019100", dt.date(2019, 12, 31)): ("refutado", "suspender",
        "Ponta sem negócio: a saída é 31/03/2020, mas o último pregão do LIQO3 na série B3 é 23/03/2020 (volume de saída 0; a v11a marca adjusted_close_missing_at_endpoint). "
        "A regra de ponta da formação vale antes da reconstrução: a janela continua fora. O recálculo pelo direito confere (LIQO1 a R$ 0,01 em 05/02/2020, piso com banda de 0,82 pp; 7,3397468716 direitos por ação no aviso de 06/01/2020), "
        "mas com saída em 23/03 daria -50,97%, valor que não pode entrar."),
    ("BR_CVM_010472", dt.date(2019, 9, 30)): ("refutado", "suspender",
        "Reconstrução incompleta: no mesmo dia ex (11/11/2019) as ações SLED também ficaram ex-direito de preferência aos Bônus de Subscrição (parecer do CF e Anexo 1: 'as ações ... serão negociadas ex direito de preferência para a subscrição dos Bônus'; "
        "preferência assegurada aos acionistas, exceto controladores). O direito SLED12 (DIR BNS N2, BRSLEDD..., 11/11 a 03/12/2019, 1.665 negócios) fechou a R$ 0,03 e não foi somado; "
        "a quantidade de bônus por ação não está nos documentos baixados. Sem essa proporção, a condição 'proporção documentada para todo direito da janela' falha e a janela (fonte B3, fora na v9) continua suspensa. "
        "Limite inferior (só SLED2: 0,9413934974 PN a R$ 0,02): +24,32%; o SLED12 acrescentaria algo da ordem de 0,1 a 0,6 pp (estimativa pela diluição máxima de 27,94%, não documental)."),
}
SYM11 = {("BR_CVM_019569", d): "GOLL54.B3" for d in [dt.date(2014, 3, 31), dt.date(2019, 3, 31), dt.date(2019, 6, 30), dt.date(2021, 3, 31),
                                                   dt.date(2022, 3, 31), dt.date(2023, 6, 30), dt.date(2015, 6, 30), dt.date(2025, 3, 31)]}
SYM11[("BR_CVM_024112", dt.date(2024, 12, 31))] = "AZUL3.B3"
NOTAS_C = {
    ("BR_CVM_018465", dt.date(2021, 3, 31)): "Caso sensível: o +91,99% da v9 vem de fator espúrio do Yahoo. Pela COTAHIST, UGPA3 20,79 (01/04/2021) e 18,39 (30/06/2021): -11,54% só de preço. "
        "O UGPA1 é direito de aquisição de ações da Extrafarma (1,23352455546346 ações Extrafarma por UGPA3, aviso de 28/06/2021), não subscrição de Ultrapar; 1 negociação-dia (30/06/2021) a R$ 0,04, 3.566 negócios: +0,24 pp.",
    ("BR_CVM_012572", dt.date(2022, 9, 30)): "Caso sensível: 5,71503626 direitos por ação (registro B3 571,503626%, mesma classe; o aviso cita o percentual), RCSL1 a R$ 0,06 em 02/01/2023 (seis tiques, fora do piso). "
        "Banda de um tique 2,13 pp: acima de 1 pp sem piso, uma das 4 pendências do E10; passa pela regra, mas pede cenário de sensibilidade.",
    ("BR_CVM_009393", dt.date(2023, 9, 30)): "O dia ex é a própria saída (02/01/2024): os +12 pp vêm do fechamento do primeiro pregão do PMAM1 (R$ 0,12, 55 negócios) x 4,86080090302. Banda de um tique 1,0043 pp (> 1 pp, fora do piso): sensibilidade.",
    ("BR_CVM_020060", dt.date(2019, 3, 31)): "Banda de um tique 1,10 pp (> 1 pp, LUPA1 a R$ 0,02, fora do piso): sensibilidade.",
    ("BR_CVM_020702", dt.date(2020, 3, 31)): "Dois eventos; o segundo (25/06/2020, 1,323849891 direitos a R$ 0,16 em 30/06) tem banda de 1,29 pp, fora do piso: sensibilidade.",
    ("BR_CVM_011258", dt.date(2017, 6, 30)): "O dia ex é a saída (02/10/2017): o TELB2 vale pelo fechamento do seu primeiro pregão (R$ 1,10, 100 negócios); 3,188142452004 PN por PN (quadro do aviso).",
    ("BR_CVM_003190", dt.date(2025, 9, 30)): "Remetida pelo E03b: o provento B3 de 12/11/2025 (R$ 0,07581776, igual ao aviso) está incluído.",
    ("BR_CVM_011762", dt.date(2025, 9, 30)): "Remetida pelo E03b: os proventos B3 da janela (0,125 + 2,20 + 0,125 + 0,125 + 0,65 = R$ 3,225) estão incluídos; o de 23/12/2025 (R$ 0,65) só tem a fonte B3 (aviso não lido no E03b).",
    ("BR_CVM_025003", dt.date(2025, 12, 31)): "Grupamento 2:1 em 18/02/2026 (N = 0,5) antes do dia ex: os 0,4169092763 direitos por ação nova entram como 0,2085 por ação original. Conferido.",
    ("BR_CVM_024112", dt.date(2024, 12, 31)): "Dois aumentos: AZUL2 (0,1511335844 PN por ação, aviso de 04/02/2025) e AZUL95 (2,1529335058 PN por PN, aviso de 20/02/2025, preço de emissão R$ 4,50, fora do dinheiro). "
        "O código AZUL95 (ISIN BRAZULD01M18, 'DIR N2') não aparece no aviso: a ligação ao segundo aumento é só pela data (primeiro pregão no dia ex, 26/02/2025, único DIR novo da raiz).",
    ("BR_CVM_016101", dt.date(2023, 12, 31)): "Proporção = percentual do aumento máximo (101,07614764%), que é o crédito de direitos por ação na B3.",
    ("BR_CVM_016101", dt.date(2025, 9, 30)): "Proporção = percentual do aumento máximo (99,9890865965%).",
}
PISO_OK = []
n_c = 0
for r in R.filter(pl.col("decisao") == "corrigir").sort("company_id", "formation_date").iter_rows(named=True):
    k = (r["company_id"], r["formation_date"])
    w, evs = wmap[k], emap[k]
    n_c += 1
    piso = [e for e in evs if e.get("no_piso")]
    texto_piso = ("; direito no piso com banda <= 1 pp, aceito pela regra: " + ", ".join(f"{e['direito_e10']} {g(e['banda_pp'], 3)} pp" for e in piso)) if piso else ""
    det = "; ".join(f"{e['direito_e10']} ({e['dir_spec']}) {g(e['prop_aviso'], 10)} direito(s)/ação, último pregão até a saída {e['dir_data']} a R$ {g(e['dir_close'], 6)} "
                    f"(fator {e['dir_qf_ult']}, {e['dir_negocios_ate_saida']} negócios), tique x proporção / véspera = {pct(e['tick_prop_vespera'], 3)} <= p95 {pct(e['ruido_p95'], 2)}"
                    for e in evs)
    if k in OVR_C:
        ver, dec, mot = OVR_C[k]
        itens.append({"id": key(*[str(x) for x in k]), "veredito": ver, "decisao_final": dec,
                      "valor_final": "janela continua fora (suspensa)", "motivo": mot})
        continue
    ps = SYM11.get(k, w["ps11"])
    exit_adj = w["N"] * w["p_exit"] + w["cash"] + w["rights_val"]
    many = len(evs) > 1
    vf = {"company_id": k[0], "formation_date": str(k[1]), "provider_symbol": ps, "entry": str(w["entry"]), "exit": str(w["exit"]),
          "entry_adjusted": w["p_entry"], "exit_adjusted": exit_adj, "entry_volume": w["vol_entry"], "exit_volume": w["vol_exit"],
          "return": exit_adj / w["p_entry"] - 1,
          "direitos_por_acao": [e["prop_aviso"] for e in evs] if many else evs[0]["prop_aviso"],
          "ticker_direito": [e["direito_e10"] for e in evs] if many else evs[0]["direito_e10"],
          "fechamento_direito": [e["dir_close"] for e in evs] if many else evs[0]["dir_close"],
          "data_fechamento_direito": [str(e["dir_data"]) for e in evs] if many else str(evs[0]["dir_data"]),
          "proventos_por_acao": w["cash"], "acoes_por_acao_inicial": w["N"]}
    ok_num = abs(vf["return"] - w["e10_rec"]) <= 1e-6
    base = (f"Recalculado de forma independente (COTAHIST e série B3): entrada {g(w['p_entry'])} em {w['entry']}, saída {g(w['p_exit'])} em {w['exit']} "
            f"(conferidas na COTAHIST do {w['srcs']}), proventos B3 {g(w['cash'])}, N = {g(w['N'])}; {det}{texto_piso}. "
            f"Proporção conferida no texto do aviso/ata em textos/. Retorno {pct(vf['return'], 4)} = proposto do E10 ({'dif < 1e-6' if ok_num else 'DIFERE'}).")
    if ps != w["provider_symbol"]:
        ver = "corrigido"
        base += f" Único ajuste: provider_symbol {w['provider_symbol']} -> {ps}, que é o símbolo da janela na formação v11-a (sucessões GOL/Azul); preços e volumes iguais aos da série v11-a."
    else:
        ver = "confirmado"
    if k in NOTAS_C:
        base += " " + NOTAS_C[k]
    itens.append({"id": key(k[0], str(k[1])), "veredito": ver, "decisao_final": "corrigir", "valor_final": vf, "motivo": base})

# ------------------------------------------------------------------ suspender (59)
OVR_S = {
    ("BR_CVM_012653", dt.date(2013, 9, 30)): ("refutado", "manter",
        "O 'fator teórico' do Yahoo é falso positivo: em 28/11/2013 a B3 fecha 12,51 (+6,7%) e o Yahoo +1,45%; em 29/11 a B3 -3,3% e o Yahoo +1,8%. Nos dois dias somados os retornos são iguais (log da diferença em [ex-1, ex+1] = 0,0000; "
        "v9 - retorno B3 só de preço = +0,04 pp). Sem fator, a regra do próprio E10 dá 'manter com alerta' (direito KLBN11 a debêntures, DIR DEB, não valorado: proporção por ação não documentada). A janela estava na base v9 e não deve sair por este motivo. Na leitura estrita do contraponto 4 (direito negociado e não valorado), ficaria fora: decisão do usuário (ver parecer)."),
    ("BR_CVM_022187", dt.date(2014, 9, 30)): ("refutado", "manter",
        "O 'fator teórico' do Yahoo é falso positivo: o log-fator de um dia é negativo (-0,52%), o Yahoo registra 0,967 contra 0,972 da B3 em 27/10/2014 e devolve a diferença em 28/10; em [ex-1, ex+1] a diferença é 0 e v9 - retorno B3 só de preço = 0,00 pp. "
        "Sem fator teórico, a regra do E10 dá 'manter com alerta' (direito HRTP11 a debêntures, DIR DEB, R$ 0,04 a 0,05, não valorado). A janela estava na base v9 e não deve sair por este motivo. Na leitura estrita do contraponto 4 (direito negociado e não valorado), ficaria fora: decisão do usuário (ver parecer)."),
    ("BR_CVM_020702", dt.date(2022, 6, 30)): ("corrigido", "suspender",
        "O motivo 'Yahoo com fator teórico' não se sustenta: o fator de 26/09/2022 é descasamento de um dia (log em [ex-1, ex+1] = 0) e v9 - retorno B3 só de preço = 0,00 pp: o Yahoo não ajustou nenhum dos dois eventos. "
        "A suspensão se mantém por outro motivo: o segundo direito (VIVR1, 1,06801 por ação) fechou no piso (R$ 0,01 em 30/09/2022) com banda de 1,78 pp > 1 pp, e manter o valor do Yahoo (direito = zero) seria o mesmo preço censurado tratado como zero (ver parecer). "
        "Faixa: -16,67% (direitos sem valor) a -13,14% (o segundo a um tique; o primeiro, 0,262606 a R$ 0,04, é observado)."),
    ("BR_CVM_021237", dt.date(2014, 3, 31)): ("refutado", "manter",
        "O 'fator teórico' do Yahoo é descasamento de um dia (log em [ex-1, ex+1] = 0; v9 - retorno B3 só de preço = 0,00 pp). Pela regra do E10 a decisão seria 'manter com alerta' (ENEV1 no piso, proporção não pesquisada). "
        "Sem efeito na base: a janela já estava fora da principal na v9 por outro motivo (included_main = false). Na leitura estrita do contraponto 4, ficaria fora (suspender): decisão do usuário."),
    ("BR_CVM_019305", dt.date(2023, 9, 30)): ("insuficiente", "suspender",
        "O Yahoo aplica fator no dia ex (13/12/2023, robusto em [ex-1, ex+1]); o BIOM1 negociou (R$ 0,02, fora do piso). A proporção ficou 'nao_encontrado' porque os 5 documentos baixados são do aumento de julho/2023; "
        "o Aviso aos Acionistas de 06/12/2023 (protocolo 019305IPE061220230104526612-80, sete dias antes do ex) está em ipe_candidatos_eventos.csv e não foi baixado. A suspensão vale enquanto o aviso não for lido; com ele a janela pode ser reconstruída."),
    ("BR_CVM_021440", dt.date(2022, 9, 30)): ("insuficiente", "suspender",
        "O Yahoo aplica fator no dia ex (22/12/2022, robusto); o LLIS1 negociou (R$ 0,18, fora do piso). Os documentos baixados tratam do aumento de agosto/2022; os avisos de 14 e 16/12/2022 ('Diversos Assuntos', protocolos "
        "021440IPE141220220104490911-33 e 021440IPE141220220204490911-33) e o fato relevante de 14/12/2022 estão entre os candidatos e não foram baixados. Suspensão provisória."),
    ("BR_CVM_010472", dt.date(2019, 12, 31)): ("insuficiente", "suspender",
        "Série B3 quebrada com direito SLED13 (bônus de subscrição: cada bônus dá 1 ON e 4 PN) negociado a R$ 0,04; proporção 'rejeitado' (aviso de 27/02/2020 sem bônus por ação). O aviso de 30/12/2019 "
        "('Aumento de capital ... e Bônus de Subscrição', 010472IPE301220190104382912-87) e as atas do CA de 20 e 28/02/2020 não foram baixados. Continua fora; fecharia com esses documentos."),
    ("BR_CVM_013439", dt.date(2023, 3, 31)): ("confirmado", "suspender",
        "Continua fora (estava fora da principal na v9). Ressalva: o 'fator' do Yahoo é de só 0,30% num dia com dividendo de R$ 2,912 (marca DS); pode ser diferença no valor do dividendo, não fator de subscrição; nenhum direito RSUL foi achado na COTAHIST. Sem efeito na base."),
    ("BR_CVM_019569", dt.date(2025, 3, 31)): ("confirmado", "suspender",
        "Caso sensível GOL: confirmado. GOLL4 1,38 (01/04/2025) -> GOLL54 0,142 (30/06/2025, fator de cotação 1.000, troca 1:1); GOLL2 (DIR*PRE, lote de 1.000) no piso, R$ 0,00001 por direito em 30/06/2025 (1.150 negócios); "
        "2.861,32324393059 direitos por PN (286.132,3243930590% no aviso de 06/06/2025). Faixa -89,71% (direito sem valor) a -87,64% (um tique): banda 2,07 pp > 1 pp, cotação censurada. Igual ao E09 (suspender). "
        "Símbolo na v11-a: GOLL54.B3."),
    ("BR_CVM_020060", dt.date(2014, 6, 30)): ("confirmado", "suspender",
        "Caso sensível LUPA3: confirmado. LUPA1 no piso (R$ 0,01 em 15/08/2014) com 33,5016 direitos por ação: um tique x proporção = 56,8% da véspera (portão falha) e banda de 57,8 pp. O Yahoo embute fator (log 0,97). "
        "Igual ao E04 e à linha suspend de correcoes_v11 (E04-10): sem conflito."),
    ("BR_CVM_019569", dt.date(2015, 6, 30)): ("confirmado", "suspender",
        "Série B3 quebrada (fora na v9, só por retorno); GOLL2 negociou no piso (R$ 0,01), mas a proporção não está nos documentos achados (FR de 26/05 e 10/07/2015; entre os candidatos não há aviso do aumento). Continua fora. Símbolo na v11-a: GOLL54.B3."),
    ("BR_CVM_025038", dt.date(2023, 9, 30)): ("confirmado", "suspender",
        "O dia ex é a saída (02/01/2024) e o LJQQ1 só negocia depois dela: não há preço observado até a saída (usar preço posterior seria olhar para frente). O Yahoo aplica fator (robusto). Suspensão correta; a janela sai da base."),
    ("BR_CVM_025160", dt.date(2025, 6, 30)): ("confirmado", "suspender",
        "Dois eventos. 28/08/2025: direito de preferência a debêntures conversíveis (8ª emissão, 'até 0,01590091314% de debêntures por ação'), objeto não acionário sem valor por ação; o direito próprio (SEQL11, DIR NM) "
        "só negocia de 18/09 a 09/10/2025 (5 negócios) e o E10 associou a esse evento o SEQL1, que é do aumento seguinte. 16/09/2025: SEQL1 0,185643 por ação (aviso), R$ 0,07 em 30/09/2025, fora do piso; "
        "o Yahoo aplica fator nesse dia (robusto em [ex-1, ex+1]). Com o primeiro evento sem valor, a janela não é reconstruível e o Yahoo é teórico: suspensão correta; sai da base v9."),
    ("BR_CVM_021490", dt.date(2016, 3, 31)): ("confirmado", "suspender",
        "O Yahoo aplica fator grande no dia ex (log 0,08; a B3 cai 3,4% e o Yahoo sobe 4,8%), muito acima do valor do direito ALUP12 (0,128 x R$ 1,55 = 1,2% da cota); há outra quebra na janela sem valor (provento sem registro). "
        "A reconstrução daria +0,80% contra +14,80% da v9: o valor do Yahoo não é utilizável e a reconstrução está incompleta. Suspensão correta (sai da base)."),
}
for r in R.filter(pl.col("decisao") == "suspender").sort("company_id", "formation_date").iter_rows(named=True):
    k = (r["company_id"], r["formation_date"])
    w, evs = wmap[k], emap.get(k, [])
    if k in OVR_S:
        ver, dec, mot = OVR_S[k]
    else:
        ver, dec = "confirmado", "suspender"
        ys = ymap.get(k, [])
        partes = []
        if r["fonte_v9"] == "yahoo":
            ft = [y for y in ys if y["trat_robusto"] == "fator"]
            partes.append("Yahoo com fator no dia ex confirmado também em [ex-1, ex+1] (" + ", ".join(f"{y['data_ex']}: log {g(y['lg_m1p1'], 3)}" for y in ft) + ")" if ft else "Yahoo")
        else:
            partes.append(f"Fonte v9 = série B3, janela fora ({r['return_status_v9']})")
        mot_e = []
        for e in evs:
            if e.get("no_piso") and e.get("banda_pp") is not None and e["banda_pp"] > 1:
                mot_e.append(f"{e['direito_e10']} no piso (R$ {g(e['dir_close'])} em {e['dir_data']}) com {g(e['prop_aviso'], 6)} direitos/ação: banda {g(e['banda_pp'], 3)} pp > 1 pp, cotação censurada"
                             + ("" if e.get("portao_ok") else f"; tique x proporção = {pct(e['tick_prop_vespera'], 1)} da véspera, acima do p95 {pct(e['ruido_p95'], 1)}"))
            elif e.get("dir_close") is None:
                mot_e.append(f"{e['data_ex']}: nenhum direito da classe negociou até a saída" + (f" ({e['direito_e10']} só depois)" if e.get("direito_e10") else "")
                             + (f"; na raiz negociaram só {w['univ_dir']}" if w["univ_dir"] else ""))
            elif e.get("prop_aviso") is None and r["condicoes_falhas"] == "documento":
                mot_e.append(f"{e['direito_e10']} negociou (R$ {g(e['dir_close'])} em {e['dir_data']}); proporção só no registro B3, sem aviso (não pesquisado: janela sem efeito na base)")
            elif e.get("prop_aviso") is None:
                mot_e.append(f"{e['direito_e10']} negociou (R$ {g(e['dir_close'])} em {e['dir_data']}), mas sem proporção documentada" + (f" (status {e['prop_status']})" if e.get("prop_status") else " (não pesquisada: janela sem efeito na base)" if (r["included_main_v9"] == "false" and r["excluida_so_por_retorno"] == "false") else ""))
            elif r["condicoes_falhas"] and "documento" in r["condicoes_falhas"]:
                mot_e.append(f"{e['direito_e10']}: proporção só no registro B3, sem aviso")
        if r["condicoes_falhas"] and "sem_outra_quebra" in r["condicoes_falhas"]:
            mot_e.append("outra quebra sem valor na janela: " + (r["outras_quebras"] or ""))
        efeito = "sai da base v9" if r["included_main_v9"] == "true" else ("continua fora (fora só por retorno)" if r["excluida_so_por_retorno"] == "true" else "sem efeito na base (fora por outro motivo)")
        mot = f"{partes[0]}; " + "; ".join(mot_e) + f". Suspensão correta pela regra; {efeito}."
        if r["retorno_reconstruido"] is not None and r["retorno_sem_direito"] is not None:
            mot += f" Faixa: {pct(r['retorno_sem_direito'], 2)} (direito sem valor) a {pct(r['retorno_reconstruido'], 2)} (direito no preço usado)."
    vf = "janela fora (suspensa)" if dec == "suspender" else ("mantém o retorno da v9: " + pct(r["return_v9"], 4) + ", com alerta")
    if k in SYM11:
        vf += f"; símbolo na v11-a: {SYM11[k]}"
    itens.append({"id": key(k[0], str(k[1])), "veredito": ver, "decisao_final": dec, "valor_final": vf, "motivo": mot})

# ------------------------------------------------------------------ Azul extras
itens.append({"id": "BR_CVM_024112|2026-03-31", "veredito": "confirmado", "decisao_final": "corrigir",
              "valor_final": {"company_id": "BR_CVM_024112", "formation_date": "2026-03-31", "provider_symbol": "AZUL3.B3", "entry": "2026-04-01", "exit": "2026-06-30",
                              "entry_adjusted": 34.65, "exit_adjusted": 23.2 + 0.0189286535145 * 9.0, "entry_volume": 928518.33, "exit_volume": 1652807.0,
                              "return": (23.2 + 0.0189286535145 * 9.0) / 34.65 - 1, "direitos_por_acao": 0.0189286535145, "ticker_direito": "AZUL18",
                              "fechamento_direito": 9.0, "data_fechamento_direito": "2026-06-23", "proventos_por_acao": 0.0,
                              "acoes_por_acao_inicial": 1.0 / 150000, "base": "entrada AZUL53 R$ 0,000231 x 150.000 (grupamento 150.000:1 de 20/04/2026) = 34,65 por AZUL3; saída AZUL3 23,20 + direitos 0,17036"},
              "motivo": "Confere com a janela da v11-a (AZUL3.B3, 01/04 a 30/06/2026, status adjustment_break_in_window pela quebra S de 27/05/2026; série de sucessões: AZUL53 0,000231 com R$ 0,93 mi e AZUL3 23,20 com R$ 1,65 mi). "
                        "FR de 21/05/2026: Bônus Adicionais = 1,89286535145% do capital, preferência 'proporcionalmente às suas participações no capital social' aos acionistas fora do Plano do Chapter 11 (data-base 26/05; ex 27/05): leio 0,0189 bônus por ação elegível, como o E10. "
                        "AZUL18 (DIR N2, fator 1) fechou R$ 9,00 em 23/06/2026 com 1 negócio de 100 direitos (fragilidade: preço observado, mas raso). Retorno -32,5531% (só preço -33,0444%). "
                        "Diferença com a base da v11-a: a série de sucessões grava share_ratio 6,6667e-06 (1/150.000 arredondado), o que dá entry_adjusted 34,649827 e -32,5527%; o valor documental é 1/150.000. "
                        "Condicionado à adoção da cadeia AZUL53->AZUL3 do E09 (o E09 deixou a janela 'suspender até o E10': não é conflito, é dependência)."})
itens.append({"id": "BR_CVM_024112|2025-12-31", "veredito": "confirmado", "decisao_final": "suspender", "valor_final": "janela fora (suspensa); só preço -99,75% como sensibilidade",
              "motivo": "Direitos AZUL12, AZUL14 e AZUL16 (fator 1.000.000) negociaram de 23/02 a 20/03/2026, mas o FR de 19/02/2026 só dá as quantidades máximas de ações de cada série e a preferência 'na proporção da participação', "
                        "sem direitos por ação e sem ligar cada código a uma série. Sem proporção documentada, a janela continua fora (v11-a: AZUL3.B3, adjustment_break_in_window)."})

# ------------------------------------------------------------------ manter (amostra)
itens.extend(MANTER["itens"])

ver = json.loads((SP / "v8_textos_finais.json").read_text("utf8")) if (SP / "v8_textos_finais.json").exists() else {}
out = {"tema": "E10", "itens": itens, "amostra_manter": MANTER["amostra"], "conflitos": ver.get("conflitos", []),
       "lacunas": ver.get("lacunas", ["verificação em andamento"]), "parecer": ver.get("parecer", "em andamento")}
(E10 / "verificacao.json").write_text(json.dumps(out, ensure_ascii=False, indent=1), "utf8")
from collections import Counter
print(len(itens), Counter((i["veredito"], i["decisao_final"]) for i in itens))
