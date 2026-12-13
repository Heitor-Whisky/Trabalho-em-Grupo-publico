"""Conferência E2 (fase E, 13/12/2026), M1 estendido: desempate pelo documento seguinte para TODAS as células da rota em conflito.

Para cada célula com formula = accumulated_route_preferred_over_disagreeing_quarter_sum (extraída por extrair_celulas.py), em todas as variáveis:

A (rota do acumulado) = anual anterior + acumulado corrente (Yc) - acumulado do ano anterior (Yp). As três linhas vêm das origins da rota do
acumulado no calculation_json, lidas nas tabelas de contas da visão (insumos/{current,basic,legacy}_candidate_accounts_v17[_reapresentado].parquet,
por canonical_id) e classificadas pelas datas: fim = data da célula -> Yc; fim = doze meses antes e início = início do exercício -> Yp; doze meses
terminando antes -> anual. A reconstrução anual + Yc - Yp é conferida contra A (coluna reconstrucao_ok). Em dezembro A é o anual (Yc) e só há a perna corrente.
Q (soma dos trimestres) = Sc + Sp: componentes da soma (accepted_quarters_candidate) do exercício corrente (Sc) e do anterior (Sp).

A diferença está na perna corrente (Yc - Sc) ou na anterior ((anual - Yp) - Sp); fica a perna de maior diferença. O documento seguinte diz qual lado está certo:
- perna corrente, fonte itr_seguinte: o ITR do trimestre seguinte do mesmo exercício (data + 3 meses, se não for o fim do exercício) traz o acumulado
  até lá e o trimestre isolado; acumulado - isolado é o acumulado na data da célula segundo o documento seguinte;
- perna corrente, fonte comparativo_ano_seguinte (quando não há itr_seguinte: 3º trimestre e dezembro): o documento da mesma data um ano depois
  traz o acumulado da data da célula como comparativo (mesmo início, mesmo fim);
- perna anterior, fonte itr_seguinte: o ITR de doze meses antes + 3 meses, acumulado - isolado;
- perna anterior, fonte documento_original (quando não há itr_seguinte): o documento da data de doze meses antes, que é anterior e não seguinte;
  Yp, o lado de A, já é o comparativo do documento da célula, que é o documento seguinte desse período. Fica em tabela separada.
O "4T derivado" (anual da DFP menos o acumulado de nove meses) não serve de testemunha: é a própria conta que a soma dos trimestres faz.
Versão do documento seguinte: a primeira entregue na visão PIT, a última na reapresentada.

Veredito: perto (5%, a confirm_tolerance da trava; max(|lado|, 1)) só do lado de A -> acumulado; só do de Q -> soma_trimestres; dos dois ->
ambos (a diferença da perna cabe nos 5%); de nenhum -> nenhum; sem as linhas -> sem_documento; origins que não decompõem em anual/Yc/Yp
(ou A vazio) -> sem_decomposicao; anual + Yc - Yp lido nas contas diferente de A -> reconstrucao_divergente (em geral escala: a célula corrigiu
a unidade de uma linha que a tabela de contas guarda sem a correção); testemunha que é o próprio documento de onde A tirou a linha (toda a
fonte comparativo_ano_seguinte da visão reapresentada, que já lê o acumulado no comparativo do documento do ano seguinte) -> mesmo_documento_de_A,
porque não desempata nada; testemunha que é um dos documentos de onde a soma dos trimestres tirou algum componente (component_documents; comum na
perna anterior: o 4º trimestre derivado = anual - nove meses usa o mesmo ITR de setembro que serve de testemunha) -> mesmo_documento_de_Q.

Só leitura. Uso, uma visão por processo e depois a junção:
  python -m marketdata conferir --esperar --teto 4 m1b_desempate_todas.py <trilha> <extracao> <saida_pequena> <saida_grande> pit|restated
  python -m marketdata conferir --esperar --teto 4 m1b_desempate_todas.py <trilha> <extracao> <saida_pequena> <saida_grande> juntar
"""
import json
import sys
from datetime import date, timedelta
from pathlib import Path

import polars as pl

sys.path.insert(0, str(Path(__file__).resolve().parent))
from m1_conflito_rotas import _dict, _lista, _rota, faixa, mais_meses  # noqa: E402

GRUPO = {"revenue_ttm": "receita", "round7__revenue_ttm": "receita", "ebit_ttm": "ebit", "round7__ebit_ttm": "ebit",
         "net_income_total_ttm": "lucro_liquido", "net_income_owners_ttm": "lucro_controladores", "profit_before_tax_ttm": "lucro_antes_ir",
         "income_tax_ttm": "ir_csll", "discontinued_profit_ttm": "operacao_descontinuada", "cfo_ttm": "fco", "round7__cfo_ttm": "fco",
         "dda_dva_ttm": "depreciacao_dva"}
TOL = 0.05
SUFIXO = {"pit": "", "restated": "_reapresentado"}
COLS = ["canonical_id", "company_id", "document_type", "reference_date", "filing_version", "filing_date", "statement_type", "consolidated",
        "account_code", "start_date", "end_date", "analytic_value", "document_key"]
ORDEM_FAIXA = ["sinais_opostos", "ate_5", "5_20", "20_50", "50_100", "acima_100", "sem_valor"]
ORDEM_VER = ["acumulado", "soma_trimestres", "ambos", "nenhum", "sem_documento", "sem_decomposicao", "reconstrucao_divergente", "mesmo_documento_de_A", "mesmo_documento_de_Q"]


def perto(x, y):
    return x is not None and y is not None and abs(x - y) <= TOL * max(abs(y), 1.0)


def contas(trilha: Path, visao: str, filtro) -> pl.DataFrame:
    partes = []
    for prioridade, nome in enumerate(("current", "basic", "legacy")):
        f = trilha / "insumos" / f"{nome}_candidate_accounts_v17{SUFIXO[visao]}.parquet"
        partes.append(pl.scan_parquet(f).select(COLS).filter(filtro).with_columns(pl.lit(prioridade).alias("prioridade"),
                                                                                 pl.col("analytic_value").cast(pl.Float64)).collect())
    t = pl.concat(partes)
    return t.sort("prioridade").unique(["document_key", "statement_type", "consolidated", "account_code", "start_date", "end_date"], keep="first",
                                         maintain_order=True)


def uma_visao(trilha: Path, extracao: Path, grande: Path, visao: str) -> None:
    celulas = pl.read_parquet(extracao / f"m1_conflito_{visao}.parquet")
    base = []
    for r in celulas.iter_rows(named=True):
        ref = r["reference_date"][:10]
        calc = json.loads(r["calculation_json"] or "{}")
        hip = [h for h in json.loads(r["hypotheses_json"] or "[]") if h.get("hypothesis") == "accumulated_route_preferred_over_disagreeing_quarter_sum"]
        sel = _rota(calc, ref) or {}
        ra = _dict(sel.get("accumulated_route"))
        comp = (calc.get("accepted_quarters_candidate") or {}).get("components") or []
        ano = ref[:4]
        base.append({"visao": visao, "company_id": r["company_id"], "reference_date": ref, "variable": r["variable"],
                     "grupo": GRUPO.get(r["variable"], r["variable"]), "A": r["value"],
                     "Q": float(hip[-1]["quarter_sum_value"]) if hip else None,
                     "formula_A": ra.get("formula"), "origens_A": list(_lista(ra.get("origins"))),
                     "docs_Q": sorted({d for c in comp for d in (c.get("component_documents") or [c.get("observation_document")]) if d}),
                     "Sc": sum(c["value"] for c in comp if str(c["reference_date"])[:4] == ano and c.get("value") is not None),
                     "Sp": sum(c["value"] for c in comp if str(c["reference_date"])[:4] < ano and c.get("value") is not None)})
    ids = sorted({o for b in base for o in b["origens_A"]})
    origem = contas(trilha, visao, pl.col("canonical_id").is_in(ids))
    por_id = {r["canonical_id"]: r for r in origem.iter_rows(named=True)}
    chaves = origem.select("company_id", "account_code").unique()
    # todas as linhas das mesmas companhias e contas: os documentos seguintes
    viz = contas(trilha, visao, pl.col("company_id").is_in(chaves["company_id"].unique().to_list())
                 & pl.col("account_code").is_in(chaves["account_code"].unique().to_list()))
    viz = viz.join(chaves, on=["company_id", "account_code"], how="semi")
    indice: dict = {}
    for r in viz.iter_rows(named=True):
        indice.setdefault((r["company_id"], r["statement_type"], r["consolidated"], r["account_code"], r["reference_date"][:10]), []).append(r)
    print(f"{visao}: {len(base)} células, {len(ids)} origens, {origem.height} achadas, {viz.height} linhas vizinhas", flush=True)

    def no_documento(chave, data_doc, inicio, fim):
        """Valor (início, fim) no documento de data data_doc: primeira versão (PIT) ou última (reapresentada)."""
        linhas = [x for x in indice.get((*chave, data_doc), []) if x["start_date"][:10] == inicio and x["end_date"][:10] == fim]
        if not linhas:
            return None, None
        linhas.sort(key=lambda x: (x["filing_date"] or "", x["filing_version"] or 0))
        x = linhas[0] if visao == "pit" else linhas[-1]
        return x["analytic_value"], x["document_key"]

    def acumulado_menos_isolado(chave, inicio, fim_doc):
        """No ITR de fim fim_doc: acumulado (inicio..fim_doc) - trimestre isolado = acumulado três meses antes, segundo esse ITR."""
        ini_tri = (date.fromisoformat(mais_meses(fim_doc, -3)) + timedelta(days=1)).isoformat()
        ytd, doc = no_documento(chave, fim_doc, inicio, fim_doc)
        tri, doc2 = no_documento(chave, fim_doc, ini_tri, fim_doc)
        if ytd is None or tri is None:
            return None, None
        return ytd - tri, doc

    linhas = []
    for b in base:
        ref = b["reference_date"]
        a, q, sc, sp = b["A"], b["Q"], b["Sc"], b["Sp"]
        rows = [por_id[o] for o in b["origens_A"] if o in por_id]
        menos12 = mais_meses(ref, -12)
        yc = [x for x in rows if x["end_date"][:10] == ref]
        resto = [x for x in rows if x["end_date"][:10] != ref]
        out = dict(b, origens_A=len(b["origens_A"]), origens_achadas=len(rows), docs_Q=" ".join(b["docs_Q"]))
        perna = lado_a = lado_q = valor = fonte = doc = doc_a = None
        reconstr = None
        if len(yc) == 1:
            y = yc[0]
            chave = (y["company_id"], y["statement_type"], y["consolidated"], y["account_code"])
            inicio = y["start_date"][:10]
            Yc = y["analytic_value"]
            yp_l = [x for x in resto if x["end_date"][:10] == menos12]
            an_l = [x for x in resto if x["end_date"][:10] != menos12]
            no_fim = ref[5:7] == "12" or mais_meses(inicio, 11) == ref
            if no_fim:
                # fim de exercício: A é o próprio anual (anual anterior e Yp, se vierem, são a mesma linha e se anulam)
                Yp = anual = 0.0
            elif len(yp_l) == 1 and len(an_l) == 1:
                Yp, anual = yp_l[0]["analytic_value"], an_l[0]["analytic_value"]
            else:
                Yp = anual = None
            if Yp is not None and anual is not None and a is not None:
                reconstr = anual + Yc - Yp
                out.update(Yc=Yc, Yp=Yp, anual=anual, reconstrucao_ok=abs(reconstr - a) <= 1e-6 * max(abs(a), 1.0))
                d_cor = Yc - sc
                d_ant = (anual - Yp) - sp
                out.update(dif_perna_corrente=d_cor, dif_perna_anterior=d_ant)
                if q is not None:
                    perna = "corrente" if no_fim or abs(d_cor) >= abs(d_ant) else "anterior"
                fim_ex = mais_meses(inicio, 11)  # último dia do exercício que começa em inicio
                if perna == "corrente":
                    lado_a, lado_q = Yc, sc
                    doc_a = y["document_key"]
                    seguinte = mais_meses(ref, 3)
                    if ref != fim_ex and seguinte != fim_ex:
                        valor, doc = acumulado_menos_isolado(chave, inicio, seguinte)
                        fonte = "itr_seguinte"
                    if valor is None:
                        ini_c = inicio
                        valor, doc = no_documento(chave, mais_meses(ref, 12), ini_c, ref)
                        fonte = "comparativo_ano_seguinte"
                elif perna == "anterior":
                    lado_a, lado_q = Yp, anual - sp
                    doc_a = yp_l[0]["document_key"]
                    ini_p = yp_l[0]["start_date"][:10]
                    fim_ex_p = mais_meses(ini_p, 11)
                    seguinte = mais_meses(menos12, 3)
                    if menos12 != fim_ex_p and seguinte != fim_ex_p:
                        valor, doc = acumulado_menos_isolado(chave, ini_p, seguinte)
                        fonte = "itr_seguinte"
                    if valor is None:
                        valor, doc = no_documento(chave, menos12, ini_p, menos12)
                        fonte = "documento_original"
        if perna is None:
            veredito = "sem_decomposicao"
        elif not out.get("reconstrucao_ok"):
            veredito = "reconstrucao_divergente"
        elif valor is None:
            veredito, fonte = "sem_documento", None
        elif doc == doc_a:
            veredito = "mesmo_documento_de_A"
        elif doc in b["docs_Q"]:
            veredito = "mesmo_documento_de_Q"
        else:
            ca, cq = perto(valor, lado_a), perto(valor, lado_q)
            veredito = "ambos" if ca and cq else "acumulado" if ca else "soma_trimestres" if cq else "nenhum"
        out.update(faixa=faixa(a, q), dif_rel=(abs(a - q) / max(abs(a), abs(q))) if a is not None and q is not None and max(abs(a), abs(q)) else None,
                   perna=perna, lado_A=lado_a, documento_A=doc_a, lado_Q=lado_q, fonte=fonte, documento=doc, valor_documento=valor, veredito=veredito)
        linhas.append(out)
    t = pl.DataFrame(linhas, infer_schema_length=None)
    t.write_parquet(grande / f"m1b_desempate_{visao}.parquet")
    print(t.group_by("veredito").len().sort("veredito"))
    print(t.group_by("fonte", "veredito").len().sort("fonte", "veredito"))
    if "reconstrucao_ok" in t.columns:
        print(t.group_by("reconstrucao_ok").len())


def juntar(saida: Path, grande: Path) -> None:
    t = pl.concat([pl.read_parquet(grande / f"m1b_desempate_{v}.parquet") for v in ("pit", "restated")], how="diagonal_relaxed")
    colunas = ["visao", "grupo", "variable", "company_id", "reference_date", "A", "Q", "dif_rel", "faixa", "perna", "Yc", "Yp", "anual", "Sc", "Sp",
               "reconstrucao_ok", "lado_A", "documento_A", "lado_Q", "fonte", "documento", "valor_documento", "veredito"]
    todas = t.select(colunas).sort("visao", "grupo", "variable", "company_id", "reference_date")
    todas.write_csv(grande / "m1b_desempate_celulas.csv")
    if (grande / "m1b_desempate_celulas.csv").stat().st_size <= 5e6:
        todas.write_csv(saida / "m1b_desempate_celulas.csv")

    def tabela(por, nome):
        x = t.group_by("visao", *por, "veredito").len().pivot(on="veredito", index=["visao", *por], values="len").fill_null(0)
        x = x.select("visao", *por, *[c for c in ORDEM_VER if c in x.columns])
        x = x.with_columns(pl.sum_horizontal(*[c for c in ORDEM_VER if c in x.columns]).alias("total"))
        x.sort("visao", *por).write_csv(saida / nome)
        return x

    t = t.with_columns(pl.col("faixa").replace({f: f"{i}_{f}" for i, f in enumerate(ORDEM_FAIXA)}).alias("faixa"))
    pl.Config.set_tbl_rows(100)
    pl.Config.set_tbl_cols(14)
    print(tabela(["faixa"], "m1b_vereditos_faixa.csv").sort("visao", "faixa"))
    print(tabela(["grupo"], "m1b_vereditos_grupo.csv").sort("visao", "grupo"))
    print(tabela(["fonte"], "m1b_vereditos_fonte.csv").sort("visao", "fonte"))
    print(tabela(["grupo", "faixa"], "m1b_vereditos_grupo_faixa.csv").height)
    print(t.group_by("visao", "reconstrucao_ok").len().sort("visao", "reconstrucao_ok"))


if __name__ == "__main__":
    trilha, extracao, saida, grande, modo = sys.argv[1:6]
    saida, grande = Path(saida), Path(grande)
    saida.mkdir(parents=True, exist_ok=True)
    grande.mkdir(parents=True, exist_ok=True)
    if modo == "juntar":
        juntar(saida, grande)
    else:
        uma_visao(Path(trilha), Path(extracao), grande, modo)
