"""E6, item 1: as 32 linhas multiclasse da Q2 (caso inverso, provadas pela ata, sem valor por terem mais de uma classe).

A classe das ações emitidas vem do quadro 17.2 do FRE (dados abertos, capital_social_aumento): a linha do aumento com a mesma data de deliberação
e o mesmo total de ações. depois = valor da linha + soma, classe a classe, das emitidas × preço da classe na linha; o preço de uma
classe sem p_<classe> é o que a linha usou (me menos as outras classes, dividido pela quantidade dela). Classe não dita no FRE, ou PN emitida em
linha com PNA/PNB separadas, fica NA com causa. Data da prova: a do último documento citado (ata e FRE).
Uso: python -I e6_1_multiclasse.py <linhas_lotetodos.csv> <pasta_q2_baixados> <pasta_fre> <pasta_ipe> <v15_3.parquet> <v2_24.parquet> <saida>"""
import csv, hashlib, io, sys, zipfile
from pathlib import Path
import polars as pl
c = pl.col
lin_p, baix, fre, ipe, p153, p224, saida = (Path(x) for x in sys.argv[1:8])
L = pl.read_csv(lin_p, infer_schema_length=0).filter(c("situacao") == "provada_mais_de_uma_classe")
cias = set(L["company_id"].to_list())
cds = {int(x[7:]) for x in cias}
# FRE 17.2 (aumentos), todas as versões que ficaram nos dados abertos
aum, shas = [], {}
for z in sorted(fre.glob("fre_cia_aberta_20??.zip")):
    shas[z.name] = hashlib.sha256(z.read_bytes()).hexdigest()
    with zipfile.ZipFile(z) as zz:
        rd = lambda n: pl.read_csv(io.BytesIO(zz.read(n)), separator=";", encoding="latin1", infer_schema_length=0, quote_char=None, truncate_ragged_lines=True)
        idx = rd(z.stem + ".csv").select("CNPJ_CIA", "CD_CVM", "ID_DOC", "DT_RECEB", "VERSAO", "DT_REFER")
        n17 = z.stem.replace("fre_cia_aberta", "fre_cia_aberta_capital_social_aumento") + ".csv"
        if n17 not in zz.namelist():  # o FRE dos dados abertos não traz o 17.2 desde 2024
            continue
        a = rd(n17)
    a = a.join(idx, left_on=["CNPJ_Companhia", "ID_Documento"], right_on=["CNPJ_CIA", "ID_DOC"], how="inner").filter(c("CD_CVM").cast(pl.Int64).is_in(list(cds)))
    aum.append(a.with_columns(pl.lit(z.name).alias("zip")))
aum = pl.concat(aum, how="diagonal_relaxed").with_columns(c("CD_CVM").cast(pl.Int64).map_elements(lambda v: f"BR_CVM_{v:06d}", return_dtype=pl.String).alias("company_id"))
# índice do IPE: data de entrega por protocolo
entrega = {}
for z in sorted(ipe.glob("ipe_cia_aberta_20??.zip")):
    with zipfile.ZipFile(z) as zz:
        for r in csv.DictReader(io.TextIOWrapper(zz.open(zz.namelist()[0]), encoding="latin-1"), delimiter=";"):
            if r["Codigo_CVM"].lstrip("0") and int(r["Codigo_CVM"]) in cds:
                import re
                m = re.search(r"numProtocolo=(\d+)", r["Link_Download"])
                if m:
                    entrega[m.group(1)] = r["Data_Entrega"]
# sha da ata baixada na Q2
sha_ata = {}
for f in baix.glob("baixados_ipe_inv_l*/*"):
    if f.suffix in (".pdf", ".bin", ".doc") and f.stem.isdigit():
        sha_ata.setdefault(f.stem, (hashlib.sha256(f.read_bytes()).hexdigest(), str(f).replace("\\", "/")))
T = {"v15_3": pl.read_parquet(p153), "v2_24_bruta": pl.read_parquet(p224)}
CL = ["ON", "PN"]


def preco(r, cl):
    if r.get(f"p_{cl}") is not None:
        return r[f"p_{cl}"]
    q = r.get(f"q_{cl}") or 0
    if q == 0:
        return None
    outras = sum((r.get(f"q_{k}") or 0) * (r.get(f"p_{k}") or 0) for k in CL if k != cl)
    return (r["me_documental"] - outras) / q if r["me_documental"] is not None else None


out = []
for r in L.iter_rows(named=True):
    em = int(r["emitidas"])
    f = aum.filter((c("company_id") == r["company_id"]) & (c("Data_Deliberacao") == r["deliberacao"]) & (c("Quantidade_Total_Acoes").cast(pl.Float64) == em))
    if not f.height:
        f = aum.filter((c("company_id") == r["company_id"]) & (c("Quantidade_Total_Acoes").cast(pl.Float64) == em))
    f = f.sort(["DT_RECEB"])
    prot = r["protocolo"]
    sha_a, arq_a = sha_ata.get(prot, (None, None))
    base = {k: r[k] for k in ("company_id", "ano_mes", "finalidade", "deliberacao", "ato", "protocolo", "emitidas")} | {"ata_entrega": entrega.get(prot), "ata_sha256": sha_a, "ata_arquivo": arq_a}
    if not f.height:
        for tab in T:
            out.append(base | {"tabela": tab, "causa": "classe_nao_dita: nenhum quadro 17.2 com o mesmo total de ações"})
        continue
    fr = f.row(0, named=True)  # o primeiro FRE entregue que traz o aumento
    e_on, e_pn = float(fr["Quantidade_Acoes_Ordinarias"] or 0), float(fr["Quantidade_Acoes_Preferenciais"] or 0)
    fre_doc = f"FRE ref {fr['DT_REFER'][:4]} v{fr['VERSAO']} (ID_DOC {fr['ID_Documento']}, entregue em {fr['DT_RECEB'][:10]}), quadro 17.2: aumento deliberado em {fr['Data_Deliberacao']}, {int(e_on)} ON e {int(e_pn)} PN"
    base |= {"emitidas_on": e_on, "emitidas_pn": e_pn, "fre_documento": fre_doc, "fre_zip": fr["zip"], "fre_zip_sha256": shas[fr["zip"]], "fre_entrega": fr["DT_RECEB"][:10]}
    for tab, d in T.items():
        x = d.filter((c("company_id") == r["company_id"]) & (c("ano_mes") == r["ano_mes"]) & (c("finalidade") == r["finalidade"]))
        if not x.height:
            out.append(base | {"tabela": tab, "causa": "sem_linha_na_tabela"}); continue
        t = x.row(0, named=True)
        q_on, q_pn = t["q_ON"] or 0, t["q_PN_total"] or 0
        varias_pn = any((t.get(k) or 0) > 0 for k in ("q_PNA", "q_PNB", "q_PNC", "q_PND"))
        # preço de cada classe na linha: p_<classe>; sem ele, o implícito só quando a linha tem ON e uma PN
        p_on = t.get("p_ON") if t.get("p_ON") is not None else (preco(t, "ON") if q_on and not varias_pn else None)
        p_pn = t.get("p_PN") if t.get("p_PN") is not None else (preco(t, "PN") if (t["q_PN"] or 0) and not varias_pn else None)
        info = {"tabela": tab, "q_on": q_on, "q_pn": q_pn, "p_on": p_on, "p_pn": p_pn, "antes": t["me_documental"]}
        if abs(q_on + q_pn - float(r["q"])) > 0.5:
            out.append(base | info | {"causa": "quantidade_da_linha_difere_da_q2"}); continue
        if e_on + e_pn != em:
            out.append(base | info | {"causa": "classe_nao_dita: ON+PN do 17.2 difere do total"}); continue
        if e_pn and varias_pn:
            out.append(base | info | {"causa": "classe_nao_dita: PN emitida e a linha separa PNA/PNB"}); continue
        if t["me_documental"] is None or (e_on and p_on is None) or (e_pn and p_pn is None):
            out.append(base | info | {"causa": "classe_sem_preco_na_linha"}); continue
        depois = t["me_documental"] + e_on * (p_on or 0) + e_pn * (p_pn or 0)
        out.append(base | info | {"depois": round(depois, 2), "variacao": depois / t["me_documental"] - 1 if t["me_documental"] else None, "causa": ""})
o = pl.DataFrame(out, infer_schema_length=None)
o.write_csv(saida / "e6_1_multiclasse.csv")
print(o.group_by("tabela", "causa").len().sort("tabela", "causa").rows())
for r in o.select("company_id", "ano_mes", "finalidade", "tabela", "emitidas_on", "emitidas_pn", "q_on", "q_pn", "antes", "depois", "variacao", "causa").rows():
    print(r)
# Propostas: só onde as duas tabelas dão o mesmo antes e o mesmo depois (como na Q2); o resto fica listado com a causa.
fmt = lambda n: f"{int(n):,}".replace(",", ".")
props = {"mensal": [], "dezembro_formacao": []}
ok = o.filter(c("causa") == "")
for (cid, am, fin), g in ok.group_by("company_id", "ano_mes", "finalidade", maintain_order=True):
    if g.height != 2 or abs(g["antes"][0] / g["antes"][1] - 1) > 1e-6 or abs(g["depois"][0] / g["depois"][1] - 1) > 1e-6:
        continue
    r = g.filter(c("tabela") == "v2_24_bruta").row(0, named=True)
    mot = (f"quantidade_sem_aumento_ja_homologado (conferência E6, item 1, regra A do pesquisador de 11/12/2026, data do ato): a ata (IPE {r['protocolo']}) "
           f"homologa em {r['ato']} o aumento deliberado em {r['deliberacao']}, com {fmt(r['emitidas'])} ações (conferência Q2); a classe vem do {r['fre_documento']}. "
           f"A linha ainda tem {fmt(r['q_on'])} ON e {fmt(r['q_pn'])} PN. Depois = valor da linha + {fmt(r['emitidas_on'])} ON a {r['p_on'] or 0:.6g} + "
           f"{fmt(r['emitidas_pn'])} PN a {r['p_pn'] or 0:.6g}, preços de cada classe na linha. Variação {r['variacao']:+.4%}.")
    props[fin].append({"company_id": cid, "ano_mes": am, "antes": repr(r["antes"]), "depois": repr(r["depois"]),
                       "documento": f"IPE {r['protocolo']} (RAD, ata do ato, entregue em {r['ata_entrega']}), {r['ata_arquivo']}; {r['fre_documento']}, dados abertos da CVM, {r['fre_zip']} (sha256 {r['fre_zip_sha256']})",
                       "sha256": r["ata_sha256"], "motivo": mot, "camada": "conferencia_e6_20261213"})
pl.DataFrame(props["mensal"]).write_csv(saida / "e6_1_erro_provado.csv")
pl.DataFrame(props["dezembro_formacao"]).write_csv(saida / "e6_1_erro_provado_dezembro.csv")
print("propostas:", len(props["mensal"]), len(props["dezembro_formacao"]))
