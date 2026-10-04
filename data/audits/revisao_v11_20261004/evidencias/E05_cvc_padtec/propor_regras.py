"""E05 (CVC e Padtec): confere os documentos originais e propõe regras documentais no formato do catálogo v2.

Executar da raiz do projeto (só lê o projeto; grava apenas nesta pasta):
    python data/audits/revisao_v11_20261004/evidencias/E05_cvc_padtec/propor_regras.py

Etapas
1. Lê o XML estruturado original de cada pacote ENET (fontes/<seq>/<cvm><tipo><data>v<n>.xml) e confere, conta a conta,
   com as linhas liberadas (round5/round13) que alimentam o painel.
2. CVC: 3.09 = 0 com 3.10 = 3.10.01 = 3.10.02 = 0 e 3.07 + 3.08 = 3.11 em cada coluna -> regra 'correct' (formato DOC-)
   com corrected_value = 3.11 da mesma coluna. Padtec: 3.11 e ativo total comparativo lidos no anexo (milhares) ->
   regra 'correct' (formato SCALE-) com factor 1E+3, substituindo as regras 'restrict' do v2 nos mesmos seletores.
3. Valida o catálogo proposto (v2 - substituídas + novas) com AccountingControls e simula os controles das duas
   companhias com v2 e com a proposta (o v2 tem de reproduzir os controles congelados account_controls_reviewed_v5).
4. Grava regras_propostas.json e as tabelas de apoio.
"""
import csv
import hashlib
import html
import json
import re
import shutil
import subprocess
import sys
import xml.etree.ElementTree as ET
from collections import defaultdict
from decimal import Decimal
from pathlib import Path, PureWindowsPath

import polars as pl

ROOT = Path.cwd()
sys.path.insert(0, str(ROOT))
from marketdata.services.accounting_controls import AccountingControls, EQUATIONS, SELECTORS  # noqa: E402

OUT = Path(__file__).resolve().parent
SRC = OUT / "fontes"
REVIEW_DATE = "2026-10-04"
CVC, PDT = "BR_CVM_023310", "BR_CVM_018414"
URL = "https://www.rad.cvm.gov.br/ENETCONSULTA/frmDownloadDocumento.aspx?CodigoInstituicao=1&NumeroSequencialDocumento={}"
CATALOG_V2 = ROOT / "data/audits/heranca_escopo_final_B_20260926/documentary_control_rules_v2.json"
FROZEN = ROOT / "data/audits/v10g_20261003/account_controls_reviewed_v5.parquet"
DOCS_V10G = ROOT / "data/audits/v10g_20261003/documents_v10g.parquet"
RUN = json.loads((ROOT / "data/audits/v10f_20261002/run_pit_completo2.json").read_text(encoding="utf8"))
RELEASED = sorted((ROOT / "data/research/round5/accounting_released").glob("*.parquet")) + [
    ROOT / "data/research/round12/accounting_released/dfp_2010.parquet", ROOT / "data/research/round13/accounting_released/itr_2026.parquet"]

CVC_DOCS = ["112557", "114651", "119365", "121454", "124434"]
PDT_DOCS = ["145753", "154916"]
XML_NAME = {"112557": "023310DFP31-12-2021v1.xml", "114651": "023310ITR31-03-2022v1.xml", "119365": "023310ITR30-06-2022v1.xml",
            "121454": "023310ITR30-09-2022v1.xml", "124434": "023310DFP31-12-2022v2.xml", "145753": "018414DFP31-12-2024v1.xml",
            "154916": "018414DFP31-12-2025v1.xml"}
# Páginas físicas (contadas no PDF) conferidas visualmente; imagens em paginas/.
FORM_PAGE = {("112557", True): 23, ("112557", False): 9, ("114651", True): 15, ("114651", False): 6, ("119365", True): 15,
             ("119365", False): 6, ("121454", True): 15, ("121454", False): 6, ("124434", True): 20, ("124434", False): 7}
SEGMENT_PAGE = {"112557": (58, "29.1"), "114651": (41, "26.1"), "119365": (42, "26.1"), "121454": (42, "26.1"), "124434": (55, "27.1")}
EPS_PAGE = {"112557": (54, "25"), "114651": (37, "22"), "119365": (38, "22"), "121454": (38, "22"), "124434": (51, "25")}
# Valores lidos nas notas explicativas (R$ mil) — transcrição das páginas renderizadas em paginas/.
# Segmento (consolidado): (prejuízo antes do IR/CS, IR/CS, prejuízo do período); LPA: prejuízo atribuível aos acionistas da Companhia.
NE_SEGMENT = {("112557", "2021-01-01", "2021-12-31"): (-545304, 58662, -486642), ("112557", "2020-01-01", "2020-12-31"): (-1538424, 311688, -1226736),
              ("114651", "2022-01-01", "2022-03-31"): (-104715, -62100, -166815), ("114651", "2021-01-01", "2021-03-31"): (-117648, 36166, -81482),
              ("119365", "2022-01-01", "2022-06-30"): (-194189, -67434, -261623), ("119365", "2021-01-01", "2021-06-30"): (-326469, 69417, -257052),
              ("121454", "2022-01-01", "2022-09-30"): (-264714, -71958, -336672), ("121454", "2021-01-01", "2021-09-30"): (-407061, 66199, -340862),
              ("124434", "2022-01-01", "2022-12-31"): (-347074, -86367, -433441), ("124434", "2021-01-01", "2021-12-31"): (-545304, 58662, -486642)}
NE_EPS = {("112557", "2021-01-01", "2021-12-31"): -476343, ("112557", "2020-01-01", "2020-12-31"): -1196627,
          ("114651", "2022-01-01", "2022-03-31"): -166815, ("114651", "2021-01-01", "2021-03-31"): -77046,
          ("119365", "2022-01-01", "2022-06-30"): -261623, ("119365", "2021-01-01", "2021-06-30"): -248064,
          ("121454", "2022-01-01", "2022-09-30"): -336672, ("121454", "2021-01-01", "2021-09-30"): -329112,
          ("124434", "2022-01-01", "2022-12-31"): -433441, ("124434", "2021-01-01", "2021-12-31"): -476343}
# Padtec: páginas do anexo 1 (DF e NE) e do release (anexo 0).
PDT_PAGES = {"145753": {"BPA": 2, "DRE": 4, "release": "anexo 0 p.6 ('prejuízo de R$ 27,8 milhões em 2024', conciliação Lucro Líquido (27.838)) e p.11 (balanço 719.682 / 516.506)"},
             "154916": {"BPA": 3, "DRE": 5, "release": "anexo 0 p.4 ('Resultado líquido de R$ 6,9 milhões, revertendo o prejuízo de R$ 27,8 milhões')"}}
# Padtec: linhas propostas (escopo, demonstração, conta, ordem) e prioridade.
PDT_TARGETS = [(True, "DRE", "3.11", "ÚLTIMO", "principal"), (True, "BPA", "1", "PENÚLTIMO", "principal"),
               (True, "DRE", "3.11", "PENÚLTIMO", "complementar"), (False, "DRE", "3.11", "ÚLTIMO", "complementar"),
               (False, "DRE", "3.11", "PENÚLTIMO", "complementar"),
               # 3.11.01 consolidado: sem ele o controle income_attribution (3.11 = 3.11.01 + 3.11.02) diverge depois de corrigir 3.11,
               # porque o formulário traz 3.11.01 = 0 (marcador) em três das quatro colunas consolidadas.
               (True, "DRE", "3.11.01", "ÚLTIMO", "necessaria_para_controle"), (True, "DRE", "3.11.01", "PENÚLTIMO", "necessaria_para_controle")]
PDT_LABEL = {("DRE", "3.11", True, "ÚLTIMO"): "net income (loss) for the year, consolidated",
             ("DRE", "3.11", True, "PENÚLTIMO"): "net income (loss), consolidated comparative column",
             ("DRE", "3.11", False, "ÚLTIMO"): "net income (loss) for the year, individual (controladora)",
             ("DRE", "3.11", False, "PENÚLTIMO"): "net income (loss), individual (controladora) comparative column",
             ("BPA", "1", True, "PENÚLTIMO"): "total assets, consolidated comparative column",
             ("DRE", "3.11.01", True, "ÚLTIMO"): "net income (loss) attributable to controlling shareholders, consolidated",
             ("DRE", "3.11.01", True, "PENÚLTIMO"): "net income (loss) attributable to controlling shareholders, consolidated comparative column"}


def sha(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def rel(path):
    return str(PureWindowsPath(Path(path).resolve().relative_to(ROOT)))


def dump(path, obj):
    path.write_text(json.dumps(obj, ensure_ascii=False, indent=2, default=str), encoding="utf8")


def write_csv(path, rows):
    if not rows:
        return
    cols = list(dict.fromkeys(k for r in rows for k in r))
    with open(path, "w", encoding="utf8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=cols, delimiter=";")
        w.writeheader()
        w.writerows(rows)


# ---------------------------------------------------------------- XML original

def xml_values(seq):
    """{(consolidado, conta, coluna_xml): valor inteiro como declarado}, para DRE e BPA."""
    root = ET.parse(SRC / seq / XML_NAME[seq]).getroot()
    out = {}
    for scope, cons in (("DfConsolidadas", True), ("DfIndividuais", False)):
        for section, stmt in (("DemonstracaoResultado", "DRE"), ("BalancoPatrimonialAtivo", "BPA")):
            node = root.find(f".//{scope}/{section}")
            for conta in node.findall("Conta"):
                code = conta.findtext("CodigoConta")
                for child in conta:
                    # O XML grava números no padrão brasileiro em parte das seções ('-1.399.499', '-2,3065'):
                    # ponto = milhar, vírgula = decimal.
                    text = (child.text or "").strip()
                    if child.tag not in ("ContaFixa", "CodigoConta", "DescricaoConta") and re.fullmatch(r"-?[\d.]+(,\d+)?", text):
                        out[(cons, stmt, code, child.tag)] = Decimal(text.replace(".", "").replace(",", "."))
    return out


def xml_column(doc_type, reference_date, exercise_order, start, end, stmt):
    """Coluna do XML que corresponde à janela da linha liberada."""
    if doc_type == "DFP":
        return "UltimoExercicio" if exercise_order == "ÚLTIMO" else "PenultimoExercicio"
    if stmt == "BPA":
        return "ExercicioAtual" if exercise_order == "ÚLTIMO" else "ExercicioAnterior"
    ytd = start[5:] == "01-01"
    if exercise_order == "ÚLTIMO":
        return "AcumuladoExercicioAtual" if ytd else "TrimestreAtual"
    return "AcumuladoExercicioAnterior" if ytd else "TrimestreAnterior"


def released(company_ids, codes=None, documents=None):
    frames = []
    for path in RELEASED:
        lf = pl.scan_parquet(path).filter(pl.col("company_id").is_in(company_ids))
        if codes is not None:
            lf = lf.filter(pl.col("account_code").is_in(codes))
        if documents is not None:
            lf = lf.filter(pl.col("document_id").is_in(documents))
        frames.append(lf.collect())
    return pl.concat([f for f in frames if f.height], how="diagonal_relaxed")


def last(timeline):
    t = json.loads(timeline)[-1]
    return t


# ---------------------------------------------------------------- Padtec: leitura do anexo (texto) para conferência mecânica

NUM = re.compile(r"\(?-?[\d.]+\)?")


def numbers(line):
    out = []
    for tok in NUM.findall(line):
        neg = tok.startswith("(") or tok.startswith("-")
        digits = tok.strip("()-").replace(".", "")
        if digits.isdigit():
            out.append(-int(digits) if neg else int(digits))
    return out


def pdftotext_bin():
    # O pdftotext do Git (mingw) não aceita -bbox; usa o do Poppler instalado junto com pdfinfo, se houver.
    info = shutil.which("pdfinfo")
    cand = Path(info).parent / "pdftotext.exe" if info else None
    return str(cand) if cand and cand.exists() else shutil.which("pdftotext")


def page_lines(pdf, page):
    """Linhas reconstruídas pelas caixas das palavras (pdftotext -bbox): palavras com o mesmo y, ordenadas por x."""
    out = subprocess.run([pdftotext_bin(), "-f", str(page), "-l", str(page), "-bbox", str(pdf), "-"], capture_output=True, check=True).stdout.decode("utf8")
    words = [(float(x), float(y), html.unescape(t)) for x, y, t in re.findall(r'<word xMin="([\d.]+)" yMin="([\d.]+)"[^>]*>([^<]*)</word>', out)]
    rows = []
    for x, y, t in sorted(words, key=lambda w: (w[1], w[0])):
        if rows and abs(rows[-1][0] - y) < 3:
            rows[-1][1].append((x, t))
        else:
            rows.append([y, [(x, t)]])
    return [" ".join(t for _, t in sorted(ws)) for _, ws in rows]


def pdt_pdf_values(seq):
    """Lê no anexo 1 as linhas 'TOTAL DO ATIVO' (p.BPA) e 'Lucro (prejuízo) [líquido] do exercício' (p.DRE).
    Retorna {(consolidado, stmt, ordem): valor em R$ mil}. Colunas: controladora atual, anterior, consolidado atual, anterior."""
    pdf = SRC / f"{seq}_anexo1.pdf"
    out = {}
    bpa = page_lines(pdf, PDT_PAGES[seq]["BPA"])
    line = next(l for l in bpa if re.match(r"TOTAL DO ATIVO [\d(]", l))
    v = numbers(line)[-4:]
    out.update({(False, "BPA", "1", "ÚLTIMO"): v[0], (False, "BPA", "1", "PENÚLTIMO"): v[1], (True, "BPA", "1", "ÚLTIMO"): v[2], (True, "BPA", "1", "PENÚLTIMO"): v[3]})
    dre = page_lines(pdf, PDT_PAGES[seq]["DRE"])
    line = next(l for l in dre if re.match(r"Lucro \(preju[íi]zo\) (l[íi]quido )?do exerc[íi]cio", l))
    v = numbers(line)[-4:]
    out.update({(False, "DRE", "3.11", "ÚLTIMO"): v[0], (False, "DRE", "3.11", "PENÚLTIMO"): v[1], (True, "DRE", "3.11", "ÚLTIMO"): v[2], (True, "DRE", "3.11", "PENÚLTIMO"): v[3]})
    # 'Resultado atribuível aos: Acionistas controladores' (não há linha de não controladores no anexo).
    line = next(l for l in dre if l.startswith("Acionistas controladores"))
    v = numbers(line)[-4:]
    out.update({(True, "DRE", "3.11.01", "ÚLTIMO"): v[2], (True, "DRE", "3.11.01", "PENÚLTIMO"): v[3]})
    assert not any("não controladores" in l.lower() for l in dre), seq
    return out


# ---------------------------------------------------------------- main

def main():
    docs = pl.read_parquet(DOCS_V10G, columns=["document_id", "company_id", "document_type", "reference_date", "filing_version", "filing_date", "receipt_dates"])
    docs = {r["document_id"]: r for r in docs.filter(pl.col("document_id").is_in(CVC_DOCS + PDT_DOCS)).to_dicts()}
    catalog = json.loads(CATALOG_V2.read_text(encoding="utf8"))
    by_key = defaultdict(list)
    for r in catalog["rules"]:
        by_key[tuple(r["match"][k] for k in SELECTORS)].append(r)
    ids_v2 = {r["rule_id"] for r in catalog["rules"]}

    # ---------------- CVC
    rows = released([CVC], codes=["3.07", "3.08", "3.09", "3.10", "3.11", "3.11.01", "3.11.02"], documents=CVC_DOCS)
    rows = rows.filter((pl.col("statement_type") == "DRE") & pl.col("equity_column").is_null()).to_dicts()
    cells = defaultdict(dict)
    for r in rows:
        cells[(r["document_id"], r["consolidated"], r["exercise_order"], r["start_date"], r["end_date"])][r["account_code"]] = r
    xml = {seq: xml_values(seq) for seq in CVC_DOCS + PDT_DOCS}
    conf_cvc, rules, items_cvc = [], [], []
    ne_paths = {seq: SRC / f"{seq}_anexo1.pdf" for seq in CVC_DOCS + PDT_DOCS}
    ne_sha = {seq: sha(p) for seq, p in ne_paths.items()}
    for key in sorted(cells, key=lambda k: (k[0], not k[1], k[2] != "ÚLTIMO", k[3])):
        seq, cons, order, start, end = key
        acc = cells[key]
        meta = docs[seq]
        col = xml_column(meta["document_type"], meta["reference_date"], order, start, end, "DRE")
        xv = {c: xml[seq].get((cons, "DRE", c, col)) for c in ["3.07", "3.08", "3.09", "3.10", "3.10.01", "3.10.02", "3.11", "3.11.01", "3.11.02"]}
        # A linha liberada (R$ mil) tem de ser idêntica ao XML original do pacote.
        for c, r in acc.items():
            assert r["value_original_canonical"] == xv[c], (key, c, r["value_original_canonical"], xv[c])
            assert r["scale"] == "MIL" and r["currency"] == "REAL", (key, c)
        closes = xv["3.07"] + xv["3.08"] == xv["3.11"]
        zero_disc = xv["3.10"] == 0 and xv["3.10.01"] == 0 and xv["3.10.02"] == 0
        needs = xv["3.09"] == 0 and xv["3.11"] != 0
        ne_seg = NE_SEGMENT.get((seq, start, end)) if cons else None
        ne_eps = NE_EPS.get((seq, start, end)) if not cons else None
        if ne_seg:
            assert ne_seg == (int(xv["3.07"]), int(xv["3.08"]), int(xv["3.11"])), (key, ne_seg)
        if ne_eps is not None:
            assert ne_eps == int(xv["3.11"]), (key, ne_eps)
        rule_id = None
        if needs:
            assert closes and zero_disc, key
            r09, r11 = acc["3.09"], acc["3.11"]
            assert r09["analytic_value"] == 0 and r09["quality_status"] == "available"
            assert r11["analytic_value"] == r11["value_original_canonical"] * 1000
            corrected = str(int(r11["analytic_value"]))
            match = {k: r09[k] for k in SELECTORS}
            assert not by_key.get(tuple(match[k] for k in SELECTORS)), key
            rule_id = "DOC-" + seq + "-" + r09["canonical_id"][:14]
            assert rule_id not in ids_v2
            fp = FORM_PAGE[(seq, cons)]
            window = f"{start} a {end}"
            if cons and ne_seg:
                where = (f"Anexo 1 (NE.pdf) p.{SEGMENT_PAGE[seq][0]}, nota {SEGMENT_PAGE[seq][1]} (resultados por segmento), coluna Consolidado "
                         f"{window}: prejuízo antes do IR/CS {ne_seg[0]}, IR/CS {ne_seg[1]}, prejuízo do período {ne_seg[2]} (R$ mil), sem linha de "
                         f"operações descontinuadas; formulário CVM DFs Consolidadas/DRE p.{fp}; XML {XML_NAME[seq]} coluna {col}.")
            elif not cons and ne_eps is not None:
                where = (f"Anexo 1 (NE.pdf) p.{EPS_PAGE[seq][0]}, nota {EPS_PAGE[seq][1]} (prejuízo por ação): prejuízo atribuível aos acionistas da "
                         f"Companhia {ne_eps} (R$ mil) = 3.11 individual; formulário CVM DFs Individuais/DRE p.{fp}; XML {XML_NAME[seq]} coluna {col}.")
            else:
                where = (f"Janela trimestral {window}: formulário CVM DFs {'Consolidadas' if cons else 'Individuais'}/DRE p.{fp} (3.07, 3.08 e 3.11 da "
                         f"coluna); XML {XML_NAME[seq]} coluna {col}; acumulados da mesma nota de segmento/LPA (anexo 1) e do ITR anterior conferem o trimestre.")
            reason = ("3.09 (resultado líquido das operações continuadas) zerado no formulário estruturado, com 3.10, 3.10.01 e 3.10.02 = 0 e "
                      "3.07 + 3.08 = 3.11 na mesma coluna do MESMO protocolo/versão; as notas do anexo não apresentam operações descontinuadas. "
                      "Pela identidade do modelo CVM (3.11 = 3.09 + 3.10), 3.09 = 3.11. Corrige somente esta conta/janela/escopo, preservando o original.")
            rule = {"rule_id": rule_id, "match": match, "review_status": "approved", "reason": reason, "source_url": URL.format(seq),
                    "source_path": rel(ne_paths[seq]), "source_sha256": ne_sha[seq], "source_location": where, "review_date": REVIEW_DATE,
                    "evidence_available_date": r09["filing_date"],
                    "availability_basis": "Anexo e formulário estruturado incorporados ao próprio protocolo CVM (mesma versão). Revisão retrospectiva não antecipa informação posterior.",
                    "category": "source_value_inconsistency", "expected_normalized_value": str(r09["analytic_value"]), "corrected_value": corrected}
            assert r09["filing_date"] == meta["filing_date"]
            rules.append(rule)
        conf_cvc.append({"document_id": seq, "documento": f"{meta['document_type']} {meta['reference_date']} v{meta['filing_version']}",
                         "data_disponibilidade": meta["filing_date"], "escopo": "consolidado" if cons else "individual", "ordem": order,
                         "inicio": start, "fim": end, "coluna_xml": col, **{f"xml_{c}": int(v) if v is not None else None for c, v in xv.items()},
                         "soma_307_308": int(xv["3.07"] + xv["3.08"]), "fecha_307_308_311": closes, "descontinuadas_zero": zero_disc,
                         "precisa_correcao_309": needs, "ne_segmento_311": ne_seg[2] if ne_seg else None,
                         "ne_lpa_atribuivel": ne_eps, "pagina_formulario": FORM_PAGE[(seq, cons)],
                         "pagina_ne": (SEGMENT_PAGE[seq][0] if cons else EPS_PAGE[seq][0]) if (ne_seg or ne_eps is not None) else None,
                         "valor_corrigido_309_brl": int(xv["3.11"]) * 1000 if needs else None, "rule_id": rule_id})
    # Trimestres: acumulado do documento menos acumulado do ITR anterior (diferenças de arredondamento de até R$ 1 mil).
    ytd = {(r["document_id"], r["escopo"] == "consolidado", r["inicio"], r["fim"]): r["xml_3.11"] for r in conf_cvc}
    prev = {"119365": ("114651", "03-31"), "121454": ("119365", "06-30")}
    for r in conf_cvc:
        if r["inicio"][5:] != "01-01" and r["document_id"] in prev:
            p, pend = prev[r["document_id"]]
            y = r["fim"][:4]
            cur = ytd[(r["document_id"], r["escopo"] == "consolidado", f"{y}-01-01", r["fim"])]
            before = ytd.get((p, r["escopo"] == "consolidado", f"{y}-01-01", f"{y}-{pend}"))
            r["trimestre_por_diferenca_311"] = cur - before if before is not None else None
            r["dif_trimestre_vs_reportado"] = (cur - before - r["xml_3.11"]) if before is not None else None

    # ---------------- Padtec
    prow = released([PDT], codes=["1", "3.11", "3.11.01"], documents=PDT_DOCS).filter(pl.col("equity_column").is_null()).to_dicts()
    conf_pdt, supersede = [], []
    for seq in PDT_DOCS:
        meta = docs[seq]
        pdf = pdt_pdf_values(seq)
        for cons, stmt, code, order, prio in PDT_TARGETS:
            cand = [r for r in prow if r["document_id"] == seq and r["consolidated"] == cons and r["statement_type"] == stmt
                    and r["account_code"] == code and r["exercise_order"] == order]
            assert len(cand) == 1, (seq, cons, stmt, code, order, len(cand))
            r = cand[0]
            col = xml_column(meta["document_type"], meta["reference_date"], order, r["start_date"], r["end_date"], stmt)
            xv = xml[seq][(cons, stmt, code, col)]
            assert r["value_original_canonical"] == xv and r["scale"] == "UNIDADE" and r["analytic_value"] == xv, (seq, code, order)
            doc_thousand = pdf[(cons, stmt, code, order)]
            documentary = str(doc_thousand * 1000)
            match = {k: r[k] for k in SELECTORS}
            old = by_key.get(tuple(match[k] for k in SELECTORS), [])
            page = PDT_PAGES[seq][stmt]
            label = PDT_LABEL[(stmt, code, cons, order)]
            if (stmt, order) == ("BPA", "PENÚLTIMO") and seq == "145753":
                label += " (column labelled 31/12/23 reapresentado; 516.506 equals the DFP 2023 v2 total)"
            if xv != 0:
                # Erro de escala: mesmo número, unidade declarada errada (formato SCALE- do v2, com fator).
                assert doc_thousand == int(xv), (seq, cons, stmt, order, doc_thousand, xv)
                factor = Decimal(documentary) / r["analytic_value"]
                assert str(factor) == "1E+3", factor
                assert len(old) == 1 and old[0]["action"] == "restrict" and old[0]["category"] == "documentary_scope_unresolved", (seq, code, order)
                rule_id = "SCALE-V11-" + r["canonical_id"]
                rule = {"rule_id": rule_id, "match": match, "review_status": "approved", "reason": label, "source_url": URL.format(seq),
                        "source_path": rel(ne_paths[seq]), "source_sha256": ne_sha[seq], "source_location": f"PDF p.{page}; unit p.{page}",
                        "review_date": REVIEW_DATE, "evidence_available_date": r["filing_date"],
                        "availability_basis": "same original protocol/version attachment; retrospective curation only",
                        "category": "source_metadata_scale_error", "expected_normalized_value": str(r["analytic_value"]), "action": "correct",
                        "factor": str(factor), "documentary_value": documentary, "corrected_scale": "MIL"}
                supersede.append({"rule_id": old[0]["rule_id"], "replaced_by": rule_id, "category": old[0]["category"], "action": old[0]["action"],
                                  "motivo": "Mesmos seletores; o valor exato desta linha foi corroborado no anexo do mesmo protocolo (milhares de reais), "
                                            "o que encerra a pendência 'exact corrected amount not independently corroborated'. Duas regras no mesmo "
                                            "seletor gerariam correction_rule_conflict."})
                replaced = old[0]["rule_id"]
            else:
                # Marcador zero no formulário (3.11.01) com valor impresso no anexo: valor inconsistente, formato DOC- com corrected_value
                # e corrected_scale (como DOC-107648). Não há regra do v2 nestes seletores (zeros não foram restringidos).
                assert code == "3.11.01" and not old and doc_thousand != 0, (seq, code, order)
                rule_id = "DOC-" + seq + "-" + r["canonical_id"][:14]
                rule = {"rule_id": rule_id, "match": match, "review_status": "approved",
                        "reason": "3.11.01 (atribuído a sócios da controladora) zerado no formulário estruturado, enquanto o anexo do MESMO protocolo/versão "
                                  "imprime 'Resultado atribuível aos: Acionistas controladores' igual ao lucro (prejuízo) consolidado, sem linha de não "
                                  "controladores (3.11.02 = 0 confere). Valores do anexo em milhares de reais. Corrige somente esta conta/janela/escopo.",
                        "source_url": URL.format(seq), "source_path": rel(ne_paths[seq]), "source_sha256": ne_sha[seq],
                        "source_location": f"PDF p.{page}; unit p.{page}; DRE consolidada, linha 'Acionistas controladores', coluna {r['end_date'][:4]}",
                        "review_date": REVIEW_DATE, "evidence_available_date": r["filing_date"],
                        "availability_basis": "attachment within same original document and version; retrospective curation, no later restated number",
                        "category": "source_value_inconsistency", "expected_normalized_value": str(r["analytic_value"]), "corrected_value": documentary,
                        "corrected_scale": "MIL"}
                replaced = None
            assert rule_id not in ids_v2
            assert r["filing_date"] == meta["filing_date"]
            rules.append(rule)
            conf_pdt.append({"document_id": seq, "documento": f"{meta['document_type']} {meta['reference_date']} v{meta['filing_version']}",
                             "data_disponibilidade": meta["filing_date"], "prioridade": prio, "escopo": "consolidado" if cons else "individual",
                             "demonstracao": stmt, "conta": code, "ordem": order, "inicio": r["start_date"], "fim": r["end_date"],
                             "escala_declarada_formulario": "UNIDADE (CodigoEscalaMoeda=1)", "xml_valor_declarado": int(xv),
                             "anexo_valor_rs_mil": doc_thousand, "pagina_anexo1": page, "valor_documental_brl": int(documentary),
                             "corroboracao_release": PDT_PAGES[seq]["release"], "rule_id": rule_id, "regra_v2_substituida": replaced})

    removed = {s["rule_id"] for s in supersede}
    proposal = {"schema_version": catalog["schema_version"], "version": "scope-documents-20261004-v11-E05-proposta", "rules": rules,
                "duplicate_rules": [], "v11_changed_companies": sorted({r["match"]["company_id"] for r in rules}),
                "supersedes_rule_ids": supersede,
                "base_catalog": {"path": rel(CATALOG_V2), "sha256": sha(CATALOG_V2), "version": catalog["version"], "rules": len(catalog["rules"])},
                "aplicacao": "Proposta, não aplicada. Catálogo v3 = regras do v2 sem as listadas em supersedes_rule_ids + rules desta proposta."}
    dump(OUT / "regras_propostas.json", proposal)

    # ---------------- validação e simulação
    v3 = {"schema_version": catalog["schema_version"], "version": proposal["version"],
          "rules": [r for r in catalog["rules"] if r["rule_id"] not in removed] + rules}
    assert len(v3["rules"]) == len(catalog["rules"]) - len(removed) + len(rules)
    basic = next(s for s in RUN["stages"] if s["engine"] == "basic")
    basic_cfg = json.loads(Path(basic["config"]).read_text(encoding="utf8"))
    policy = {"precision_evidence": basic_cfg.get("precision_evidence", {}),
              "comparison_allowance": json.loads(Path(RUN["comparability_policy"]).read_text(encoding="utf8"))["comparison_allowance"]}
    codes = sorted({c for terms in EQUATIONS.values() for _, c, _ in terms} | {"1.01", "1.02", "1.01.01", "1.01.02"})
    source = released([CVC, PDT], codes=codes)
    before = AccountingControls(catalog, policy).transform(source)
    after = AccountingControls(v3, policy).transform(source)
    frozen = pl.read_parquet(FROZEN).filter(pl.col("company_id").is_in([CVC, PDT]))
    cols = frozen.columns
    # O congelado guarda só as linhas tocadas pelos controles e foi gravado antes da chave 'control_warnings' existir na linha do tempo.
    def strip_warnings(t):
        return json.dumps([{k: v for k, v in e.items() if k != "control_warnings"} for e in json.loads(t)], ensure_ascii=False)
    mine = before["accounts"].select(cols).cast(frozen.schema).with_columns(
        pl.col("treatment_timeline").map_elements(strip_warnings, return_dtype=pl.String))
    frozen = frozen.with_columns(pl.col("treatment_timeline").map_elements(strip_warnings, return_dtype=pl.String))
    both = mine.join(frozen, on="canonical_id", how="inner", suffix="_congelado")
    differ = both.filter(pl.any_horizontal([pl.col(c).ne_missing(pl.col(c + "_congelado")) for c in cols if c != "canonical_id"]))
    mine_only = mine.join(frozen, on="canonical_id", how="anti")
    touched = mine_only.filter(pl.col("treatment_timeline").map_elements(
        lambda t: any(e["applied_rule_ids"] or e["control_restrictions"] for e in json.loads(t)), return_dtype=pl.Boolean))
    frozen_only = frozen.join(mine, on="canonical_id", how="anti")
    fo_codes = source.select("canonical_id").join(frozen_only.select("canonical_id"), on="canonical_id", how="inner").height
    reproduces = differ.height == 0 and touched.height == 0 and fo_codes == 0
    reproduction = {"linhas_em_ambos": both.height, "diferentes_em_ambos": differ.height, "so_simulacao": mine_only.height,
                    "so_simulacao_com_regra_ou_restricao": touched.height, "so_congelado": frozen_only.height,
                    "so_congelado_dentro_das_contas_simuladas": fo_codes,
                    "leitura": "O congelado não guarda linhas intactas (só na simulação, sem regra nem restrição) e inclui linhas de contas fora das "
                               "equações (restrições SCALE-V4 em outras contas), que a simulação não carrega."}
    if differ.height:
        differ.write_csv(OUT / "simulacao_diferencas_v2_vs_congelado.csv")
    A = {r["canonical_id"]: r for r in after["accounts"].to_dicts()}
    B = {r["canonical_id"]: r for r in before["accounts"].to_dicts()}
    target_docs = set(CVC_DOCS + PDT_DOCS)
    sim = []
    for cid, a in A.items():
        if a["document_id"] not in target_docs:
            continue
        b = B[cid]
        lb, la = last(b["treatment_timeline"]), last(a["treatment_timeline"])
        if a["company_id"] == PDT and (a["statement_type"], a["account_code"]) not in {("DRE", "3.11"), ("DRE", "3.11.01"), ("DRE", "3.11.02"), ("BPA", "1")}:
            continue
        if a["company_id"] == CVC and a["statement_type"] != "DRE":
            continue
        sim.append({"canonical_id": cid, "company_id": a["company_id"], "document_id": a["document_id"], "escopo": "consolidado" if a["consolidated"] else "individual",
                    "demonstracao": a["statement_type"], "conta": a["account_code"], "ordem": a["exercise_order"], "inicio": a["start_date"], "fim": a["end_date"],
                    "valor_bruto": str(a["raw_analytic_value"]), "v2_status": lb["quality_status"], "v2_valor": lb["analytic_value"],
                    "v2_restricoes": ",".join(lb["control_restrictions"]), "v2_regras": ",".join(lb["applied_rule_ids"]),
                    "proposta_status": la["quality_status"], "proposta_valor": la["analytic_value"], "proposta_restricoes": ",".join(la["control_restrictions"]),
                    "proposta_regras": ",".join(la["applied_rule_ids"]), "disponivel_desde": la["available_date"]})
    sim.sort(key=lambda r: (r["company_id"], r["document_id"], r["escopo"], r["demonstracao"], r["conta"], r["ordem"], r["inicio"] or ""))
    write_csv(OUT / "simulacao_controles.csv", sim)
    checks = []
    for label, res in (("v2", before), ("proposta", after)):
        c = res["controls"]
        if c.height:
            c = c.filter(pl.col("document_id").is_in(list(target_docs)))
            # Último estado de cada controle (data de avaliação mais recente).
            c = c.sort("available_date").group_by("control_id", maintain_order=True).last()
            for r in c.to_dicts():
                checks.append({"catalogo": label, "document_id": r["document_id"], "escopo": "consolidado" if r["consolidated"] else "individual",
                               "ordem": r["exercise_order"], "inicio": r["start_date"], "fim": r["end_date"], "controle": r["control"], "status": r["status"],
                               "diferenca": r["difference"], "ausentes": ",".join(r["missing_components"] or []), "avaliado_em": r["available_date"]})
    checks = [c for c in checks if c["controle"] in ("total_income", "continuing_income", "income_tax_discontinued", "income_attribution",
                                                      "balance_totals", "balance_assets_liabilities_equity")]
    checks.sort(key=lambda r: (r["document_id"], r["escopo"], r["ordem"], r["inicio"] or "", r["controle"], r["catalogo"]))
    write_csv(OUT / "simulacao_checks.csv", checks)
    conflicts = [r for r in sim if "conflict" in r["proposta_status"]]

    # ---------------- dependências por formação (linhas das quais o lucro TTM / ativo médio dependem)
    def row_status(company, seq, cons, stmt, code, order, start, end):
        hit = [r for r in A.values() if r["company_id"] == company and r["document_id"] == seq and r["consolidated"] == cons and r["statement_type"] == stmt
               and r["account_code"] == code and r["exercise_order"] == order and r["start_date"] == start and r["end_date"] == end and not r.get("equity_column")]
        assert len(hit) == 1, (company, seq, code, order, start, end, len(hit))
        a = hit[0]
        return last(B[a["canonical_id"]]["treatment_timeline"]), last(a["treatment_timeline"])

    D = "DRE"
    deps = {
        (CVC, "2022-03-31", "112557"): [("112557", D, "3.11", "ÚLTIMO", "2021-01-01", "2021-12-31")],
        (CVC, "2022-06-30", "114651"): [("114651", D, "3.11", "ÚLTIMO", "2022-01-01", "2022-03-31"), ("112557", D, "3.11", "ÚLTIMO", "2021-01-01", "2021-12-31"),
                                        ("114651", D, "3.11", "PENÚLTIMO", "2021-01-01", "2021-03-31")],
        (CVC, "2022-09-30", "119365"): [("119365", D, "3.11", "ÚLTIMO", "2022-01-01", "2022-06-30"), ("112557", D, "3.11", "ÚLTIMO", "2021-01-01", "2021-12-31"),
                                        ("119365", D, "3.11", "PENÚLTIMO", "2021-01-01", "2021-06-30")],
        (CVC, "2022-12-31", "121454"): [("121454", D, "3.11", "ÚLTIMO", "2022-01-01", "2022-09-30"), ("112557", D, "3.11", "ÚLTIMO", "2021-01-01", "2021-12-31"),
                                        ("121454", D, "3.11", "PENÚLTIMO", "2021-01-01", "2021-09-30")],
        (CVC, "2023-03-31", "124434"): [("124434", D, "3.11", "ÚLTIMO", "2022-01-01", "2022-12-31")],
        (CVC, "2023-06-30", "126039"): [("126039", D, "3.11", "ÚLTIMO", "2023-01-01", "2023-03-31"), ("124434", D, "3.11", "ÚLTIMO", "2022-01-01", "2022-12-31"),
                                        ("126039", D, "3.11", "PENÚLTIMO", "2022-01-01", "2022-03-31")],
        (CVC, "2023-09-30", "129812"): [("129812", D, "3.11", "ÚLTIMO", "2023-01-01", "2023-06-30"), ("124434", D, "3.11", "ÚLTIMO", "2022-01-01", "2022-12-31"),
                                        ("129812", D, "3.11", "PENÚLTIMO", "2022-01-01", "2022-06-30")],
        (CVC, "2023-12-31", "131771"): [("131771", D, "3.11", "ÚLTIMO", "2023-01-01", "2023-09-30"), ("124434", D, "3.11", "ÚLTIMO", "2022-01-01", "2022-12-31"),
                                        ("131771", D, "3.11", "PENÚLTIMO", "2022-01-01", "2022-09-30")],
        (PDT, "2025-03-31", "145753"): [("145753", D, "3.11", "ÚLTIMO", "2024-01-01", "2024-12-31"), ("145753", "BPA", "1", "PENÚLTIMO", None, "2023-12-31"),
                                        ("145753", "BPA", "1", "ÚLTIMO", None, "2024-12-31")],
        (PDT, "2025-06-30", "146952"): [("146952", D, "3.11", "ÚLTIMO", "2025-01-01", "2025-03-31"), ("145753", D, "3.11", "ÚLTIMO", "2024-01-01", "2024-12-31"),
                                        ("146952", D, "3.11", "PENÚLTIMO", "2024-01-01", "2024-03-31")],
        (PDT, "2025-09-30", "150645"): [("150645", D, "3.11", "ÚLTIMO", "2025-01-01", "2025-06-30"), ("145753", D, "3.11", "ÚLTIMO", "2024-01-01", "2024-12-31"),
                                        ("150645", D, "3.11", "PENÚLTIMO", "2024-01-01", "2024-06-30")],
        (PDT, "2025-12-31", "152687"): [("152687", D, "3.11", "ÚLTIMO", "2025-01-01", "2025-09-30"), ("145753", D, "3.11", "ÚLTIMO", "2024-01-01", "2024-12-31"),
                                        ("152687", D, "3.11", "PENÚLTIMO", "2024-01-01", "2024-09-30")],
        (PDT, "2026-03-31", "154916"): [("154916", D, "3.11", "ÚLTIMO", "2025-01-01", "2025-12-31"), ("154916", "BPA", "1", "PENÚLTIMO", None, "2024-12-31"),
                                        ("154916", "BPA", "1", "ÚLTIMO", None, "2025-12-31")],
        (PDT, "2026-06-30", "156770"): [("156770", D, "3.11", "ÚLTIMO", "2026-01-01", "2026-03-31"), ("154916", D, "3.11", "ÚLTIMO", "2025-01-01", "2025-12-31"),
                                        ("156770", D, "3.11", "PENÚLTIMO", "2025-01-01", "2025-03-31")],
    }
    dep_rows = []
    for (company, formation, obs), parts in deps.items():
        for seq, stmt, code, order, start, end in parts:
            lb, la = row_status(company, seq, True, stmt, code, order, start, end)
            dep_rows.append({"company_id": company, "data_formacao": formation, "documento_observacao": obs, "document_id": seq, "demonstracao": stmt,
                             "conta": code, "ordem": order, "inicio": start, "fim": end, "v2_status": lb["quality_status"], "v2_valor": lb["analytic_value"],
                             "proposta_status": la["quality_status"], "proposta_valor": la["analytic_value"], "proposta_disponivel_desde": la["available_date"],
                             "disponivel_ate_formacao": la["quality_status"] == "available" and la["available_date"] <= formation})
    write_csv(OUT / "dependencias_formacao.csv", dep_rows)
    write_csv(OUT / "conferencia_cvc.csv", conf_cvc)
    write_csv(OUT / "conferencia_padtec.csv", conf_pdt)
    summary = {"regras_propostas": len(rules), "cvc": sum(r["match"]["company_id"] == CVC for r in rules),
               "padtec": sum(r["match"]["company_id"] == PDT for r in rules), "regras_v2_substituidas": len(removed),
               "catalogo_v3_regras": len(v3["rules"]), "v2_reproduz_congelado": reproduces, "reproducao": reproduction, "conflitos_na_proposta": len(conflicts),
               "linhas_simuladas": source.height,
               "formacoes": {f"{c}|{f}": all(d["disponivel_ate_formacao"] for d in dep_rows if d["company_id"] == c and d["data_formacao"] == f)
                             for (c, f, _) in deps}}
    dump(OUT / "simulacao_resumo.json", summary)
    print(json.dumps(summary, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
