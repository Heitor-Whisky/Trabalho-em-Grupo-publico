"""E6, item 2: os aumentos da Q2 sem documento do ato (21 sem documento no IPE e 361 sem prova), por outro documento: o quadro 17.1 do FRE
(capital_social, dados abertos da CVM), que dá, para cada capital subscrito ou integralizado, a data da aprovação e a quantidade.

Mesmo teste estrito da Q2, regra igual para todas:
- o mesmo aumento: dois registros do 17.1 da companhia (subscrito ou integralizado) cuja diferença de quantidade é exatamente o número de
  ações emitidas do 17.2 (tolerância de 1 ação), o de antes com data anterior;
- a data do ato: a do registro de depois, que tem de ser POSTERIOR à deliberação. Se o FRE dá a própria data da deliberação, ele não separa o
  ato da deliberação, e o aumento fica sem prova (salvo quando o 17.2 diz que a deliberação já é a homologação, o que o FRE não diz);
- o par antes e depois: as quantidades dos dois registros.
Linha provada: fim do mês >= data do ato e quantidade da linha = antes (0,1%). Uma classe: depois = (q + emitidas) × preço da linha. Mais de
uma classe: emitidas por classe pelo 17.2 do mesmo aumento, depois = soma por classe de (q + emitidas da classe) × preço da classe.
Camada conferencia_e6_20261213. Data da prova: a entrega do FRE citado.
Uso: python e6_2_fre.py <triagem.csv> <linhas_lotetodos.csv> <pasta_fre> <v15_3.parquet> <v2_24.parquet> <erro_provado.csv> <erro_provado_dezembro.csv> <saida>"""
import hashlib, io, sys, zipfile
from datetime import date
from pathlib import Path
import polars as pl
c = pl.col
tri_p, lin_p, fre, p153, p224, reg_m, reg_d, saida = (Path(x) for x in sys.argv[1:9])
CAMADA = "conferencia_e6_20261213"
tri = pl.read_csv(tri_p, infer_schema_length=0).with_columns(c("quantidade_aumento").cast(pl.Float64))
provados = pl.read_csv(lin_p, infer_schema_length=0).select("company_id", "deliberacao").unique()
ev = tri.select("company_id", "deliberacao", "quantidade_aumento", "tipo").unique().join(provados, on=["company_id", "deliberacao"], how="anti")
print("eventos da triagem:", tri.select("company_id", "deliberacao").unique().height, "| com o ato na Q2:", provados.height, "| a ler aqui:", ev.height)
cds = {int(x[7:]) for x in ev["company_id"].to_list()}
cap, aum, shas = [], [], {}
for z in sorted(fre.glob("fre_cia_aberta_20??.zip")):
    shas[z.name] = hashlib.sha256(z.read_bytes()).hexdigest()
    with zipfile.ZipFile(z) as zz:
        rd = lambda n: pl.read_csv(io.BytesIO(zz.read(n)), separator=";", encoding="latin1", infer_schema_length=0, quote_char=None, truncate_ragged_lines=True)
        idx = rd(z.stem + ".csv").select("CNPJ_CIA", "CD_CVM", "ID_DOC", "DT_RECEB", "VERSAO", "DT_REFER").filter(c("CD_CVM").cast(pl.Int64).is_in(list(cds)))
        for nome, lst in (("capital_social", cap), ("capital_social_aumento", aum)):
            n17 = z.stem.replace("fre_cia_aberta", f"fre_cia_aberta_{nome}") + ".csv"
            if n17 not in zz.namelist():  # o FRE dos dados abertos não traz o 17.2 desde 2024
                continue
            a = rd(n17)
            lst.append(a.join(idx, left_on="ID_Documento", right_on="ID_DOC", how="inner").with_columns(pl.lit(z.name).alias("zip")))
cid = lambda d: d.with_columns(c("CD_CVM").cast(pl.Int64).map_elements(lambda v: f"BR_CVM_{v:06d}", return_dtype=pl.String).alias("company_id"))
cap = cid(pl.concat(cap, how="diagonal_relaxed")).filter(c("Tipo_Capital").is_in(["Capital Subscrito", "Capital Integralizado"]) & c("Data_Autorizacao_Aprovacao").is_not_null()) \
    .with_columns(c("Quantidade_Total_Acoes").cast(pl.Float64).alias("qt"), c("Quantidade_Acoes_Ordinarias").cast(pl.Float64).alias("qon"),
                  c("Quantidade_Acoes_Preferenciais").cast(pl.Float64).alias("qpn")).sort("DT_RECEB")
aum = cid(pl.concat(aum, how="diagonal_relaxed")).with_columns(c("Quantidade_Total_Acoes").cast(pl.Float64).alias("qt")).sort("DT_RECEB")
T = {"v15_3": pl.read_parquet(p153), "v2_24_bruta": pl.read_parquet(p224)}
ja = {(r[0], r[1], "mensal") for r in pl.read_csv(reg_m, infer_schema_length=0).select("company_id", "ano_mes").rows()} | \
     {(r[0], r[1], "dezembro_formacao") for r in pl.read_csv(reg_d, infer_schema_length=0).select("company_id", "ano_mes").rows()}
fmt = lambda n: f"{int(n):,}".replace(",", ".")


def fim_mes(am):
    y, m = int(am[:4]), int(am[5:7])
    return date.fromordinal(date(y + m // 12, m % 12 + 1, 1).toordinal() - 1).isoformat()


def preco(r, cl):
    if r.get(f"p_{cl}") is not None:
        return r[f"p_{cl}"]
    q = r.get(f"q_{cl}") or 0
    outras = sum((r.get(f"q_{k}") or 0) * (r.get(f"p_{k}") or 0) for k in ("ON", "PN") if k != cl)
    return (r["me_documental"] - outras) / q if r["me_documental"] is not None else None if q else None


eventos, linhas, props = [], [], {"mensal": [], "dezembro_formacao": []}
for e in ev.iter_rows(named=True):
    Q, d0, co = e["quantidade_aumento"], e["deliberacao"], e["company_id"]
    k = cap.filter(c("company_id") == co)
    regs = k.select("Data_Autorizacao_Aprovacao", "qt", "qon", "qpn", "Tipo_Capital", "DT_RECEB", "ID_Documento", "VERSAO", "DT_REFER", "zip").unique(
        ["Data_Autorizacao_Aprovacao", "qt"], keep="first", maintain_order=True)
    pares = []
    for de in regs.filter(c("Data_Autorizacao_Aprovacao") >= d0).iter_rows(named=True):
        for an in regs.filter(c("Data_Autorizacao_Aprovacao") < de["Data_Autorizacao_Aprovacao"]).iter_rows(named=True):
            if abs(de["qt"] - an["qt"] - Q) <= 1:
                pares.append((an, de))
    reg = {"company_id": co, "deliberacao": d0, "emitidas": Q, "tipo": e["tipo"], "registros_17_1": regs.height}
    if not regs.height:
        eventos.append(reg | {"resultado": "sem_prova", "motivo": "o FRE aberto não tem 17.1 com data para a companhia"}); continue
    if not pares:
        eventos.append(reg | {"resultado": "sem_prova", "motivo": f"nenhum par do 17.1 com diferença de {fmt(Q)} ações e data não anterior à deliberação"}); continue
    depois_ = [p for p in pares if p[1]["Data_Autorizacao_Aprovacao"] > d0]
    if not depois_:
        an, de = pares[0]
        eventos.append(reg | {"resultado": "sem_prova", "motivo": f"o 17.1 dá a data da própria deliberação ({d0}) ao capital de {fmt(de['qt'])}: não separa o ato da deliberação"}); continue
    an, de = sorted(depois_, key=lambda p: p[1]["Data_Autorizacao_Aprovacao"])[0]
    ato = de["Data_Autorizacao_Aprovacao"]
    doc = (f"FRE ref {de['DT_REFER'][:4]} v{de['VERSAO']} (ID_DOC {de['ID_Documento']}, entregue em {de['DT_RECEB'][:10]}), quadro 17.1: {de['Tipo_Capital'].lower()} "
           f"aprovado em {ato}, {fmt(de['qt'])} ações; antes, {an['Tipo_Capital'].lower()} de {an['Data_Autorizacao_Aprovacao']}, {fmt(an['qt'])} ações "
           f"(FRE ref {an['DT_REFER'][:4]} v{an['VERSAO']}); dados abertos da CVM, {de['zip']}")
    eventos.append(reg | {"resultado": "ato_no_fre", "ato": ato, "antes_17_1": an["qt"], "depois_17_1": de["qt"], "documento": doc, "fre_entrega": de["DT_RECEB"][:10]})
    a17 = aum.filter((c("company_id") == co) & (c("Data_Deliberacao") == d0) & ((c("qt") - Q).abs() <= 1))
    e_on = float(a17["Quantidade_Acoes_Ordinarias"][0] or 0) if a17.height else None
    e_pn = float(a17["Quantidade_Acoes_Preferenciais"][0] or 0) if a17.height else None
    for (fin, am), _ in tri.filter((c("company_id") == co) & (c("deliberacao") == d0)).group_by("finalidade", "ano_mes", maintain_order=True):
        rows = {n: t.filter((c("company_id") == co) & (c("ano_mes") == am) & (c("finalidade") == fin)) for n, t in T.items()}
        if any(r.height != 1 for r in rows.values()):
            continue
        r0, r1 = rows["v15_3"].row(0, named=True), rows["v2_24_bruta"].row(0, named=True)
        q = (r1["q_ON"] or 0) + (r1["q_PN_total"] or 0)
        caso = {"company_id": co, "ano_mes": am, "finalidade": fin, "deliberacao": d0, "ato": ato, "q": q, "emitidas": Q, "antes_17_1": an["qt"],
                "depois_17_1": de["qt"], "uma_classe": not (r1["q_PN_total"] or 0), "ja_no_registro": (co, am, fin) in ja, "antes": r1["me_documental"]}
        if fim_mes(am) < ato: caso["situacao"] = "antes_do_ato"
        elif abs(q - an["qt"]) > 0.001 * an["qt"]: caso["situacao"] = "linha_nao_tem_o_antes_do_fre"
        elif caso["ja_no_registro"]: caso["situacao"] = "ja_no_registro"
        elif r0["me_documental"] is None or r1["me_documental"] is None or abs(r0["me_documental"] / r1["me_documental"] - 1) > 1e-6 or r0["q_ON"] != r1["q_ON"]:
            caso["situacao"] = "tabelas_diferem"
        else:
            if caso["uma_classe"]:
                p = r1["me_documental"] / q; dep = (q + Q) * p; como = f"{fmt(q)} + {fmt(Q)} = {fmt(q + Q)} ao preço da linha ({p:.6g})"
            else:
                varias_pn = any((r1.get(x) or 0) > 0 for x in ("q_PNA", "q_PNB", "q_PNC", "q_PND"))
                pon = r1.get("p_ON") if r1.get("p_ON") is not None else (preco(r1, "ON") if r1["q_ON"] and not varias_pn else None)
                ppn = r1.get("p_PN") if r1.get("p_PN") is not None else (preco(r1, "PN") if (r1.get("q_PN") or 0) and not varias_pn else None)
                if e_on is None or e_on + e_pn != Q or (e_pn and varias_pn):
                    caso["situacao"] = "provada_mais_de_uma_classe_sem_classe"; linhas.append(caso); continue
                if (e_on and pon is None) or (e_pn and ppn is None):
                    caso["situacao"] = "provada_mais_de_uma_classe_sem_preco"; linhas.append(caso); continue
                dep = r1["me_documental"] + e_on * (pon or 0) + e_pn * (ppn or 0)
                como = f"valor da linha + {fmt(e_on)} ON a {pon or 0:.6g} + {fmt(e_pn)} PN a {ppn or 0:.6g} (classes do 17.2, preço de cada classe na linha)"
            caso["situacao"] = "provada"; caso["depois"] = dep
            mot = (f"quantidade_sem_aumento_ja_homologado (conferência E6, regra A do pesquisador de 11/12/2026, data do ato): o quadro 17.1 do FRE dá o capital de "
                   f"{fmt(de['qt'])} ações aprovado em {ato}, contra {fmt(an['qt'])} antes, diferença igual às {fmt(Q)} ações do aumento deliberado em {d0} (17.2). "
                   f"A linha de {fim_mes(am)} ainda tem {fmt(q)}. Quantidade certa: {como}. Variação {dep / r1['me_documental'] - 1:+.4%}.")
            props[fin].append({"company_id": co, "ano_mes": am, "antes": repr(r1["me_documental"]), "depois": repr(dep), "documento": doc,
                               "sha256": shas[de["zip"]], "motivo": mot, "camada": CAMADA})
        linhas.append(caso)
E, L = pl.DataFrame(eventos, infer_schema_length=None), pl.DataFrame(linhas, infer_schema_length=None)
E.write_csv(saida / "e6_2_eventos.csv"); L.write_csv(saida / "e6_2_linhas.csv")
pl.DataFrame(props["mensal"]).write_csv(saida / "e6_2_erro_provado.csv"); pl.DataFrame(props["dezembro_formacao"]).write_csv(saida / "e6_2_erro_provado_dezembro.csv")
print(E.group_by("resultado").len().rows()); print(E.filter(c("resultado") == "sem_prova")["motivo"].str.slice(0, 40).value_counts().sort("count", descending=True).rows())
if L.height:
    print(L.group_by("situacao").len().rows())
print("propostas:", len(props["mensal"]), len(props["dezembro_formacao"]))
