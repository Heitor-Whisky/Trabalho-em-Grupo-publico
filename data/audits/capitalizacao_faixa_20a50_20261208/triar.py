"""Triagem dos pares de formações com capitalização implícita mudando 20% a 50% (achado A4 do estresse de 08/12/2026).

Executar da raiz: python data/audits/capitalizacao_faixa_20a50_20261208/triar.py

O estresse de 08/12/2026 (s8c.py) comparou, entre formações vizinhas da mesma companhia com o mesmo papel, a variação do valor de mercado
com o retorno da janela: xQ = (VM_F / VM_F0) / (1 + retorno_F0). Fora de 1/1,2 a 1,2 e dentro de 1/1,5 a 1,5, sem evento societário,
sem erro provado nas pontas e sem marca de capitalização corrigida, ficaram 320 pares. Esta triagem decompõe cada par, com regra igual para
todas as companhias, nos fatores que o compõem:

    xQ = quantidade x composição x (preço bruto da classe do retorno / retorno)

- quantidade (qeff): VM_F / (soma das quantidades de F0 vezes o preço efetivo de cada classe em F), da capitalização mensal da v17;
- composição (mix): variação de preço do conjunto das classes sobre a variação de preço bruto da classe do retorno;
- preço sobre retorno (adj): preço bruto da classe do retorno (capitalização da v17) sobre o fator do retorno da janela.

O fator preço sobre retorno é aberto ainda em proventos em dinheiro da B3 com data ex na janela (eventos_b3_20261126), eventos em ações da B3
e diferença de datas (fim de mês do valor de mercado contra entrada e saída da janela, pela série ajustada do Yahoo quando há).

Causa, na ordem: quantidade (o documento mudou a quantidade) / classe_estimada_alterna (uma classe sem negócio no mês vale pelo preço da mais
líquida num mês e pelo próprio preço no outro) / composicao_classes (classes com negócio nos dois meses andaram diferente) / proventos /
datas_da_janela / evento_em_acoes / preco_sem_variacao (classe do retorno com o mesmo preço nos dois fins de mês, papel sem negócio) / outro.

Entradas (sha256 conferido): base v17, capitalização da v17, eventos da B3 e preços do Yahoo (manifestos das pastas) e a lista do estresse.
Nos pares com causa quantidade, a série mensal da quantidade em circulação mostra o padrão: degrau_persistente (a quantidade nova fica pelo
menos seis meses), F0_fora_da_serie ou F_fora_da_serie (uma ponta destoa dos dois lados e a série volta: documento suspeito), instavel (vários
degraus seguidos). Um degrau cujo documento novo tem data de referência até o fim do mês de F0 indica aumento que já existia em F0 e só entrou
no valor de mercado com a entrega do ITR ou da DFP.

O veredito junta causa e padrão (ver LEIA_ME.md). Saídas: pares_triados.csv (um par por linha, com os fatores, o padrão e o veredito) e
resumo.csv (pares e companhias por veredito).
"""
import hashlib
import math
from pathlib import Path

import polars as pl

c = pl.col
ROOT = Path.cwd()
O = Path(__file__).resolve().parent
BASE = ROOT / "data/exports/mestrado_didatico_v17_20261030/base_principal.parquet"
CAP = ROOT / "data/research/ff3_capitalizacao_v17_20261030/capitalizacao_documental_contemporanea.parquet"
CASH = ROOT / "data/research/eventos_b3_20261126/eventos_dinheiro.parquet"
STOCK = ROOT / "data/research/eventos_b3_20261126/eventos_acoes.parquet"
YAHOO = ROOT / "data/research/precos_yahoo_20261126/precos.parquet"
PARES = O / "entrada_pares_estresse.csv"  # cópia de /mnt/project-files/estresse_base_20261208/capitalizacao_faixa_20a50pct_sem_explicacao.csv
SHA = {
    PARES: "b255180fcd36e7639fcd5cfb69582b0bdcd441b5de60a6928accb1b5c20e7179",
}
LIM = math.log(1.1)  # um fator conta quando passa de 10%
CLASSES = ["ON", "PNA", "PNB", "PNC", "PND"]


def sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for block in iter(lambda: f.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


def _br(x):
    return float(str(x).replace(".", "").replace(",", ".")) if x not in (None, "") else None


def classes(row):
    """Classes com quantidade: (quantidade, preço observado, estimada, valor)."""
    out = {}
    for k in CLASSES:
        q = row.get("q_" + k)
        if q:
            out[k] = (q, row.get("p_" + k), bool(row.get("estimada_" + k)), row.get("me_" + k))
    if not any(k.startswith("PN") for k in out) and row.get("q_PN"):
        out["PN"] = (row["q_PN"], row.get("p_PN"), bool(row.get("estimada_PN")), row.get("me_PN"))
    return out


def decompor(a, b, cls):
    A, B = classes(a), classes(b)
    mv0 = sum(t[3] or 0 for t in A.values())
    mv1 = sum(t[3] or 0 for t in B.values())
    cf, ok = 0.0, True
    for k in set(A) | set(B):
        if k in A and k in B and B[k][3] and B[k][0]:
            cf += A[k][0] * B[k][3] / B[k][0]
        elif k in A:
            ok = False
    qeff = mv1 / cf if ok and cf else None
    peff = cf / mv0 if ok and mv0 else None
    ck = cls if cls in A else ("PN" if cls == "PN" and "PN" in A else next((k for k in A if cls == "PN" and k.startswith("PN")), None))
    pc = None
    if ck and ck in B and A[ck][1] and B[ck][1] and not A[ck][2] and not B[ck][2]:
        pc = B[ck][1] / A[ck][1]
    troca = sorted(k for k in set(A) & set(B) if A[k][2] != B[k][2])
    estimadas = sorted(k for k in set(A) | set(B) if (k in A and A[k][2]) or (k in B and B[k][2]))
    preco_igual = bool(ck and ck in B and A[ck][1] and A[ck][1] == B[ck][1])
    return dict(mv_cap0=mv0, mv_cap1=mv1, qeff=qeff, peff=peff, pc=pc, classe_ret_cap=ck, troca_estimada=",".join(troca),
                classes_estimadas=",".join(estimadas), classes=",".join(sorted(set(A) | set(B))), preco_classe_igual=preco_igual,
                doc0=a.get("doc_ON") or a.get("doc_PN"), tipo0=a.get("tipo_doc_ON") or a.get("tipo_doc_PN"), ref0=a.get("ref_ON") or a.get("ref_PN"),
                doc1=b.get("doc_ON") or b.get("doc_PN"), tipo1=b.get("tipo_doc_ON") or b.get("tipo_doc_PN"), ref1=b.get("ref_ON") or b.get("ref_PN"),
                eventos_motor=sum((b.get(f"n_{t}_{k}") or 0) - (a.get(f"n_{t}_{k}") or 0) for t in ("eventos", "fluxos", "conversoes") for k in ("ON", "PN")))


def proventos(cash, code, tipo, d0, d1):
    """Fator dos proventos em dinheiro com data ex em (d0, d1]: produto de 1 / (1 - valor / preço anterior)."""
    x = cash.filter((c("code") == code) & (c("tipo") == tipo) & (c("ex") > d0) & (c("ex") <= d1))
    f, txt = 1.0, []
    for v, p, n, ex, kind in x.select("v", "p", "n", "ex", "corporateAction").iter_rows():
        if v and p and n:
            r = (v / n) / p
            if 0 < r < 1:
                f /= 1 - r
                txt.append(f"{kind.strip()} {ex} {r:.1%}")
    return f, "; ".join(txt)


def _am(d, k):
    m = d.year * 12 + d.month - 1 + k
    return f"{m // 12}-{m % 12 + 1:02d}"


def padrao_quantidade(d, cap):
    """Quantidade em circulação 3 meses antes de F0, em F0, em F, 3 e 6 meses depois de F (fins de mês do valor de mercado)."""
    q = {(a, b): v for a, b, v in cap.select("company_id", "ano_mes", (c("q_ON").fill_null(0) + c("q_PN_total").fill_null(0)).alias("q")).iter_rows()}

    def perto(a, b):
        return bool(a and b and abs(math.log(a / b)) < math.log(1.05))
    out = []
    for r in d.iter_rows(named=True):
        cid = r["company_id"]
        qa, q0 = q.get((cid, _am(r["mvd"], -3))), q.get((cid, _am(r["mvd"], 0)))
        q1, qb, qb6 = (q.get((cid, _am(r["mvd1"], k))) for k in (0, 3, 6))
        if perto(q0, q1) or not (q0 and q1):
            pat = None
        elif perto(qa, q1) and (perto(qb, q1) or qb is None):
            pat = "F0_fora_da_serie"
        elif perto(q0, qb):
            pat = "F_fora_da_serie"
        elif perto(q1, qb) and perto(q1, qb6 or qb):
            pat = "degrau_persistente"
        else:
            pat = "instavel"
        out.append(dict(company_id=cid, F=r["F"], q_m3=qa, q0=q0, q1=q1, q_p3=qb, q_p6=qb6, padrao=pat))
    return pl.DataFrame(out, infer_schema_length=None)


# Documentos conferidos (CSV da CVM ou leitura do documento) e casos examinados um a um nesta triagem.
EXAMINADOS = {
    ("BR_CVM_006505", "2021-09-30"): "erro_tesouraria_escala_conferido",  # ITR 2T21: tesouraria 300.000 em unidades com capital em milhares
    ("BR_CVM_006505", "2021-12-31"): "erro_tesouraria_escala_conferido",  # o par seguinte volta do mesmo erro
    ("BR_CVM_019615", "2020-03-31"): "erro_provavel_documento_no_rad",  # DFP 2019: tesouraria 370 milhões; ITR 2020: 150 mil
    ("BR_CVM_019925", "2017-06-30"): "erro_provavel_documento_no_rad",  # FRE 05/2017 407 mi, ITR 2T17 297 mi, ITR 3T17 406 mi
    ("BR_CVM_019925", "2017-09-30"): "erro_provavel_documento_no_rad",
    ("BR_CVM_019925", "2017-12-31"): "erro_provavel_documento_no_rad",
    ("BR_CVM_020265", "2012-12-31"): "erro_provavel_documento_no_rad",  # ITR 3T12 439 mi entre FRE 09/2012 e DFP 2012 com 570 mi
    ("BR_CVM_020265", "2013-03-31"): "erro_provavel_documento_no_rad",
    ("BR_CVM_023825", "2020-09-30"): "erro_provavel_documento_no_rad",  # FRE 05/2020 com 261,7 mi entre documentos com 297 mi
    ("BR_CVM_013986", "2026-06-30"): "erro_provavel_documento_no_rad",  # FRE 05/2026 com 983,9 mi entre DFP 2025 e FRE seguinte com 1.235 mi
}


def veredito(r):
    k = (r["company_id"], str(r["F"]))
    if k in EXAMINADOS:
        return EXAMINADOS[k]
    cs = r["causa"]
    if cs.startswith("quantidade"):
        if r["padrao"] in ("F0_fora_da_serie", "F_fora_da_serie"):
            return "quantidade_vai_e_volta_examinar"
        if r["padrao"] == "degrau_persistente" and r["ref1"] is not None and str(r["ref1"]) <= str(r["mvd"]):
            return "aumento_ja_existia_em_F0_documento_entregue_depois"
        if r["padrao"] == "degrau_persistente":
            return "emissao_ou_evento_real_documentado"
        return "varios_eventos_seguidos"
    if cs.startswith("classe_estimada_alterna"):
        return "classe_sem_negocio_alterna_preco_proprio_e_da_mais_liquida"
    if cs.startswith("classe_do_retorno_estimada") or cs.startswith("sem_preco_da_classe"):
        return "unit_ou_classe_do_retorno_sem_preco_proprio"
    if cs.startswith("composicao_classes"):
        return "classes_com_precos_divergentes_classe_iliquida"
    if cs.startswith("retorno:"):
        if "preco_sem_variacao" in cs or (r["pc"] is not None and r["pc"] == 1.0):
            return "papel_sem_negocio_ou_de_centavos"
        if "proventos" in cs:
            return "retorno_total_inclui_proventos"
        if "datas_da_janela" in cs:
            return "janela_do_retorno_comeca_no_pregao_seguinte"
        if "evento_em_acoes" in cs:
            return "evento_em_acoes_na_janela"
        return "retorno_diferente_do_preco_conferir_cotahist"
    return "fatores_pequenos_somados"


def main():
    for p, h in SHA.items():
        if sha256(p) != h:
            raise SystemExit(f"{p.name} com outro sha256")
    pares = pl.read_csv(PARES, try_parse_dates=True)
    b = pl.read_parquet(BASE).select(
        "company_id", F=c("formation_date").cast(pl.Date), mvd=c("market_value_date").cast(pl.Date), cls=c("share_class"),
        ret=c("return_future_pct"), src=c("price_source"), sym=c("provider_symbol"), entry=c("entry_date").cast(pl.Date),
        exit=c("exit_date").cast(pl.Date), complete_mercado=c("complete_mercado"))
    p = pares.join(b, left_on=["company_id", "F0"], right_on=["company_id", "F"], how="left").join(
        b.select("company_id", "F", mvd1="mvd"), on=["company_id", "F"], how="left")
    cap = pl.read_parquet(CAP).filter(c("finalidade") == "mensal")
    capd = {(r["company_id"], r["ano_mes"]): r for r in cap.iter_rows(named=True)}
    cash = pl.read_parquet(CASH).with_columns(
        ex=c("lastDatePriorEx").str.to_date("%d/%m/%Y"), v=c("valueCash").map_elements(_br, return_dtype=pl.Float64),
        p=c("closingPricePriorExDate").map_elements(_br, return_dtype=pl.Float64), n=c("quotedPerShares").map_elements(_br, return_dtype=pl.Float64),
        tipo=c("typeStock").str.strip_chars())
    # a data ex é o pregão seguinte a lastDatePriorEx: provento com lastDatePriorEx em [d0, d1) cai na janela (d0, d1]
    cash = cash.with_columns(ex=c("ex") + pl.duration(days=1))
    stock = pl.read_parquet(STOCK).with_columns(d=c("lastDatePrior").str.to_date("%d/%m/%Y", strict=False) + pl.duration(days=1))
    y = pl.read_parquet(YAHOO).select("provider_symbol", "date", "adjusted_close").sort("provider_symbol", "date")
    ys = {k: g for (k,), g in y.group_by("provider_symbol")}

    def yclose(sym, d):
        g = ys.get(sym)
        if g is None or d is None:
            return None
        g = g.filter(c("date") <= d)
        return g["adjusted_close"][-1] if g.height else None

    rows = []
    for r in p.iter_rows(named=True):
        a = capd.get((r["company_id"], r["mvd"].strftime("%Y-%m")))
        bb = capd.get((r["company_id"], r["mvd1"].strftime("%Y-%m")))
        dec = decompor(a, bb, r["cls"])
        tipo = {"ON": "ON", "PN": "PN", "PNA": "PNA", "PNB": "PNB", "UNT": "UNT"}.get(r["cls"], r["cls"])
        div, divtxt = proventos(cash, r["ticker"][:4], tipo, r["mvd"], r["mvd1"])
        ev = stock.filter((c("code") == r["ticker"][:4]) & (c("d") > r["mvd"]) & (c("d") <= r["mvd1"]))
        evtxt = "; ".join(f"{lab} {d} {f}" for lab, d, f in ev.select("label", "d", "factor").iter_rows())
        y0, y1, ye, yx = (yclose(r["sym"], d) for d in (r["mvd"], r["mvd1"], r["entry"], r["exit"]))
        datas = (yx / ye) / (y1 / y0) if all((y0, y1, ye, yx)) else None
        rows.append(dict(company_id=r["company_id"], F=r["F"], xR_mes=(y1 / y0) if y0 and y1 else None, fator_datas=datas,
                         fator_proventos=div, proventos=divtxt, eventos_acoes=evtxt, **dec))
    d = p.join(pl.DataFrame(rows, infer_schema_length=None), on=["company_id", "F"])
    d = d.with_columns(mix=c("peff") / c("pc"), adj=c("pc") / c("xR"))

    def lg(v):
        return abs(math.log(v)) if v else None

    def causa(r):
        lq, lm, la = lg(r["qeff"]), lg(r["mix"]), lg(r["adj"])
        if lq is None:
            return "sem_decomposicao"
        resto = lg(r["xQ"] / r["qeff"])
        cs = []
        if lq >= LIM:
            cs.append("quantidade")
        if lq < LIM or resto >= LIM:
            if r["mix"] is None:
                cs.append("classe_do_retorno_estimada" if r["classes_estimadas"] else "sem_preco_da_classe")
            else:
                if lm >= LIM:
                    cs.append("classe_estimada_alterna" if r["troca_estimada"] else "composicao_classes")
                if la >= LIM:
                    # o preço bruto difere do retorno: proventos, datas ou eventos em ações
                    sub = []
                    if lg(r["fator_proventos"]) >= LIM / 2:
                        sub.append("proventos")
                    if r["fator_datas"] and lg(r["fator_datas"]) >= LIM / 2:
                        sub.append("datas_da_janela")
                    if r["eventos_acoes"]:
                        sub.append("evento_em_acoes")
                    if r["preco_classe_igual"]:
                        sub.append("preco_sem_variacao")
                    cs.append("retorno:" + ("+".join(sub) if sub else "outro"))
            if not cs:
                cs.append("soma_de_fatores_pequenos")
        return " | ".join(cs)

    d = d.with_columns(causa=pl.Series([causa(r) for r in d.iter_rows(named=True)]))
    d = d.join(padrao_quantidade(d, cap), on=["company_id", "F"], how="left")
    d = d.with_columns(veredito=pl.Series([veredito(r) for r in d.iter_rows(named=True)]))
    cols = ["company_id", "name", "ticker", "cls", "F0", "F", "mvd", "mvd1", "mv0", "mv", "xR", "xQ", "qeff", "mix", "adj", "pc", "peff",
            "fator_proventos", "proventos", "fator_datas", "xR_mes", "eventos_acoes", "troca_estimada", "classes_estimadas", "classes",
            "preco_classe_igual", "tipo0", "doc0", "ref0", "tipo1", "doc1", "ref1", "eventos_motor", "src", "complete_mercado", "q_m3", "q0", "q1",
            "q_p3", "q_p6", "padrao", "causa", "veredito"]
    d.select(cols).sort("causa", "company_id", "F").write_csv(O / "pares_triados.csv", float_precision=6)
    s = d.group_by("veredito").agg(pares=pl.len(), companhias=c("company_id").n_unique()).sort("pares", descending=True)
    s.write_csv(O / "resumo.csv")
    print(s)


if __name__ == "__main__":
    main()
