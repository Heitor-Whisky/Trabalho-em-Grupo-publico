"""E9a: as células de receita trimestral negativa da rodada5 (lista do M1c), com o documento posterior e a entrada no TTM.

Documento posterior: o trimestre isolado do mesmo período na coluna do exercício anterior (PENÚLTIMO) do ITR do ano seguinte; no 4º trimestre,
a DFP do ano seguinte (anual anterior) menos os nove meses do ITR 3T do ano seguinte. Confirma quando difere até 5% do maior valor absoluto.
Os dados abertos guardam só a última versão de cada documento. TTM: as células revenue_ttm do painel largo da mesma visão nas quatro datas cuja
janela contém o trimestre, comparadas à soma dos quatro revenue_quarter do painel.
Uso: python e9a_receita_negativa.py <m1c_csv> <trilha_rodada5> <saida>
"""
import sys
from pathlib import Path
import polars as pl
sys.path.insert(0, str(Path(__file__).resolve().parent))
from zips_cvm import ler  # noqa: E402

m1c, trilha, saida = Path(sys.argv[1]), Path(sys.argv[2]), Path(sys.argv[3])
c = pl.col
t = pl.read_csv(m1c, infer_schema_length=0).filter(c("variable") == "revenue_quarter").with_columns(c("value").cast(pl.Float64))
t = t.with_columns(c("company_id").str.slice(7).cast(pl.Int64).alias("cd"), c("reference_date").str.slice(0, 4).cast(pl.Int64).alias("ano"),
                   c("reference_date").str.slice(5, 2).cast(pl.Int64).alias("mes"))
cds = set(t["cd"].to_list())
FIM = {3: "03-31", 6: "06-30", 9: "09-30", 12: "12-31"}
INI = {3: "01-01", 6: "04-01", 9: "07-01", 12: "10-01"}
cache = {}


def doc(tipo, ano):
    if (tipo, ano) not in cache:
        partes = [ler(tipo, ano, "DRE", cds, b) for b in ("con", "ind")]
        d = pl.concat([p for p in partes if p.height], how="diagonal_relaxed") if any(p.height for p in partes) else pl.DataFrame()
        if d.height:
            d = d.filter((c("CD_CONTA") == "3.01") & c("ORDEM_EXERC").str.contains("PEN"))
            d = d.with_columns(c("VERSAO").cast(pl.Int64)).sort("VERSAO").group_by(["CD_CVM", "DT_REFER", "base", "DT_INI_EXERC", "DT_FIM_EXERC"]).last()
            d = d.with_columns(c("CD_CVM").cast(pl.Int64))
        cache[(tipo, ano)] = d
    return cache[(tipo, ano)]


def pega(tipo, ano, cd, refer, ini, fim):
    d = doc(tipo, ano)
    if not d.height:
        return None
    x = d.filter((c("CD_CVM") == cd) & (c("DT_REFER") == refer) & (c("DT_INI_EXERC") == ini) & (c("DT_FIM_EXERC") == fim))
    for b in ("con", "ind"):
        y = x.filter(c("base") == b)
        if y.height:
            r = y.row(0, named=True)
            return r["valor"], b, f"{tipo.upper()} {refer} v{r['VERSAO']} ({r['zip']}, sha {r['zip_sha256'][:12]})"
    return None


def posterior(cd, ano, mes):
    a1 = ano + 1
    if mes < 12:
        r = pega("itr", a1, cd, f"{a1}-{FIM[mes]}", f"{ano}-{INI[mes]}", f"{ano}-{FIM[mes]}")
        return (r[0], r[1], r[2]) if r else (None, None, None)
    a = pega("dfp", a1, cd, f"{a1}-12-31", f"{ano}-01-01", f"{ano}-12-31")
    n = pega("itr", a1, cd, f"{a1}-09-30", f"{ano}-01-01", f"{ano}-09-30")
    if a and n and a[1] == n[1]:
        return a[0] - n[0], a[1], f"{a[2]} menos {n[2]}"
    return None, None, None


wide = {}
for v in ("pit", "restated"):
    w = pl.read_parquet(trilha / v / "reintegrado" / "analytical_wide.parquet", columns=["company_id", "reference_date", "revenue_quarter", "revenue_ttm"])
    wide[v] = w.with_columns(c("reference_date").cast(pl.Utf8).str.slice(0, 10)).filter(c("company_id").is_in(t["company_id"].unique().to_list()))


def mais(data, meses):
    a, m = int(data[:4]), int(data[5:7]) + meses
    a, m = a + (m - 1) // 12, (m - 1) % 12 + 1
    return f"{a}-{FIM[m]}" if m in FIM else None


linhas = []
for r in t.iter_rows(named=True):
    val, base, fonte = posterior(r["cd"], r["ano"], r["mes"])
    if val is None:
        conf = "sem_documento_posterior"
    else:
        den = max(abs(val), abs(r["value"]))
        conf = "confirma" if den == 0 or abs(val - r["value"]) <= 0.05 * den else ("confirma_sinal_negativo" if val < 0 else "desmente")
    w = wide[r["visao"]].filter(c("company_id") == r["company_id"])
    ttm = []
    for k in (0, 3, 6, 9):
        d = mais(r["reference_date"], k)
        x = w.filter(c("reference_date") == d)
        if not x.height or x["revenue_ttm"][0] is None:
            continue
        q = [w.filter(c("reference_date") == mais(d, -j))["revenue_quarter"] for j in (0, 3, 6, 9)]
        soma = sum(s[0] for s in q if s.len() and s[0] is not None) if all(s.len() and s[0] is not None for s in q) else None
        rota = "soma" if soma is not None and abs(soma - x["revenue_ttm"][0]) <= 0.005 * max(1.0, abs(soma)) else "outra_rota"
        ttm.append(f"{d}:{rota}")
    linhas.append({"visao": r["visao"], "company_id": r["company_id"], "reference_date": r["reference_date"], "value": r["value"], "formula": r["formula"],
                   "status": r["status"], "observation_document": r["observation_document"], "component_documents": r["component_documents"],
                   "posterior_valor": val, "posterior_base": base, "posterior_documento": fonte, "posterior": conf,
                   "ttm_no_painel": " ".join(ttm), "n_ttm": len(ttm), "n_ttm_soma": sum(1 for x in ttm if x.endswith(":soma")),
                   "ttm_em_conflito_que_contem": r["ttm_em_conflito_que_contem"]})
o = pl.DataFrame(linhas)
o.write_csv(saida / "e9a_receita_negativa.csv")
print(o.group_by("visao", "posterior").len().sort("visao", "posterior"))
print(o.group_by("visao").agg((c("n_ttm") > 0).sum().alias("em_algum_ttm"), (c("n_ttm_soma") > 0).sum().alias("em_ttm_pela_soma")))
print(o.filter(c("company_id") == "BR_CVM_025704").rows())

# fórmula da round7 (a rota do trimestre) e o veredito do desempate da PR 91 nas TTM em conflito ligadas (visão reapresentada)
r7 = pl.read_csv(m1c, infer_schema_length=0).filter(c("variable") == "round7__revenue_quarter").select("visao", "company_id", "reference_date", c("formula").alias("formula_round7"))
m1b = pl.read_csv(m1c.parent / "m1b_desempate_celulas.csv", infer_schema_length=0).filter(c("variable") == "revenue_ttm")
vered = []
for r in o.iter_rows(named=True):
    v = []
    for x in (r["ttm_em_conflito_que_contem"] or "").split():
        d = x.split(":")[0][:10] if ":" in x else x[:10]
        y = m1b.filter((c("visao") == r["visao"]) & (c("company_id") == r["company_id"]) & (c("reference_date").str.slice(0, 10) == d))
        v.append(f"{d}:{y['veredito'][0] if y.height else '?'}")
    vered.append(" ".join(v))
o = o.join(r7, on=["visao", "company_id", "reference_date"], how="left").with_columns(pl.Series("veredito_pr91_nas_ttm_em_conflito", vered))
o.write_csv(saida / "e9a_receita_negativa.csv")
print(o.group_by("visao", "formula_round7", "posterior").len().sort("visao", "formula_round7", "posterior").rows())
print(o.filter(c("ttm_em_conflito_que_contem") != "").select("visao", "company_id", "reference_date", "ttm_em_conflito_que_contem", "veredito_pr91_nas_ttm_em_conflito").rows())
