# -*- coding: utf-8 -*-
"""Itens da amostra de 'manter' para o verificacao.json."""
import json
from pathlib import Path

SP = Path(__file__).resolve().parent
A = json.loads((SP / "v7_amostra.json").read_text("utf8"))


def pct(x, k=2):
    return "NA" if x is None else (f"{100 * x:.{k}f}%").replace(".", ",")


def g(x, k=6):
    return "NA" if x is None else f"{x:.{k}g}".replace(".", ",")


PISO = {("TASA4", "2015-06-30"), ("JFEN3", "2024-03-31"), ("PMAM3", "2024-03-31"), ("PMAM3", "2024-06-30"), ("PMAM3", "2025-03-31"), ("PMAM3", "2025-12-31"),
        ("AZEV3", "2026-03-31"), ("RCSL4", "2015-12-31"), ("MNPR3", "2012-06-30"), ("GFSA3", "2026-03-31"), ("PDGR3", "2025-03-31"), ("PDGR3", "2025-06-30"),
        ("PDGR3", "2026-06-30"), ("VIVR3", "2018-06-30"), ("VIVR3", "2018-09-30"), ("VIVR3", "2024-03-31"), ("VIVR3", "2025-09-30"), ("VIVR3", "2025-12-31"),
        ("AMER3", "2024-03-31"), ("NEXP3", "2018-03-31"), ("RNEW3", "2020-12-31"), ("RNEW3", "2024-12-31")}
ESP = {
    ("GFSA3", "2016-12-31"): ("refutado", "suspender", "janela fora (suspensa) até documentar o grupamento de 23/03/2017; com ele, corrigir pela B3 com o direito GFSA11",
        "O 'manter com alerta' deixa de fora um direito com preço observado e proporção documentada: GFSA11 = direito de aquisição de ações da Tenda, 0,07416734322 Tenda por GFSA3 (aviso de 16/03/2017), "
        "fechamento R$ 4,00 em 31/03/2017 (7.511 negócios até a saída; R$ 69 mi no período), fora do piso. Vale 0,297 por ação original = 15,8 pp da entrada (R$ 1,88). A v9 (+7,81%) está perto do retorno só de preço "
        "(o grupamento de 23/03/2017, ~13,5:1, não tem razão registrada: 2,04 -> 27,53), ou seja, ignora quase todo o valor do direito; o retorno do acionista que vende o direito fica em torno de +22%. "
        "A janela não pode ficar com o valor da v9: suspender até ler a razão do grupamento (então corrigir). Sai da base v9."),
    ("SEQL3", "2024-03-31"): ("refutado", "suspender", "janela fora (suspensa); faixa aproximada -46,0% a -43,0%",
        "Direitos SEQL11 e SEQL12 a debêntures obrigatoriamente conversíveis, com proporção documentada (0,9496 da 1ª série e 0,2566 da 2ª por ação, linha 'rejeitado' de proporcoes_avisos.csv), "
        "negociados até 03/05/2024 e fechando no piso (R$ 0,01): banda de (1,2062 x 0,01)/0,39 = 3,1 pp > 1 pp. A série B3 ainda tem grupamento sem razão em 31/05/2024. O Yahoo não ajusta (v9 = só preço). "
        "Pela mesma regra do piso, a janela não tem preço utilizável: suspender. Sai da base v9."),
    ("TOKY3", "2024-09-30"): ("insuficiente", "manter", "mantém -41,86% da v9, com alerta (provisório)",
        "MBLY1 negociou (17 pregões, de R$ 0,08 a R$ 0,01, piso no fim) e o MBLY11 também; a proporção ficou 'nao_encontrado' (o 0,098789 lido é a troca Tok&Stok). Sem proporção não dá para medir a banda; "
        "se ela passar de 1 pp, a janela deveria sair como as do piso. Fica 'manter' só até ler o aviso."),
    ("DXCO3", "2011-12-31"): ("confirmado", "manter", "mantém +25,11% da v9 (com alerta); sem efeito na base",
        "Caso remetido pelo E03b. Proventos: o Yahoo usa o JCP líquido (R$ 0,00705) e a B3 o bruto (R$ 0,008296); a diferença é 0,014 pp (+25,114% contra +25,118% pela B3), desprezível. "
        "Subscrição: só há direito a debêntures (DTEX11, DIR DEB, R$ 4,67 a 7,50, proporção não documentada), não valorado; nenhum direito a ações. Janela fora da principal na v9 (included_main = false): sem efeito."),
    ("ABEV3", "2014-03-31"): ("corrigido", "corrigir", None,
        "Caso remetido pelo E03b: o 'manter' conserva a omissão de R$ 0,07 do dividendo de 03/04/2014 (o Yahoo aplica R$ 0,06; aviso e B3: R$ 0,13), cerca de 0,41 pp. A reconstrução do E10 inclui o provento, "
        "mas foi barrada só pela condição 'documento' do direito ABEV1 (registro B3 0,1399% a R$ 0,51 = 0,004 pp, irrelevante). Proposta: B3 preço + proventos, -7,0760% (com o direito, -7,0718%). "
        "Sem efeito na base (included_main = false), mas o retorno gravado deve incluir o provento. Conflito de regra E03 x E10 registrado."),
    ("CSMG3", "2016-03-31"): ("confirmado", "manter", "mantém +61,62% da v9",
        "Reconstrução +61,12% (CSMG1 R$ 7,34 x 5,9220295065% do aviso; provento B3 de 12/05 incluído), -0,50 pp da v9. A outra quebra (marca JS de 20/05/2016, JCP sem valor na B3) pode explicar a diferença; dentro de 1 pp em qualquer caso."),
    ("KEPL3", "2014-06-30"): ("confirmado", "manter", "mantém +13,29% da v9",
        "Direito KEPL12 (0,6873761% pelo registro B3, subscrição a R$ 613, muito fora do dinheiro) a R$ 0,04: 0,0003 pp. A falta do aviso não muda nada."),
    ("COCE5", "2025-06-30"): ("confirmado", "manter", "mantém +4,16% da v9",
        "Pelo registro B3, a PNA recebe 0,3801% em ON (COCE1, R$ 0,01) e 10,4691% em PNA (COCE11, R$ 0,10, subscrição a R$ 71,23 contra ação a ~R$ 29): +0,04 pp. As duas partes foram somadas, com a classe certa."),
    ("COCE5", "2024-09-30"): ("confirmado", "manter", "mantém -12,50% da v9",
        "PNA recebe 10,96319643786% em PNA (COCE11, R$ 0,96) e 0,39823446486% em ON (quadro do aviso). O E10 omitiu a parte ON (está nas pendências): COCE1 a R$ 0,15 x 0,00398 = 0,002 pp. Reconstrução -12,13% (+0,38 pp)."),
    ("CGRA4", "2026-03-31"): ("corrigido", "manter", "mantém -2,00% da v9",
        "Erro de classe: a janela é da PN (CGRA4), mas o E10 valorou as duas partes do registro B3 (PN->ON 0,0000845% e PN->PN 8,3708605128%) pelo CGRA1 (DIR ORD, R$ 0,05), porque a linha do aviso traz direito_ticker CGRA1 "
        "(o código usa esse ticker para todas as partes). O certo é CGRA2 (DIR PRE, R$ 0,03 em 11/05/2026) para a parte PN: valor 0,00251 por ação (E10: 0,00419). Reconstrução corrigida -1,908% (E10: -1,902%), dentro de 1 pp: a decisão não muda. "
        "Foi o único evento com essa troca de classe entre os 4 com mais de uma parte."),
}
itens, amostra = [], []
for x in A:
    k = (x["ticker"], x["formation_date"])
    iid = f"{x['company_id']}|{x['formation_date']}"
    amostra.append(iid)
    if k in PISO:
        e = [e for e in x["eventos"] if e.get("no_piso")]
        e = e[0] if e else x["eventos"][0]
        rec = x["r_rec"] if x["r_rec"] is not None else x["e10_rec"]
        efeito = "Sai da base v9." if x["inc"] == "true" else "Sem efeito na base (included_main = false)."
        mot = (f"Yahoo sem ajuste (conferido em [ex-1, ex+1]; v9 = retorno B3 só de preço). {e['direito_e10']} fechou no piso (R$ {g(e['dir_close'])} em {e['dir_data']}) com "
               + (f"{g(e['prop_aviso'], 8)} direitos por ação (aviso)" if e.get('prop_aviso') else "a proporção do registro B3 (sem aviso)")
               + f": banda de um tique de {g(e['banda_pp'], 3) if e.get('banda_pp') else g(abs(x['e10_rec'] - x['return_v9']) * 100, 3)} pp > 1 pp"
               + ("" if e.get("portao_ok") in (True, None) else "; um tique x proporção passa do p95 do ruído (portão falha)")
               + f". É a mesma cotação censurada que o E10 trata como 'sem preço observado' nas janelas B3 e Yahoo-teórico (suspende); aqui o 'manter' fica com o Yahoo, que dá ao direito valor zero sem observação. "
               f"Faixa: {pct(x['return_v9'])} (direito zero) a {pct(rec)} (direito a um tique). Pela coerência com a regra do piso, suspender. {efeito}")
        itens.append({"id": iid, "veredito": "refutado", "decisao_final": "suspender",
                      "valor_final": f"janela fora (suspensa); faixa {pct(x['return_v9'])} a {pct(rec)}", "motivo": mot})
        continue
    if k in ESP:
        ver, dec, vf, mot = ESP[k]
        if k == ("ABEV3", "2014-03-31"):
            vf = {"company_id": x["company_id"], "formation_date": x["formation_date"], "provider_symbol": x["ps11"], "entry": x["entry"], "exit": x["exit"],
                  "entry_adjusted": 17.1, "exit_adjusted": 15.76 + 0.13, "entry_volume": 150039506.0, "exit_volume": 161325772.0, "return": (15.76 + 0.13) / 17.1 - 1,
                  "direitos_por_acao": None, "ticker_direito": "ABEV1 (não somado: proporção só no registro B3; +0,004 pp)", "fechamento_direito": 0.51,
                  "proventos_por_acao": 0.13, "acoes_por_acao_inicial": 1.0}
        itens.append({"id": iid, "veredito": ver, "decisao_final": dec, "valor_final": vf, "motivo": mot})
        continue
    # reconstruida_manter: confirmar
    e = x["eventos"][0]
    dif = (x["r_rec"] - x["return_v9"]) * 100
    mine = {ev["direito_e10"] for ev in x["eventos"]}
    extra = "; ".join(s for s in (x["univ"] or "").split("; ") if s and s.split("(")[0] not in mine)
    mot = (f"Recalculado: {pct(x['r_rec'], 3)} contra {pct(x['return_v9'], 3)} da v9 ({g(dif, 3)} pp, dentro de 1 pp). {e['direito_e10']} ({e['dir_spec'].strip()}) {g(e['prop_aviso'], 10)} por ação, "
           f"R$ {g(e['dir_close'])} em {e['dir_data']}{' (piso, banda ' + g(e['banda_pp'], 3) + ' pp <= 1 pp)' if e.get('no_piso') else ''}; proporção conferida no texto.")
    if extra and k != ("INEP4", "2018-09-30"):
        mot += f" Os outros direitos da raiz na janela ({extra}) são de titulares da outra classe, pelo texto do aviso."
    if k == ("INEP4", "2018-09-30"):
        mot += (" ON e PN subscrevem ON (aviso de 30/11/2018); negociaram INEP1 (DIR ORD), INEP11 e INEP12 (DIR, ISIN M1), todos a R$ 0,01: a escolha do INEP11 para a PN não é documentada, "
                "mas qualquer um dos três dá 0,02 pp.")
    if k == ("ETER3", "2020-12-31"):
        mot += " Caso de fronteira: 0,998 pp."
    itens.append({"id": iid, "veredito": "confirmado", "decisao_final": "manter", "valor_final": f"mantém {pct(x['return_v9'], 4)} da v9", "motivo": mot})
# ajustes de texto onde 'outros direitos' não se aplica
for it in itens:
    if it["id"].startswith("BR_CVM_015873") or "()" in it["motivo"]:
        it["motivo"] = it["motivo"].replace(" Outros direitos da raiz na janela () são de outra classe e não cabem ao titular desta, pelo texto do aviso.", "")
(SP / "v7_manter.json").write_text(json.dumps({"itens": itens, "amostra": amostra}, ensure_ascii=False, indent=1), "utf8")
print(len(itens))
for it in itens:
    print(it["id"], it["veredito"], it["decisao_final"], it["motivo"][:160])
