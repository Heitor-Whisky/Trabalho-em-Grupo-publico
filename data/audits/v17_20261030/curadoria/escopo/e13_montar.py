"""Monta as saídas da curadoria de escopo: decisoes.csv, candidatos_zero.csv, linhas_recuperadas.csv, entradas_politica_v17.json, regras_zero_v17.json.
Só lê e grava nesta pasta. Cada prova de PDF é conferida por expressão regular no texto extraído: se o trecho não estiver lá, o script para."""
from comum import *
sys.path.insert(0, str(ROOT))
import re
from marketdata.services.accounting_controls import zero_window_rule

REVIEW = "2026-10-30"
BASE_DF = pl.read_parquet(BASE).with_columns(pl.col("formation_date").cast(pl.String).str.slice(0, 10).alias("f"))
AUD = pl.read_parquet(ROOT / "data/exports/mestrado_didatico_v16_2_20261030/observacoes_auditadas.parquet")
DOCS = documents()
D = {r["document_id"]: r for r in DOCS.to_dicts()}
SHA = {}
for p in (OUT / "fontes").glob("*/fontes.json"):
    for e in json.loads(p.read_text("utf8")):
        SHA[e["documento"]] = e["sha256"]
FEITOS = []
for p in OUT.glob("simfinal_*.json"):
    FEITOS += json.loads(p.read_text("utf8"))
EF = pl.DataFrame(FEITOS, infer_schema_length=None)


def ev(path, regex):
    """Página e trecho conferidos no texto extraído do PDF; falha se a prova não estiver lá."""
    t = (OUT / "fontes" / f"{path}.txt").read_text("utf8", errors="replace")
    m = re.search(regex, t, re.I | re.S)
    if not m:
        raise ValueError(f"prova não encontrada: {path} {regex}")
    page = t.count("\f", 0, m.start()) + 1
    quote = re.sub(r"\s+", " ", m.group(0))[:150]
    return f"{path}.pdf p.{page}: «{quote}»"


def released_counts(docs):
    parts = []
    for path in sorted(ROOT.glob("data/research/round*/**/accounting_released/*.parquet")):
        lf = pl.scan_parquet(path)
        if "canonical_id" not in lf.collect_schema().names():
            continue
        parts.append(lf.filter(pl.col("document_id").cast(pl.String).is_in(docs)).select(
            "canonical_id", pl.col("document_id").cast(pl.String), "statement_type", "consolidated", pl.col("start_date").cast(pl.String).str.slice(0, 10),
            pl.col("end_date").cast(pl.String).str.slice(0, 10), "exercise_order").collect())
    return pl.concat(parts, how="vertical_relaxed").unique("canonical_id")


BASIS_ULT = ("Janela ÚLTIMO de documento só individual: o consolidado não existia no período ({det}). Não há modelo zerado a anular nem comparativo a substituir; a linha individual do "
             "próprio documento entra como operando de observação consolidada posterior, com a marca scope_operand_individual_equivalent, só nesta janela e só a partir da data de "
             "disponibilidade da prova. Registro em operand_level_individual_equivalent com evidence_category=documented_consolidated_absence.")
BASIS_PEN = ("Comparativo consolidado não apresentado (zerado ou ausente) e individual equivalente pelo critério da v16.2: nenhum documento do ano comparativo publicou consolidado nos "
             "fluxos ({det}).")
FLUXOS = ["DRE", "DFC_MI", "DFC_MD", "DVA", "DRA"]

ULT = [  # caso, doc, disponibilidade, detalhe, provas, confiança, alerta
    ("1", "72701", "2018-07-27", "Administradora de Bens Altona constituída em 28/11/2017, registro efetivo em 22/06/2018; primeiro consolidado no ITR 2T18, com comparativo consolidado 6M17 igual ao individual",
     [("altona/76532", r"foi constituída a Sociedade Anônima\s+Subsidiaria Integral"), ("altona/76532", r"registro efetivo na Junta Comercial")], "alta", "controlada integral sem operação até 06/2018"),
    ("1", "81207", "2019-08-14", "Mills passou a deter pela primeira vez participação na Solaris; controle desde 10/05/2019; primeiro consolidado no ITR 2T19, com comparativo consolidado 6M18 igual ao individual",
     [("mills/86506", r"passou a deter pela primeira vez participação societária"), ("mills/86506", r"A partir de 10 de maio de 2019")], "alta", "Solaris consolidada desde 10/05/2019"),
    ("1", "113253", "2022-08-15", "única controlada, o FIAGRO SUNO Agro, criada em 20/04/2022; primeiro consolidado no ITR 2T22, com comparativo consolidado 6M21 igual ao individual",
     [("boa_safra/120013_anexo1", r"em 20 de abril de 2022, a criação/registro do Fundo")], "alta", "controlada nova em 2022"),
    ("1", "111851", "2022-08-11", "controladas criadas no 2T22, sem movimentação; o ITR 2T22 declara que o comparativo consolidado é a movimentação de 2021 da própria controladora",
     [("tres_tentos/119529", r"Durante o segundo trimestre de 2022 foram criadas empresas controladas"), ("tres_tentos/119529", r"apresentamos nos quadros do formulário de ITR, a movimentação")], "alta", None),
    ("1", "124536", "2023-11-09", "única controlada, SABESP Olímpia S/A, constituída em 11/08/2023 (política v16.2, entrada 132163) e consolidada a partir do ITR 3T23; demais SPEs são controladas em conjunto",
     [("sabesp/132163", r"a Companhia realizou a consolidação da\s+SABESP Olímpia")], "alta", "nova controlada (Olímpia) desde 11/08/2023"),
    ("1", "34321", "2014-10-30", "Netpoints (21,25%) sem controle; consolidação só pelos fundos exclusivos desde 07/2014; comparativos consolidados do 3T14 e da DFP 2014 iguais ao individual",
     [("smiles/40011", r"não caracterizou\s+aquisição de controle"), ("smiles/41885", r"passou a incluir\s+os ativos dos fundos")], "alta", "fundos exclusivos consolidados desde 07/2014; identidade de emissor da v11.3 não muda"),
    ("1", "102758", "2021-11-08", "primeira aquisição, CDSG, em 30/07/2021 (política v16.2, entrada 109529); DFP 2020 só individual em todas as versões. Versão 2 porque é a mais recente no corte do 3T21",
     [("petz/109529", r"Cansei de Ser Gato Serviços")], "alta", "aquisições a partir de 07/2021"),
    ("1", "24826", "2013-08-23", "Visiona (49%) pré-operacional em 2012, não consolidada; Telebrás Copa constituída em 07/02/2013, sem movimento; comparativo consolidado 6M12 igual ao individual. Havia investida, sem efeito",
     [("telebras/31103", r"não efetuou a consolidação de sua controlada em conjunto"), ("telebras/27702", r"nem foram elaboradas ainda as demonstrações consolidadas")], "media", "Telebras alterna escopo: a DFP 2013 volta a só individual"),
    ("1", "15591", "2012-08-13", "em 31/12/2011 a companhia não tinha quaisquer investimentos; cisão da MPX em 05/2012",
     [("ccx/20390", r"não tinha quaisquer investimentos")], "alta", "perímetro novo após a cisão; FCO 9M12 de +475 mi com linhas atípicas (6.01.02.01 e 6.01.02.11); a linha não volta ao ampliado (receita zero)"),
    ("1", "65995", "2017-05-25", "única controlada, Agile, inativa e imaterial: a própria nota diz que individual e consolidado se equivalem; consolidação desde 11/05/2017 (Auto Ricci). Versão 2 porque é a mais recente no corte do 2T17",
     [("locamerica/65995", r"individuais e consolidadas se equivalem"), ("locamerica/67276", r"iniciou a apresentação das demonstrações financeiras consolidadas")], "alta", "aquisição da Auto Ricci em 11/05/2017"),
]
PEN = [  # caso, doc, detalhe, provas, confiança, alerta
    ("1", "73882", "ITR 1T17 (64636) só individual. A v1 fixada não traz o comparativo consolidado; na v2 (77086) ele é zerado. Entrada na versão fixada: recupera FCO e crescimento do 1T18 e dispensa janela ÚLTIMO em 64636",
     [("locamerica/64636", r"individuais e consolidadas se equivalem")], "alta", "aquisição de 2018"),
    ("2", "17279", "ITR 1T11 (7583) só individual; o próprio documento diz que em 31/03/2011 não existia consolidado e que as colunas consolidadas estão zeradas", [("raia/17279", r"não existia consolidado")], "alta", "RAIA"),
    ("2", "20228", "ITR 2T11 (10708) só individual; mesma nota", [("raia/20228", r"não existia consolidado")], "alta", "RAIA"),
    ("2", "22453", "ITR 3T11 (12471) só individual; mesma nota", [("raia/22453", r"não existia consolidado")], "alta", "RAIA"),
    ("3", "113222", "DFP 2020 (100167) só individual; a DFP 2021 é a primeira consolidada, 'portanto, não há saldos comparativos'",
     [("mater_dei/113222", r"primeira demonstração financeira consolidada"), ("mater_dei/109621", r"Em 2020 a entidade não possuía controle")], "alta", "MATER"),
    ("3", "114849", "ITR 1T21 (104136) só individual; primeira investida (SPE) adquirida em 08/09/2021", [("mater_dei/109621", r"Em 08 de setembro de 2021, a Companhia adquiriu")], "alta", "MATER"),
    ("3", "119460", "ITR 2T21 (107705) só individual; primeira investida (SPE) adquirida em 08/09/2021", [("mater_dei/109621", r"Em 08 de setembro de 2021, a Companhia adquiriu")], "alta", "MATER"),
    ("4", "114649", "ITR 1T21 (103718) só individual; aquisições da RCB em 21/08/2021 e da Bauko em 03/11/2021; comparativo consolidado 6M21 do ITR 2T22 igual ao individual",
     [("armac/114649", r"aquisições da RCB e Bauko ocorreram em 21 de agosto de 2021")], "alta", "aquisições RCB (08/2021) e Bauko (11/2021)"),
    ("4", "27002", "ITR 1T12 (17525) só individual; sem investimentos antes da cisão de 05/2012", [("ccx/20390", r"não tinha quaisquer investimentos")], "alta", "perímetro novo após a cisão"),
    ("4", "73840", "ITR 1T17 (69098) só individual; Smiles S.A. incorporada em 01/07/2017, antes disso a companhia era a Webjet Participações, sem controladas; comparativo consolidado 6M17 do ITR 2T18 igual ao individual",
     [("smiles_fidelidade/73840", r"reorganização societária realizada em 1º de julho de 2017")], "media", "negócio Smiles só desde 07/2017: FCO TTM do 1T18 mistura perímetros"),
    ("6", "63891", "DFP 2015 (54529) só individual; primeiras demonstrações consolidadas em 31/12/2016 (Indupa). Versão fixada da entrada 64774",
     [("versoes/63891", r"pela primeira vez em 31 de\s+dezembro de 2016, demonstrações financeiras consolidadas")], "alta", "aquisição da Indupa em 2016"),
    ("6", "32655", "ITR 3T12 (22403) só individual; única controlada constituída em 08/10/2012. Versão fixada da entrada 38137", [("versoes/32655", r"foi constituída em 08 de outubro de 2012")], "alta", None),
]
ALERTA = {"RAIA": "Associação com a Raia S.A. em 10/11/2011: o comparativo 2011 é só a antiga Drogasil e o consolidado 2012 já inclui a Raia. TTM de 1T12 a 3T12 mistura perímetros; o crescimento de cerca de 135% é perímetro, não orgânico; o ativo médio usa o individual de 2011",
          "MATER": "Primeiro consolidado na DFP 2021: Porto Dias desde 11/2021, Santa Genoveva e Premium no 1T22; crescimento e TTM misturam perímetros"}
rows, entries = [], []
released = released_counts(sorted({x[1] for x in PEN}))


def provas(lista):
    return " | ".join(ev(p, r) for p, r in lista)


def add(caso, c, key, ini, fim, order, sts, cat, dec, basis, evidencia, sha, disp, linhas, conf):
    rows.append(dict(caso=caso, company_id=c, document_key=key, janela_inicio=ini, janela_fim=fim, exercise_order=order, statements=sts, categoria=cat, decisao=dec, basis=basis, evidencia=evidencia,
                     sha256=sha, disponibilidade=disp, linhas_base_afetadas=linhas, confianca=conf))


def base_rows(c, refs):
    na_base = BASE_DF.filter((pl.col("company_id") == c) & pl.col("reference_date").is_in(refs)).height
    volta = AUD.filter((pl.col("company_id") == c) & pl.col("reference_date").is_in(refs) & pl.col("primary_exclusion").is_in(["core_internal_gap_in_feature", "mixed_scope_feature"])).height
    return na_base + volta


def changed(c, year=None, ref=None):
    x = EF.filter(pl.col("company_id") == c)
    x = x.filter(pl.col("reference_date").str.starts_with(year)) if year else x.filter(pl.col("reference_date") == ref)
    return sorted(set(x["reference_date"].to_list()))


def sts_ult(doc):
    candidates = company_rows([D[doc]["company_id"]]).filter((pl.col("document_id") == doc) & (pl.col("exercise_order") == "ÚLTIMO") & pl.col("statement_type").is_in(["DFC_MI", "DFC_MD"])
                                                             & pl.col("start_date").is_not_null())
    (start, end), = candidates.select("start_date", "end_date").unique().iter_rows()
    return start, end, ",".join(f"{s}:0" for s in sorted(set(candidates["statement_type"].to_list())))


def package(pr, src):
    return f"data/audits/v17_20261030/curadoria/escopo/fontes/{pr[0][0].split('/')[0]}/{src}.zip"


for caso, doc, disp, det, pr, conf, alerta in ULT:
    d = D[doc]
    c = d["company_id"]
    start, end, sts = sts_ult(doc)
    basis = BASIS_ULT.format(det=det)
    evid = provas(pr)
    src = pr[0][0].split("/")[1].split("_")[0]
    refs = changed(c, year=str(int(d["reference_date"][:4]) + 1))
    add(caso, c, d["document_key"], start, end, "ÚLTIMO", sts, "documented_consolidated_absence", "entrada", basis, evid, SHA[src], disp, base_rows(c, refs), conf)
    entries.append(dict(document_key=d["document_key"], company_id=c, restricted_windows=[dict(exercise_order="ÚLTIMO", start_date=start, end_date=end, statements=sts)], equivalence="equivalente", basis=basis,
                        comparability_alert=alerta, evidence_available_date=disp, created_in="v17", evidence_category="documented_consolidated_absence",
                        evidence=dict(source_url=RAD.format(src), source_sha256=SHA[src], source_location=evid, local_package=package(pr, src))))
for caso, doc, det, pr, conf, alerta in PEN:
    d = D[doc]
    c = d["company_id"]
    r = released.filter((pl.col("document_id") == doc) & (pl.col("exercise_order") == "PENÚLTIMO") & pl.col("statement_type").is_in(FLUXOS) & pl.col("start_date").is_not_null())
    wins = []
    for (a, b), g in sorted(r.group_by("start_date", "end_date"), key=lambda t: t[0]):
        names = sorted(set(g["statement_type"].to_list()))
        cnt = {s: g.filter((pl.col("statement_type") == s) & pl.col("consolidated")).height for s in names}
        wins.append(dict(exercise_order="PENÚLTIMO", start_date=a, end_date=b, statements=",".join(f"{s}:{n}" for s, n in cnt.items())))
    if not wins:
        raise ValueError(f"{doc}: sem janela")
    al = ALERTA.get(alerta, alerta)
    basis = BASIS_PEN.format(det=det)
    evid = provas(pr)
    src = pr[0][0].split("/")[1].split("_")[0]
    refs = changed(c, ref=d["reference_date"])
    for i, w in enumerate(wins):
        add(caso, c, d["document_key"], w["start_date"], w["end_date"], "PENÚLTIMO", w["statements"], "operand_level_individual_equivalent", "entrada", basis, evid, SHA[src], d["filing_date"],
            base_rows(c, refs) if i == 0 else 0, conf)
    entries.append(dict(document_key=d["document_key"], company_id=c, restricted_windows=wins, equivalence="equivalente", basis=basis, comparability_alert=al, evidence_available_date=d["filing_date"], created_in="v17",
                        evidence_category="operand_level_individual_equivalent",
                        evidence=dict(source_url=RAD.format(src), source_sha256=SHA[src], source_location=evid, local_package=package(pr, src))))
# Rio: saldo
d = D["134350"]
b = ("Balanço consolidado de 31/12/2023 não apresentado: a controlada Rio Sapucaí-Mirim foi incorporada em 01/12/2023 e o documento avisa que o BP consolidado traz só o comparativo; DRE e DFC "
     "consolidados seguem válidos. O saldo individual do mesmo documento é o único balanço da companhia na data.")
e = ev("rio/134350", r"apresentaremos apenas os saldos comparativos")
add("4", d["company_id"], d["document_key"], None, "2023-12-31", "ÚLTIMO", "BPA:0,BPP:0", "operand_level_individual_equivalent", "entrada", b, e, SHA["134350"], d["filing_date"], 0, "alta")
entries.append(dict(document_key=d["document_key"], company_id=d["company_id"], restricted_windows=[dict(exercise_order="ÚLTIMO", start_date=None, end_date="2023-12-31", statements="BPA:0,BPP:0")], equivalence="equivalente",
                    basis=b, comparability_alert="Rio Sapucaí-Mirim incorporada em 01/12/2023", evidence_available_date=d["filing_date"], created_in="v17", evidence_category="operand_level_individual_equivalent",
                    evidence=dict(source_url=RAD.format("134350"), source_sha256=SHA["134350"], source_location=e, local_package="data/audits/v17_20261030/curadoria/escopo/fontes/rio/134350.zip")))
# Méliuz: correção de entrada existente
d = D["107957"]
b = ("Correção da entrada v16.2: a janela 6M20 lista DFC_MD (método do consolidado), mas o comparativo individual está em DFC_MI, e a substituição é recusada (individual_window_absent). Acrescentar "
     "DFC_MI à janela. ITR 2T20 (96796) só individual; Gana controlada só desde 07/2020.")
add("1", d["company_id"], d["document_key"], "2020-01-01", "2020-06-30", "PENÚLTIMO", "DFC_MD:17,DFC_MI:0,DRA:6,DRE:38,DVA:40", "operand_level_individual_equivalent", "entrada", b,
    ev("meliuz/98612", r"passou a ser detentora de 51%"), SHA["98612"], "2021-08-16", 1, "alta")
s = lambda doc: D[doc]["document_key"]
# NA e não alterar
add("1", "BR_CVM_024929", s("112106"), "2021-01-01", "2021-12-31", "ÚLTIMO", "DFC_MI:0", "documented_consolidated_absence", "na_justificado",
    "TIM 2T22 e 3T22: falta o FY_prior_DFP. Mantida a ausência justificada: os ITR de 2021 publicam os dois escopos, com subcontas do DFC diferentes (FiberCo/I-Systems), e o 4T21 não é conferível. Em 31/12/2021 "
    "não havia controladas, mas os fluxos do ano tiveram consolidação até 11/2021.", "preparar_v16_2.py, NOT_EXTENDED 123456; conferencia_ano_comparativo_v16_2.json", None, "2022-02-25", 2, "alta")
add("1", "BR_CVM_011592", s("27368"), "2013-01-01", "2013-03-31", "ÚLTIMO", "DFC_MI:0", "documented_consolidated_absence", "na_justificado",
    "Unipar 2T13: falta o YTD_preceding_quarter_same_year (ITR 1T13, só individual). O 1T13 não tinha controladas (CPC 19 R2 tirou a Carbocloro da consolidação proporcional), mas a DFP 2012 ainda é proporcional "
    "e o comparativo 6M12 foi reapresentado. Simulada, a entrada não recupera: accounting_basis_unproven_after_restatement. Somar as bases seria errado.",
    ev("unipar/27368", r"passou a ser contabilizado pelo\s+método de equivalência patrimonial"), SHA["27368"], "2013-05-14", 1, "alta")
add("3", "BR_CVM_025690", s("100167"), "2020-01-01", "2020-12-31", "ÚLTIMO", "DFC_MI:0,DRE:0,DVA:0", "documented_consolidated_absence", "na_justificado",
    "Mater Dei, formação 2021-12-31 (ref. 3T21): fica fora do básico. Não há ITR de 2020 no acervo (registro em 2021), logo não existe balanço em 30/09/2020 e o ativo médio do ROA é indefinido. Entrada em 100167 "
    "preencheria o lucro TTM sem devolver a linha.", "inventário: primeiro documento é a DFP 2020 (100167); observacoes_auditadas: invalid_denominator", None, "2021-03-22", 1, "alta")
add("1", "BR_CVM_022691", s("64636"), "2017-01-01", "2017-03-31", "ÚLTIMO", "DFC_MI:0", "documented_consolidated_absence", "nao_alterar",
    "Dispensada: a entrada na versão fixada 73882 recupera o FCO do 1T18 e também o crescimento, que 64636 não recupera. Se a Fase 3 preferir a janela ÚLTIMO, o texto de basis é o mesmo de 65995.",
    ev("locamerica/64636", r"individuais e consolidadas se equivalem"), SHA["64636"], "2017-05-03", 0, "alta")
for later, why in [("64774", "Mantida: lida no painel reapresentado; a versão fixada 63891 ganha entrada própria."), ("77086", "Mantida: lida no painel reapresentado; a versão fixada 73882 ganha entrada própria."),
                   ("38137", "Mantida: lida no painel reapresentado; a versão fixada 32655 ganha entrada própria."),
                   ("99878", "Mantida. A versão fixada 99174 não ganha entrada: efeito só no crescimento da DFP 2019, sem linha na base, e a ausência justificada da Sendas nos fluxos fica como decidida.")]:
    add("6", D[later]["company_id"], s(later), None, None, "PENÚLTIMO", None, "operand_level_individual_equivalent", "nao_alterar", why + " Gera o alerta operand_equivalent_on_later_version, só informativo.",
        "política v16.2; simulação e8_versoes.py", None, D[later]["filing_date"], 0, "alta")
add("4", "BR_CVM_019305", s("63295"), "2015-01-01", "2015-12-31", "PENÚLTIMO", None, "regra_zero", "nao_alterar",
    "Biomm: imaterial (receita individual 2015 de R$ 747 mil, receita zero em 2016) e fora do detector: o bloco consolidado não é todo zero.", "zero_consolidated_windows sem bloco; candidatas 3.01", None, D["63295"]["filing_date"], 0, "alta")
# Caso 5
for doc in ("158087", "160580"):
    add("5", "BR_CVM_021393", s(doc), None, D[doc]["reference_date"], "ÚLTIMO", "BPA,BPP,DRE,DFC_MI,DVA", "regra_zero", "regra_zero",
        "CELG Par em liquidação: não é extinção. As peças de entidade em liquidação ficam nas notas e o formulário vem zerado, no individual, em todas as demonstrações. Anular as linhas zeradas: ativo vira NA, não "
        "zero. Regra fora do detector de consolidado.", ev(f"ativo_zero/{doc}", r"Entidades em Liquidação"), SHA[doc], D[doc]["filing_date"], 0, "alta")
for doc, nome in (("146004", "Belora"), ("147918", "Belora"), ("148369", "Revee"), ("147824", "Revee")):
    add("5", D[doc]["company_id"], s(doc), None, D[doc]["reference_date"], "ÚLTIMO", None, "regra_zero", "nao_alterar",
        f"{nome}: zero real no individual. Companhia pré-operacional, em reais; capital integralizado consumido por despesas, sem controlada. O negócio novo, com consolidado, só vem no 2T25. Sem linha na base.",
        ev("ativo_zero/146004", r"fase pré-operacional no encerramento") if nome == "Belora" else "ativo_zero/148369.pdf: BPA e BPP zerados, capital social 115 mil na conta 2.03.01", SHA[doc], D[doc]["filing_date"], 0, "media")
# Caso 7
add("7", "BR_CVM_010960", s("94368"), None, "2020-03-31", "ÚLTIMO", "todas as contas monetárias (818 regras)", "regra_fator_escala", "entrada",
    "Springer 1T20: escala declarada UNIDADE; a nota diz milhares e o comparativo do formulário é o da DFP 2019 em MIL. Fator 1000 em regras_fator_v17.json, com a data do próprio documento.",
    ev("escala/94368", r"apresentada em milhares"), SHA["94368"], "2020-06-29", 0, "alta")
add("7", "BR_CVM_010960", s("96316"), None, "2020-06-30", "ÚLTIMO", None, "regra_fator_escala", "nao_alterar",
    "Springer 2T20: declarada MIL e coerente (ativo 23.251 mil). Sem regra; o TTM do 2T20 se corrige sozinho quando o 1T20 for corrigido.", ev("escala/96316", r"apresentada em milhares"), SHA["96316"], "2020-08-18", 0, "alta")
for doc in ("9734", "10485"):
    add("7", "BR_CVM_006815", s(doc), None, D[doc]["reference_date"], "ÚLTIMO", "regras V12-SCALE existentes", "regra_fator_escala", "entrada",
        "IGB: o fator 1000 já existe no catálogo, mas datado de 2013-08-01 (republicação), e por isso o painel lê UNIDADE no 1T11 e no 2T11. Regra nova daria correction_rule_conflict: mudar evidence_available_date para a "
        "data do documento (ajustes_regras_igb.json). Prova no próprio documento: capital 'R$ 41.000' na nota e R$ 41.000.000,00 no aumento citado.",
        ev(f"escala/{doc}", r"era de R\$ 41\.000, sendo totalmente subscrito") + " | conta 2.03.01 do formulário = 41.000 sob UNIDADE (e12c_rio_igb.py)", SHA[doc], D[doc]["filing_date"], 0, "alta")

# Caso 4: blocos do detector
z = pl.read_parquet(OUT / "zerados_detector.parquet")
c = pl.read_parquet(OUT / "zerados_blocos_conferidos.parquet").select("document_id", "statement_type", "start_date", "end_date", "exercise_order", "c_contas", "c_nao_zero", "i_contas", "i_principal")
keys = ["document_id", "statement_type", "start_date", "end_date", "exercise_order"]
z = z.join(c, on=keys, how="left", nulls_equal=True).join(DOCS.select("document_id", "document_key", "document_type", "reference_date", "filing_version", "filing_date"), on="document_id", how="left")
pinned = AUD.select("company_id", "reference_date", "observation_document", "primary_exclusion").unique(["company_id", "reference_date"])
z = z.join(pinned, on=["company_id", "reference_date"], how="left").with_columns((pl.col("observation_document") == pl.col("document_key")).fill_null(False).alias("documento_fixado"),
                                                                                 pl.col("primary_exclusion").eq("included").fill_null(False).alias("na_base"))
entry_docs = {e["document_key"] for e in entries} | {s("107957")}
scope = json.loads(SCOPE.read_text("utf8"))
old_entries = {e["document_key"] for e in scope["operand_level_individual_equivalent"]}
absent = {e["document_key"] for e in scope["documented_consolidated_absence"]}


def grupo(r):
    if r["n_rule_rows"] == 0:
        return "Z0_ja_tratado_v7", "nao_alterar"
    if (r["c_nao_zero"] or 0) > 0:
        return "Z3_bloco_com_linhas_nao_zero", "nao_alterar"
    if r["statement_type"] == "DVA" and r["live_statements"]:
        return "Z2_so_DVA", "regra_zero"
    if r["company_id"] == "BR_CVM_018368":
        return "Z4_rio_bp_2023", "regra_zero"
    if r["exercise_order"] == "ÚLTIMO":
        return "Z5_coluna_corrente", "regra_zero"
    return "Z1_comparativo_nao_apresentado", "regra_zero"


tab = pl.DataFrame([r | dict(zip(("grupo", "decisao"), grupo(r))) for r in z.to_dicts()], infer_schema_length=None).with_columns(
    pl.col("document_key").is_in(sorted(entry_docs)).alias("com_entrada_v17"), pl.col("document_key").is_in(sorted(old_entries)).alias("com_entrada_v16_2"),
    pl.col("document_key").is_in(sorted(absent)).alias("em_documented_absence"), ((pl.col("i_principal").abs() < 1e6) & (pl.col("decisao") == "regra_zero")).fill_null(False).alias("imaterial"))
tab.select("company_id", "document_id", "document_key", "document_type", "reference_date", "filing_version", "filing_date", "statement_type", "start_date", "end_date", "exercise_order", "consolidated_rows",
           "n_rule_rows", "n_already_ruled", "live_statements", "c_contas", "c_nao_zero", "i_contas", "i_principal", "documento_fixado", "na_base", "com_entrada_v16_2", "com_entrada_v17", "em_documented_absence",
           "imaterial", "grupo", "decisao").sort("company_id", "reference_date", "document_id", "statement_type").write_csv(OUT / "candidatos_zero.csv")
print(tab.group_by("grupo", "decisao").agg(pl.len().alias("blocos"), pl.col("document_id").n_unique().alias("docs"), pl.col("company_id").n_unique().alias("cias"), pl.col("n_rule_rows").sum()).sort("grupo"))
TXT = {"Z1_comparativo_nao_apresentado": "Comparativo consolidado todo zero em todas as contas, individual não zero e nenhum outro documento com consolidado na janela: modelo não apresentado.",
       "Z2_so_DVA": "Só a DVA consolidada comparativa zerada, com DRE e DFC válidos: modelo; afeta só a D&A da DVA.",
       "Z3_bloco_com_linhas_nao_zero": "Falso positivo nas candidatas: a demonstração consolidada tem outras linhas não zero em todas as contas liberadas. O zero da conta é real; não anular.",
       "Z4_rio_bp_2023": "BP consolidado de 31/12/2023 não apresentado (Rio Sapucaí-Mirim incorporada em 01/12/2023).",
       "Z5_coluna_corrente": "Coluna corrente consolidada toda zero."}
for (g, dec, comp, doc, key, start, end, order, disp), x in tab.filter(pl.col("n_rule_rows") > 0).group_by("grupo", "decisao", "company_id", "document_id", "document_key", "start_date", "end_date", "exercise_order", "filing_date"):
    ref = key.split("|")[2]
    linhas = base_rows(comp, changed(comp, ref=ref)) if dec == "regra_zero" and key in entry_docs else 0
    add("4", comp, key, start, end, order, ",".join(sorted(x["statement_type"].to_list())), "regra_zero", dec, TXT[g], f"zero_consolidated_windows; zerados_blocos_conferidos.parquet; {int(x['n_rule_rows'].sum())} linhas", None, disp,
        linhas, "alta" if g != "Z2_so_DVA" else "media")
out = pl.DataFrame(rows, infer_schema_length=None).sort("caso", "company_id", "document_key", "janela_inicio", nulls_last=True)
out.write_csv(OUT / "decisoes.csv")
print(out.group_by("decisao", "categoria").agg(pl.len().alias("linhas"), pl.col("document_key").n_unique().alias("documentos")).sort("decisao", "categoria"))
(OUT / "entradas_politica_v17.json").write_text(json.dumps(dict(entradas_novas=entries, correcoes=[dict(document_key=s("107957"), janela="2020-01-01..2020-06-30", statements="DFC_MD:17,DFC_MI:0,DRA:6,DRE:38,DVA:40")]),
                                                           ensure_ascii=False, indent=1), encoding="utf8")
# Regras
L = pl.read_parquet(OUT / "zerados_linhas.parquet")
ok = tab.filter(pl.col("decisao") == "regra_zero").select(keys).unique()
L = L.join(ok, on=keys, how="semi", nulls_equal=True)
meta = pl.concat([pl.scan_parquet(f).filter(pl.col("document_id").is_in(L["document_id"].unique().to_list())).select("document_id", "source_sha256", "source_file").collect() for f in FILES]).unique("document_id")
M = {r["document_id"]: r for r in meta.to_dicts()}
rules = [zero_window_rule(r, dict(source_url=RAD.format(r["document_id"]), source_sha256=M[r["document_id"]]["source_sha256"],
                                  source_location=f"dados abertos da CVM ({M[r['document_id']]['source_file']}): bloco consolidado todo zerado com o individual não zerado, conferido em todas as contas",
                                  evidence_available_date=D[r["document_id"]]["filing_date"], review_date=REVIEW)) for r in L.to_dicts()]
cel = company_rows(["BR_CVM_021393"]).filter(pl.col("document_id").is_in(["158087", "160580"]) & (pl.col("exercise_order") == "ÚLTIMO") & (pl.col("v") == 0)).to_dicts()
for r in cel:
    x = zero_window_rule(r, dict(source_url=RAD.format(r["document_id"]), source_sha256=SHA[r["document_id"]], source_location="formulário zerado de entidade em liquidação; peças nas notas", evidence_available_date=r["filing_date"], review_date=REVIEW))
    rules.append(x | {"reason": "liquidation_statement_form_zero", "category": "documentary_scope_review"})
(OUT / "regras_zero_v17.json").write_text(json.dumps({"rules": rules}, ensure_ascii=False, indent=0), encoding="utf8")
print("regras zero", len(rules), "CELG", len(cel), "ids únicos", len({r["rule_id"] for r in rules}))

# Linhas por amostra
base = BASE_DF.select("company_id", "name", "f", "reference_date", "complete_ampliado", "complete_mercado", "roa_pct", "equity_assets_pct", "ln_assets", "debt_assets_pct", "cfo_assets_pct", "revenue_growth_pct",
                      "revenue_ytd_same_doc", "ln_me", "bm", "mom_pct", "beta_capm")
aud = AUD.filter(pl.col("primary_exclusion").is_in(["core_internal_gap_in_feature", "mixed_scope_feature"])).select(
    "company_id", "name", "reference_date", "primary_exclusion", "roa_pct", "equity_assets_pct", "ln_assets", "debt_assets_pct", "cfo_assets_pct", "revenue_growth_pct", "revenue_ytd_same_doc", "ln_me", "bm", "mom_pct", "beta_capm")
ef = EF.group_by("company_id", "reference_date").agg(pl.col("variable").unique().sort().str.join(";").alias("mudancas"), (pl.col("variable").eq("cfo_ttm") & pl.col("depois").is_not_null()).any().alias("cfo_ok"),
                                                     pl.col("variable").eq("revenue_ytd_same_doc_prior_year").any().alias("cresc_ok"), (pl.col("depois").is_null() & pl.col("antes").is_not_null()).any().alias("perde_valor"))
print("perdem valor", ef.filter(pl.col("perde_valor")).height)
linhas = []
for r in base.join(ef, on=["company_id", "reference_date"]).to_dicts():
    cfo = r["cfo_assets_pct"] is not None or r["cfo_ok"]
    cresc = r["revenue_growth_pct"] is not None or (r["cresc_ok"] and (r["revenue_ytd_same_doc"] or 0) > 0)
    amp = all(r[k] is not None for k in ("roa_pct", "equity_assets_pct", "ln_assets", "debt_assets_pct")) and cfo and cresc
    mer = amp and all(r[k] is not None for k in ("ln_me", "bm", "mom_pct", "beta_capm"))
    linhas.append(dict(company_id=r["company_id"], name=r["name"], f=r["f"], reference_date=r["reference_date"], situacao="na_base", volta_basico=False, volta_ampliado=amp and not r["complete_ampliado"],
                       volta_mercado=mer and not r["complete_mercado"], mudancas=r["mudancas"]))
for r in aud.join(ef, on=["company_id", "reference_date"]).to_dicts():
    roa = r["company_id"] == "BR_CVM_005258" or r["roa_pct"] is not None  # lucro TTM da Raia: e12b_lucro.py; Mater Dei 3T21 fica sem ativo médio
    basic = roa and r["equity_assets_pct"] is not None and r["ln_assets"] is not None
    cresc = r["revenue_growth_pct"] is not None or (r["cresc_ok"] and (r["revenue_ytd_same_doc"] or 1) > 0)
    amp = basic and r["debt_assets_pct"] is not None and (r["cfo_assets_pct"] is not None or r["cfo_ok"]) and cresc
    mer = amp and all(r[k] is not None for k in ("ln_me", "bm", "mom_pct", "beta_capm"))
    linhas.append(dict(company_id=r["company_id"], name=r["name"], f=None, reference_date=r["reference_date"], situacao=r["primary_exclusion"], volta_basico=basic, volta_ampliado=amp, volta_mercado=mer, mudancas=r["mudancas"]))
L2 = pl.DataFrame(linhas, infer_schema_length=None).sort("company_id", "reference_date")
L2.write_csv(OUT / "linhas_recuperadas.csv")
print(L2.select(pl.col("volta_basico").sum(), pl.col("volta_ampliado").sum(), pl.col("volta_mercado").sum(), pl.len()))
print(L2.to_pandas().to_string(max_colwidth=26))
