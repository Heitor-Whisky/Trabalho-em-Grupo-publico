"""Conferência E2 (fase E, 13/12/2026), M1: conflito de rotas, acumulado sem trava de sinal nem de tamanho (achado 5 da auditoria de 08/12).

Lê as células extraídas por extrair_celulas.py (formula = accumulated_route_preferred_over_disagreeing_quarter_sum, as duas visões), o painel largo
PIT (as colunas *_ytd_same_doc e *_quarter_same_doc, que o reapresentado não traz) e a trava do acumulado contraditado gravada no contrato de reintegração da visão.

Por célula: companhia, data, variável, A (valor da célula, a rota do acumulado), Q (quarter_sum_value do hypotheses_json), diferença relativa
abs(A-Q)/max(abs(A),abs(Q)), sinais e faixa (sinais opostos primeiro; depois até 5%, 5-20%, 20-50%, 50-100%, acima de 100%).

"A trava olhou a célula" (definição operacional desta conferência): alguma linha lida pela rota do acumulado ou pela soma dos trimestres da
célula (origins de cada rota, no calculation_json) está listada na trava accumulated_contradiction_guard do contrato (linha do acumulado
contraditado, trimestre isolado, linhas que repetem, e as três linhas de cada par do primeiro trimestre). A trava só lista acumulados com sinal
trocado ou cerca de mil vezes diferentes do acumulado anterior mais o trimestre isolado do próprio ITR (DRE, versionado/live/acumulado_contraditado.json);
a coluna caso_ttm diz, além disso, se o par (A, Q) da própria célula cairia nesses critérios.

Desempate, para as 30 maiores diferenças relativas em receita (revenue_ttm, round7__revenue_ttm), EBIT (ebit_ttm, round7__ebit_ttm) e lucro
(net_income_total_ttm), por visão: A = anual anterior + acumulado corrente (Yc) - acumulado do ano anterior (Yp); Q = soma de quatro trimestres,
os do exercício corrente (Sc) e os do anterior (Sp). A diferença está na perna corrente (Yc - Sc) ou na anterior ((anual - Yp) - Sp). Yc é o
<conceito>_ytd_same_doc da linha; Yp o <conceito>_ytd_same_doc_prior_year da linha (o comparativo do mesmo documento); Sc e Sp vêm dos
componentes da soma (accepted_quarters_candidate). O documento seguinte da perna (o ITR do trimestre seguinte no mesmo exercício; o da data de
doze meses antes para a perna anterior) dá o acumulado dele menos o trimestre isolado dele (<conceito>_ytd_same_doc - <conceito>_quarter_same_doc
na linha seguinte do painel): perto (5%, a confirm_tolerance da trava) do número de A confirma A; perto do número de Q confirma Q. Fim de exercício
em dezembro (o 3º trimestre não tem documento seguinte com trimestre isolado: a DFP não o traz).

Só leitura. Uso: python -m marketdata conferir --esperar --teto 4 m1_conflito_rotas.py <trilha> <extracao> <saida_pequena> <saida_grande>
"""
import ast
import json
import sys
from datetime import date
from pathlib import Path

import polars as pl

CONCEITO = {"revenue_ttm": "revenue", "round7__revenue_ttm": "revenue", "ebit_ttm": "ebit", "round7__ebit_ttm": "ebit",
            "net_income_total_ttm": "net_income_total"}
GRUPO = {"revenue_ttm": "receita", "round7__revenue_ttm": "receita", "ebit_ttm": "ebit", "round7__ebit_ttm": "ebit", "net_income_total_ttm": "lucro"}
TOL = 0.05
CONTRATO = {"pit": "dependency_contract_reintegracao_v17.json", "restated": "dependency_contract_reintegracao_v17_reapresentado.json"}


def _lista(x):
    if x is None:
        return []
    if isinstance(x, str):
        try:
            x = ast.literal_eval(x)
        except (ValueError, SyntaxError):
            return []
    return list(x or [])


def _rota(calc: dict, fim: str):
    pilha = [calc]
    while pilha:
        n = pilha.pop(0)
        if isinstance(n, str):
            try:
                n = ast.literal_eval(n)
            except (ValueError, SyntaxError):
                continue
        if not isinstance(n, dict):
            continue
        if "accumulated_route" in n and str(n.get("period_end") or "")[:10] == fim:
            return n
        pilha += [n.get("original_route")] + list(n.get("inputs") or [])
    return None


def _dict(x):
    return ast.literal_eval(x) if isinstance(x, str) else (x or {})


def linhas_trava(contrato: dict) -> set:
    g = (contrato.get("accepted_quarters") or {}).get("accumulated_contradiction_guard") or {}
    out = set()
    for ytd, e in (g.get("contradicted") or {}).items():
        out |= {ytd, e.get("quarter_alone"), *_lista(e.get("same_year_to_date")), *_lista(e.get("same_quarter_alone"))}
    for e in g.get("first_quarter") or []:
        out |= {e.get("first_quarter"), e.get("year_to_date"), e.get("quarter_alone"), *_lista(e.get("same_first_quarter")),
                *_lista(e.get("same_year_to_date")), *_lista(e.get("same_quarter_alone"))}
    out.discard(None)
    return out


def caso(a: float, q: float) -> str:
    """Os critérios da trava (sinal trocado, fator 1.000, piso de R$ 1 milhão) aplicados ao par (A, Q) da célula."""
    if not a or not q or abs(a - q) <= 1e6:
        return ""
    if abs(a + q) <= 0.05 * abs(q):
        return "sinal_trocado"
    r = a / q
    return "outra_escala" if any(abs(r / f - 1) <= 0.05 for f in (1000, 1 / 1000)) else ""


def faixa(a, q):
    if a is None or q is None:
        return "sem_valor"
    if a * q < 0:
        return "sinais_opostos"
    d = abs(a - q) / max(abs(a), abs(q)) if max(abs(a), abs(q)) else 0.0
    return "ate_5" if d <= .05 else "5_20" if d <= .2 else "20_50" if d <= .5 else "50_100" if d <= 1 else "acima_100"


def mais_meses(ref: str, meses: int) -> str:
    d = date.fromisoformat(ref)
    m = d.month - 1 + meses
    a, m = d.year + m // 12, m % 12 + 1
    fim = date(a + (m == 12), m % 12 + 1, 1).toordinal() - 1
    return date.fromordinal(fim).isoformat()


def perto(x, y):
    return x is not None and y is not None and abs(x - y) <= TOL * max(abs(y), 1.0)


def main(trilha: str, extracao: str, saida: str, grande: str) -> None:
    trilha, saida, grande = Path(trilha), Path(saida), Path(grande)
    saida.mkdir(parents=True, exist_ok=True)
    tudo = []
    for visao in ("pit", "restated"):
        trava = linhas_trava(json.loads((trilha / "insumos" / CONTRATO[visao]).read_text("utf8")))
        celulas = pl.read_parquet(Path(extracao) / f"m1_conflito_{visao}.parquet")
        # o painel largo reapresentado não traz as colunas *_same_doc (todas vazias): o desempate da visão reapresentada lê os números dos
        # documentos no painel PIT (a primeira versão de cada documento)
        largo = pl.read_parquet(trilha / "pit" / "reintegrado" / "analytical_wide.parquet")
        largo = {(r["company_id"], r["reference_date"][:10]): r for r in largo.iter_rows(named=True)}
        linhas = []
        for r in celulas.iter_rows(named=True):
            ref = r["reference_date"][:10]
            hip = [h for h in json.loads(r["hypotheses_json"] or "[]") if h.get("hypothesis") == "accumulated_route_preferred_over_disagreeing_quarter_sum"]
            q = float(hip[-1]["quarter_sum_value"]) if hip else None
            a = r["value"]
            calc = json.loads(r["calculation_json"] or "{}")
            sel = _rota(calc, ref) or {}
            ra, rq = _dict(sel.get("accumulated_route")), _dict(sel.get("quarter_sum_route"))
            origens = set(_lista(ra.get("origins"))) | set(_lista(rq.get("origins")))
            listadas = sorted(origens & trava)
            comp = (calc.get("accepted_quarters_candidate") or {}).get("components") or []
            ano = ref[:4]
            sc = sum(c["value"] for c in comp if str(c["reference_date"])[:4] == ano and c.get("value") is not None)
            sp = sum(c["value"] for c in comp if str(c["reference_date"])[:4] < ano and c.get("value") is not None)
            linha = {"visao": visao, "company_id": r["company_id"], "reference_date": ref, "knowledge_date": r["knowledge_date"], "variable": r["variable"],
                     "A": a, "Q": q, "dif_rel": (abs(a - q) / max(abs(a), abs(q))) if a is not None and q is not None and max(abs(a), abs(q)) else None,
                     "sinal_A": (a > 0) - (a < 0) if a is not None else None, "sinal_Q": (q > 0) - (q < 0) if q is not None else None,
                     "faixa": faixa(a, q), "caso_ttm": caso(a, q) if a is not None and q is not None else "",
                     "trava_olhou": bool(listadas), "linhas_na_trava": " ".join(listadas), "guarda_no_calculo": "accumulated_contradiction_guard" in (r["calculation_json"] or ""),
                     "n_componentes_Q": len(comp), "Sc": sc, "Sp": sp}
            linhas.append(linha)
            if r["variable"] not in CONCEITO:
                continue
            k = CONCEITO[r["variable"]]
            w = largo.get((r["company_id"], ref)) or {}
            yc, yp = w.get(f"{k}_ytd_same_doc"), w.get(f"{k}_ytd_same_doc_prior_year")
            anual = a - yc + yp if None not in (a, yc, yp) else None
            d_cor = yc - sc if yc is not None else None
            d_ant = (anual - yp) - sp if anual is not None else None
            perna = None if d_cor is None or d_ant is None else ("corrente" if abs(d_cor) >= abs(d_ant) else "anterior")
            mes = int(ref[5:7])
            if perna == "corrente":
                seguinte, lado_a, lado_q = (mais_meses(ref, 3) if mes in (3, 6) else None), yc, sc
            elif perna == "anterior":
                seguinte = mais_meses(mais_meses(ref, -12), 3) if mes in (3, 6) else None
                lado_a, lado_q = yp, (anual - sp if anual is not None else None)
            else:
                seguinte, lado_a, lado_q = None, None, None
            ns = largo.get((r["company_id"], seguinte)) if seguinte else None
            implicado = (ns.get(f"{k}_ytd_same_doc") - ns.get(f"{k}_quarter_same_doc")
                         if ns and ns.get(f"{k}_ytd_same_doc") is not None and ns.get(f"{k}_quarter_same_doc") is not None else None)
            if perna is None:
                veredito = "sem_decomposicao"
            elif seguinte is None:
                veredito = "sem_documento_seguinte"
            elif implicado is None:
                veredito = "sem_documento_seguinte"
            else:
                ca, cq = perto(implicado, lado_a), perto(implicado, lado_q)
                veredito = "confirma_A" if ca and not cq else "confirma_Q" if cq and not ca else "nenhum"
            linha.update(grupo=GRUPO[r["variable"]], Yc=yc, Yp=yp, anual_implicito=anual, dif_perna_corrente=d_cor, dif_perna_anterior=d_ant,
                         perna=perna, data_seguinte=seguinte, documento_seguinte=(ns or {}).get("observation_document") if ns else None,
                         implicado_seguinte=implicado, lado_A=lado_a, lado_Q=lado_q, veredito=veredito)
        tudo += linhas
    t = pl.DataFrame(tudo, infer_schema_length=None)
    t.write_parquet(grande / "m1_celulas.parquet")
    base = ["visao", "company_id", "reference_date", "knowledge_date", "variable", "A", "Q", "dif_rel", "sinal_A", "sinal_Q", "faixa", "caso_ttm",
            "trava_olhou", "linhas_na_trava"]
    t.select(base).sort("visao", "variable", "company_id", "reference_date").write_csv(grande / "m1_celulas.csv")
    if (grande / "m1_celulas.csv").stat().st_size <= 5e6:
        t.select(base).sort("visao", "variable", "company_id", "reference_date").write_csv(saida / "m1_celulas.csv")
    ordem = ["sinais_opostos", "ate_5", "5_20", "20_50", "50_100", "acima_100", "sem_valor"]
    cont = (t.group_by("visao", "variable", "faixa").len().pivot(on="faixa", index=["visao", "variable"], values="len").fill_null(0))
    cont = cont.select("visao", "variable", *[c for c in ordem if c in cont.columns]).sort("visao", "variable")
    cont.write_csv(saida / "m1_contagem_variavel_faixa.csv")
    olhou = t.group_by("visao", "trava_olhou", "caso_ttm").agg(pl.len().alias("celulas"), pl.col("company_id").n_unique().alias("companhias")).sort("visao", "trava_olhou", "caso_ttm")
    olhou.write_csv(saida / "m1_trava_olhou.csv")
    neg = t.filter(pl.col("variable").is_in(["revenue_ttm", "round7__revenue_ttm"]) & (pl.col("A") < 0)).select(*base, "Sc", "Sp").sort("visao", "company_id", "reference_date", "variable")
    neg.write_csv(saida / "m1_receita_acumulado_negativo.csv")
    top = (t.filter(pl.col("grupo").is_not_null()).sort("dif_rel", descending=True, nulls_last=True)
           .group_by("visao", "grupo", maintain_order=True).head(30))
    top.select("grupo", *base, "perna", "Yc", "Yp", "anual_implicito", "Sc", "Sp", "dif_perna_corrente", "dif_perna_anterior", "data_seguinte",
               "documento_seguinte", "implicado_seguinte", "lado_A", "lado_Q", "veredito").write_csv(saida / "m1_top30_desempate.csv")
    vered = top.group_by("visao", "grupo", "veredito").len().sort("visao", "grupo", "veredito")
    vered.write_csv(saida / "m1_top30_vereditos.csv")
    pl.Config.set_tbl_rows(80)
    pl.Config.set_tbl_cols(12)
    print(t.group_by("visao").agg(pl.len(), pl.col("company_id").n_unique().alias("companhias")))
    print(cont)
    print(olhou)
    print("receita com acumulado negativo:", neg.height)
    print(neg.select("visao", "company_id", "reference_date", "variable", "A", "Q", "faixa"))
    print(vered)


if __name__ == "__main__":
    main(*sys.argv[1:5])
