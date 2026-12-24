"""Prova, documento a documento, das linhas que o controle da tesouraria em escala trocada para na FF3 2.25 (rodada d91bc286).

Uso: python -I gerar.py <tabela da base inteira.parquet> <tesouraria_escala_suspeita.csv> <pasta com os pacotes do RAD> <pasta com itr_AAAA.zip e dfp_AAAA.zip>
Lê o quadro da composição do capital do próprio documento (pacote do RAD, sem executar nada) e a conta "Ações em Tesouraria" do balanço (dados abertos
da CVM). O custo por ação (conta / quantidade) mostra a grandeza: com mil vezes menos ações, ele passaria do maior preço que a ação já teve na tabela.
Grava provas.csv e tesouraria_conferida.json, as entradas para versionado/live/capitalizacao/conferidos.json."""
import csv
import hashlib
import io
import json
import re
import sys
import zipfile
from pathlib import Path

import polars as pl

AQUI = Path(__file__).resolve().parent
TABELA, SUSPEITAS, RAD, ABERTOS = map(Path, sys.argv[1:5])
CURADAS = AQUI.parents[1] / "insumos/ff3/quantidades_curadas_2_25.csv"
# O desdobramento entre a posição do documento e a linha: Contax em 18/01/2010 e Ultrapar em 18/04/2019 (a DFP de 2019 já traz 26.780.298).
DESDOBRADAS = {"2284": (4, "18/01/2010"), "3051": (4, "18/01/2010"), "3525": (4, "18/01/2010"), "3714": (4, "18/01/2010"), "4056": (4, "18/01/2010"),
               "83756": (2, "18/04/2019")}
BALANCO_MAIS_PERTO = {"462773": "2015-03-31", "486359": "2015-12-31"}  # a Oi: o IPE não tem balanço
num = lambda v: float(str(v).strip().replace(".", "").replace(",", ".")) if "," in str(v) else float(v)
br = lambda v, d=0: f"{v:,.{d}f}".replace(",", "@").replace(".", ",").replace("@", ".")


def do_pacote(doc):
    """(sha256 do formulário, {ON, PN} em tesouraria, custo do FRE)"""
    z = zipfile.ZipFile(RAD / f"{doc}.zip")
    nome = next(n for n in z.namelist() if n.endswith((".itr", ".dfp", ".fre")) or re.search(r"(ITR|DFP)[\d-]+v\d+\.xml$", n))
    b = z.read(nome)
    sha = hashlib.sha256(b).hexdigest()
    if nome.endswith(".xml"):
        s = b.decode("utf8", "replace")
        k = 1000 if re.search(r"<EscalaQtdAcoes>2<", s) else 1
        t = re.search(r"<Tesouraria>(.*?)</Tesouraria>", s, re.S).group(1)
        v = [num(x) * k for x in re.findall(r">([\d.,]+)<", t)]
        return sha, {"ON": v[0], "PN": v[1]}, None
    y = zipfile.ZipFile(io.BytesIO(b))
    ler = lambda p: y.read(next(n for n in y.namelist() if n.startswith(p))).decode("utf8", "replace")
    if nome.endswith(".fre"):
        s = ler("ValorMobiliarioMantidoTesourariaNegocios")
        esp = re.findall(r"<CodEspecieAcao>(\d)<.*?<QuantidadeValorMantido>([\d.]+)<.*?<ValorPrecoMedioMantido>([\d.]+)<", s, re.S)
        q, custo = {"ON": 0.0, "PN": 0.0}, None
        for e, n, p in esp:
            q[{"1": "ON", "2": "PN"}[e]] += float(n)
            custo = float(p)
        return sha, q, custo
    s, d = ler("ComposicaoCapital"), ler("Documento")
    k = 1000 if re.search(r"<CodigoEscalaQuantidade>2<", d) else 1
    q = {c: float(re.search(rf"<QuantidadeAcao{e}Tesouraria>([\d.]+)<", s).group(1)) * k for c, e in (("ON", "Ordinaria"), ("PN", "Preferencial"))}
    return sha, q, None


def contas(cias):
    r = {}
    for z in sorted(ABERTOS.glob("*.zip")):
        f = zipfile.ZipFile(z)
        for n in f.namelist():
            if "BPP_" not in n:
                continue
            d = pl.read_csv(f.read(n), separator=";", encoding="latin1", infer_schema_length=0, quote_char=None)
            d = d.filter(pl.col("CD_CVM").str.zfill(6).is_in(cias) & (pl.col("DS_CONTA").str.to_lowercase() == "ações em tesouraria"))
            for x in d.iter_rows(named=True):
                v = abs(float(x["VL_CONTA"])) * (1000 if x["ESCALA_MOEDA"].startswith("MIL") else 1)
                k = (x["CD_CVM"].zfill(6), x["DT_FIM_EXERC"])
                r[k] = max(r.get(k, 0), v)
    return r


tab = pl.read_parquet(TABELA)
sus = pl.read_csv(SUSPEITAS, infer_schema_length=0)
cur = {(x["doc_id"], x["especie"]): x for x in csv.DictReader(open(CURADAS, encoding="utf-8-sig"))}
valor = contas(sorted({c[-6:] for c in sus["company_id"]}))
provas, entradas, ruins = [], [], []
for (cia, doc), g in sus.sort("company_id", "documento", "ano_mes").group_by("company_id", "documento", maintain_order=True):
    cod, classe = cia[-6:], g["classe"][0]
    linha = tab.filter((pl.col("company_id") == cia) & (pl.col("ano_mes") == g["ano_mes"][0]) & (pl.col("finalidade") == "mensal")).row(0, named=True)
    t = {c: linha[f"tes_{c}"] or 0.0 for c in ("ON", "PN")}
    ref = str(linha[f"tes_ref_{classe}"])[:10]
    pmax = max(tab.filter(pl.col("company_id") == cia).select(pl.max_horizontal(pl.col("p_ON").max(), pl.col("p_PN").max(), pl.col("preco_mais_liquida").max())).item(), 0)
    chave = (doc, classe)
    custo_fre = None
    if chave in cur:
        x = cur[chave]
        sha, q, fonte = x["sha256"], {c: num(cur[(chave[0], c)]["tesouraria"]) for c in ("ON", "PN") if (chave[0], c) in cur}, "IPE " + chave[0]
    else:
        sha, q, custo_fre = do_pacote(doc)
        fonte = "o próprio documento"
        if doc in DESDOBRADAS:
            f, dia = DESDOBRADAS[doc]
            q, custo_fre, fonte = {c: v * f for c, v in q.items()}, custo_fre and custo_fre / f, f"o próprio documento, vezes {f} do desdobramento de {dia},"
    balanco = BALANCO_MAIS_PERTO.get(doc, ref)
    v = valor.get((cod, balanco))
    custo = custo_fre if custo_fre else (v / (t["ON"] + t["PN"]) if v else None)
    ok = abs(q[classe] / t[classe] - 1) < 1e-3 and (custo is None or custo * 1000 > 3 * pmax)
    provas.append({"company_id": cia, "documento": doc, "classe": classe, "de": g["ano_mes"][0], "ate": g["ano_mes"][-1], "linhas": g.height, "referencia": ref,
                   "tesouraria_tabela": t[classe], "tesouraria_documento": q[classe], "fonte": fonte, "conta_do_balanco": v, "custo_por_acao": custo and round(custo, 2),
                   "maior_preco_na_tabela": round(pmax, 2), "sha256": sha, "certa": ok})
    if not ok or custo is None:
        ruins.append(provas[-1])
        continue
    origem = "preço médio do quadro da tesouraria do FRE" if custo_fre else f"conta Ações em Tesouraria do balanço de {balanco}, R$ {br(v)}, dividida pela quantidade das duas classes"
    entradas.append({"company_id": cia, "documento": doc, "motivo": (
        f"tesouraria conferida (leitura no RAD, 24/12/2026): a quantidade está certa como está; classe {classe}, {br(t[classe])} ações, posição de {ref}, e {fonte} "
        f"traz {br(q[classe])}; custo de R$ {br(custo, 2)} por ação ({origem}); com mil vezes menos ações seriam R$ {br(custo * 1000)}, e o maior preço da "
        f"companhia na tabela é R$ {br(pmax, 2)}. sha256: {sha}")})
pl.DataFrame(provas, infer_schema_length=None).write_csv(AQUI / "provas.csv")
(AQUI / "tesouraria_conferida.json").write_text(json.dumps(entradas, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
print(len(provas), "documentos,", sum(p["linhas"] for p in provas), "linhas;", len(entradas), "conferidos")
for r in ruins:
    print("A LER", r)
