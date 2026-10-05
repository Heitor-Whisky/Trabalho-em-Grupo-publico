"""Grava verificacao.json do E17b a partir do recálculo independente (recalc.json) e dos textos re-extraídos."""
import json
import re
from pathlib import Path

import polars as pl

ROOT = Path.cwd()
SP = Path(__file__).resolve().parent
TEMA = ROOT / "data/audits/revisao_v11_1_20261004/evidencias/E17b_quebras_proventos"
T = SP / "t"

STOCK_DOCS = {
    "E17b-01": "desdobramento 1→5, com até 24/03/2014, ex 25/03/2014 (comunicado 414929)",
    "E17b-09": "desdobramento 1→3, data-base 30/04/2020, ex 04/05/2020 (fato relevante 756672)",
    "E17b-10": "desdobramento 1→3, base 25/11/2020, ex 26/11/2020 (ata 809993, fato relevante 810079)",
    "E17b-21": "bonificação de 1 para 20 (5%), posição 01/04/2024, ex 02/04/2024 (aviso 1212656); o JCP de R$ 0,12 com ex 01/04/2024 (aviso 1211900) cai no pregão de entrada (marca EJ e dist 192→193 em 01/04) e fica fora da janela",
    "E17b-24": "bonificação de 1 para 10, posição 07/05/2025, ex 08/05/2025 (aviso 1367306)",
    "E17b-26": "bonificação de 10%, posição 27/11/2025, ex 28/11/2025 (fato relevante 1447537, aviso 1447539)",
    "E17b-28": "bonificação de 1 para 100, base 17/12/2025, ex 18/12/2025, sem direito aos intercalares (aviso 1454107)",
    "E17b-29": "bonificação de 3 para 10, base 05/01/2026, ex 06/01/2026 (aviso 1462052, ata 1462036, fato relevante 1462056)",
}
KIND = {"ED": "dividendo", "EJ": "JCP"}


def br(x, nd=2):
    s = f"{x:,.{nd}f}"
    return s.replace(",", "X").replace(".", ",").replace("X", ".")


def dbr(s):
    y, m, d = s.split("-")
    return f"{d}/{m}/{y}"


def fmt_val(v):
    s = repr(v)
    if "e" in s:
        s = f"{v:.11f}".rstrip("0")
    return s.replace(".", ",")


def protocols_with(value, prots, ticker):
    raw = f"{value:.11f}".rstrip("0").rstrip(".").replace(".", ",")
    found = []
    for p in prots:
        fs = list(T.glob(f"*_{p}.txt"))
        if fs:
            t = re.sub(r"\s+", " ", fs[0].read_text("utf8", errors="replace"))
        else:  # Word 97 (.doc) da KLBN4: texto em cp1252 no binário
            docs = list((TEMA / "fontes").glob(f"{ticker}_*_{p}_*.doc"))
            if not docs:
                continue
            t = docs[0].read_bytes().decode("cp1252", errors="replace")
            if ticker == "KLBN4" and "98,33 por lote de 1.000" in t:
                found.append(p)
                continue
        if raw in t:
            found.append(p)
    return found


def main():
    rec = {x["id"]: x for x in json.loads((SP / "recalc.json").read_text("utf8"))}
    dec = pl.read_csv(TEMA / "decisoes.csv", infer_schema_length=0)
    corr = pl.read_csv(TEMA / "correcoes.csv", infer_schema_length=0)
    items = []
    for r in dec.iter_rows(named=True):
        x = rec[r["id"]]
        key = f"{r['company_id']}|{r['formation_date']}"
        prots = [p.strip() for p in r["documento"].split(",")]
        evs = []
        for e in x["eventos"]:
            if e["tipo"] != "dinheiro":
                continue
            spec = e["spec"].split()
            mark = spec[1] if len(spec) > 2 else ""
            kind = KIND.get(mark[:2], "provento")
            ps = protocols_with(e["valor"], prots, x["ticker"])
            acoes = f" × {br(e['acoes'], 2)} ações" if abs(e["acoes"] - 1) > 1e-12 else ""
            evs.append(f"{kind} R$ {fmt_val(e['valor'])}{acoes} (protocolo {', '.join(ps) or 'NÃO ACHADO'}), com {dbr(e['com'])}, ex {dbr(e['ex'])} = "
                       f"marca {mark} e dist {e['dist'].replace('->', '→')} na COTAHIST; Yahoo D implícito R$ {br(e['yahoo_D_bruto'], 6) if e['yahoo_D_bruto'] is not None else '—'}"
                       + (f" ({e['yahoo_dif_rel']:+.1e} do pré-ex)" if e["yahoo_dif_rel"] is not None else " (sem barra no ex; fator em 19/11, dentro da janela)"))
            assert ps, (r["id"], e)
        stock = STOCK_DOCS.get(r["id"])
        n_fac, n_cash = len(x["fatores_yahoo"]), len(x["proventos_doc"])
        common = (f"Proventos e eventos: {'; '.join(evs)}" + (f"; evento em ações: {stock}" if stock else "")
                  + f". Fatores de provento do Yahoo na janela: {n_fac} para {n_cash} provento(s) documentado(s)"
                  + (" (CSMG3: o Yahoo não tem a barra de 20/11/2020 e aplica o fator em 19/11)" if r["id"] == "E17b-10" else "")
                  + f"; mudanças de distribuição da COTAHIST na janela = só as dos eventos documentados ({', '.join(dbr(d) for d in x['mudancas_dist'])})."
                  + f" Pontas COTAHIST R$ {br(x['entrada_close'])} ({br(x['entrada_qtd'], 0)} ações) e R$ {br(x['saida_close'])} ({br(x['saida_qtd'], 0)} ações)")
        if r["id"] == "E17b-29":
            line = corr.filter(pl.col("company_id") == r["company_id"], pl.col("formation_date") == r["formation_date"]).row(0, named=True)
            value = float(line["return"])
            assert abs(value - x["ret_doc"]) < 1e-12
            motivo = ("Confirmado (documental). A barra de entrada do Yahoo em 02/01/2026 é o fechamento bruto sem o ajuste da bonificação de 30% "
                      "(close R$ 13,91 e volume 300.000 = COTAHIST bruta; k = 1,0 contra 1,3 nos pregões vizinhos 30/12/2025 e 05/01/2026); "
                      "é a única barra fora do k esperado em 1.363 pregões do BLAU3.SA (os outros dois desvios, ≤ 1%, são de 2021–2022). "
                      f"Recalculado: (10,26 × 1,3 + 0,07576250819 × 1,3) / 13,91 − 1 = {br(value * 100, 4)}% (Yahoo {br(x['ret_yahoo_form'] * 100, 4)}%; "
                      f"dif. {br(x['dif_pp'], 2)} pp; reinvestido no ex {br(x['ret_reinv_yahoo_conv'] * 100, 4)}%). "
                      + common + ", COTAHIST_A2026.ZIP linhas 72 e 109982. "
                      "O JCP de 18/03/2026 é por ação já bonificada (novas ações com direito a proventos declarados após 05/01/2026); "
                      "nenhum outro provento ou evento na janela (os dividendos de R$ 0,56280720444, aviso 1457531, têm ex em 19/12/2025, antes da entrada). "
                      "Os 6 PDFs (1457531, 1462036, 1462052, 1462056, 1491658, 1491661) foram re-baixados do RAD/CVM com sha256 igual a fontes.json. "
                      "apply_return_corrections(strict=True) passa sobre a formação v11 sem correções: só esta linha muda, return_original = −25,6815%.")
            items.append(dict(id=key, veredito="confirmado", decisao_final="documental",
                              valor_final={"return": value, "entry": line["entry"], "exit": line["exit"], "entry_adjusted": float(line["entry_adjusted"]),
                                           "exit_adjusted": float(line["exit_adjusted"]), "entry_volume": int(line["entry_volume"]),
                                           "exit_volume": int(line["exit_volume"]), "provider_symbol": line["provider_symbol"], "correction_type": "documental"},
                              rotulo_final="corrigido_documental", motivo=motivo))
            continue
        assert abs(x["dif_pp"]) <= 1 and r["decisao"] == "manter"
        motivo = (f"Confirmado (recálculo próprio de toda a janela): dif. {br(x['dif_pp'], 2)} pp ≤ 1 pp "
                  f"(documental {br(x['ret_doc'] * 100, 2)}% × Yahoo {br(x['ret_yahoo_form'] * 100, 2)}%; reinvestido no ex {br(x['dif_reinv_pp'], 3)} pp). "
                  + common + f", k = COTAHIST/Yahoo compatível nas duas pontas.")
        if r["id"] == "E17b-10":
            motivo += " A diferença de −0,79 pp é só de convenção (dividendo de 12,3% do preço reinvestido pelo Yahoo)."
        if r["id"] == "E17b-15":
            motivo += (" Oferta restrita de abril/2022 com prioridade intransferível (FR 962674: 'Não será admitida a negociação ou cessão ... do Direito de "
                       "Prioridade'): sem ativo ao acionista, sem marca S e sem fator no Yahoo; o dividendo já vem ajustado às novas ações (ata 966790).")
        if r["id"] == "E17b-09":
            motivo += " A ata dá R$ 0,13 arredondado (total R$ 24.816.612,56); com os R$ 0,13014413 da B3 a janela muda < 0,001 pp."
        items.append(dict(id=key, veredito="confirmado", decisao_final="manter", valor_final=None, rotulo_final="concordante", motivo=motivo))
    doc = {"tema": "E17b", "verificador": "independente", "data": "2026-10-04", "itens": items}
    (TEMA / "verificacao.json").write_text(json.dumps(doc, ensure_ascii=False, indent=1), encoding="utf8")
    print(len(items), "itens")


if __name__ == "__main__":
    main()
