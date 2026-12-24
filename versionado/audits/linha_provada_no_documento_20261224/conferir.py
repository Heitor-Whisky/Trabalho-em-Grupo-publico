"""python conferir.py <pasta com os zips itr/dfp_cia_aberta_AAAA.zip da CVM>: a prova da linha 6.02.11 da 002429 e o efeito da chave.

Grava fechamento.csv (em cada documento, o total 6.02 contra a soma das linhas mostradas) e celulas.csv (cada variável do motor que muda com a
chave, nas duas visões, de 03/2014 a 12/2018). Roda da raiz do repositório."""
import csv
import io
import json
import sys
import zipfile
from decimal import Decimal
from pathlib import Path

from marketdata.analytics.advanced_indicators import AdvancedIndicators
from marketdata.analytics.comparability_policy import ComparabilityPolicy
from marketdata.analytics.knowledge_quarters import KnowledgeQuarters

CIA, LINHA, ANOS = "BR_CVM_002429", "6.02.11", range(2013, 2020)
AQUI, RAIZ = Path(__file__).parent, Path(__file__).resolve().parents[3]


def tabela(pasta, nome, ano, arquivo):
    caminho = Path(pasta) / f"{nome}_cia_aberta_{ano}.zip"
    with zipfile.ZipFile(caminho) as z:
        for n in z.namelist():
            if n.startswith(f"{nome}_cia_aberta_{arquivo}") and n.endswith(f"_{ano}.csv"):
                with z.open(n) as f:
                    yield from (r for r in csv.DictReader(io.TextIOWrapper(f, "latin1"), delimiter=";") if r["CD_CVM"].zfill(6) == CIA[-6:])


def ler(pasta):
    documentos, linhas = {}, []
    for ano in ANOS:
        for nome in ("dfp", "itr"):
            for r in tabela(pasta, nome, ano, f"{ano}"):
                chave = f"{r['DT_REFER']}|{r['VERSAO']}"
                documentos[chave] = {"document_key": chave, "company_id": CIA, "reference_date": r["DT_REFER"], "document_type": nome.upper(),
                                     "filing_date": r["DT_RECEB"], "filing_version": int(r["VERSAO"]), "has_original": True, "id_rad": r["ID_DOC"]}
            for s in ("BPA", "BPP", "DRE", "DVA", "DFC_MI"):
                for r in tabela(pasta, nome, ano, f"{s}_con"):
                    d = documentos[f"{r['DT_REFER']}|{r['VERSAO']}"]
                    linhas.append({k: v for k, v in d.items() if k != "has_original"} | {
                        "document_id": d["document_key"], "statement_type": s, "account_code": r["CD_CONTA"], "account_name": r["DS_CONTA"], "consolidated": True,
                        "currency": "REAL", "scale": r["ESCALA_MOEDA"], "quality_status": "available", "analytic_value": Decimal(r["VL_CONTA"]) * (1000 if r["ESCALA_MOEDA"] == "MIL" else 1),
                        "start_date": r.get("DT_INI_EXERC") or None, "end_date": r["DT_FIM_EXERC"],
                        "canonical_id": "|".join((d["document_key"], s, r["CD_CONTA"], r.get("DT_INI_EXERC") or "", r["DT_FIM_EXERC"]))})
    return list(documentos.values()), linhas


def gravar(nome, linhas):
    with open(AQUI / nome, "w", encoding="utf8", newline="") as f:
        w = csv.DictWriter(f, list(linhas[0]), lineterminator="\n")
        w.writeheader()
        w.writerows(linhas)


def fechamento(documentos, linhas):
    out = []
    for d in sorted(documentos, key=lambda d: d["reference_date"]):
        if not "2015-01-01" <= d["reference_date"] <= "2017-03-31":
            continue
        dele = [r for r in linhas if r["document_key"] == d["document_key"] and r["account_code"].startswith("6.02")]
        for fim in sorted({r["end_date"] for r in dele}):
            v = {r["account_code"]: r["analytic_value"] for r in dele if r["end_date"] == fim}
            total = v.pop("6.02")
            assert all(k.count(".") == 2 for k in v)
            out.append({"documento": d["document_type"], "referencia": d["reference_date"], "id_rad": d["id_rad"], "entregue_em": d["filing_date"], "acumulado_ate": fim,
                        "total_6_02": f"{total:.0f}", "soma_das_linhas": f"{sum(v.values()):.0f}", "diferenca": f"{total - sum(v.values()):.0f}",
                        "linha_6_02_11": f"{v[LINHA]:.0f}" if LINHA in v else "não mostrada"})
    return out


def celulas(documentos, linhas):
    com = json.loads((RAIZ / "versionado/live/dicionario_rodada6.json").read_text("utf8"))
    for k in ("disclosed_ebitda_judge", "disclosed_ebitda_last_resort"):  # o catálogo do EBITDA divulgado só existe no PC
        com.pop(k)
    sem = json.loads(json.dumps(com))
    sem["latest_document_lines"]["lines_only_before"].pop("capex_extended_items")
    politica = ComparabilityPolicy.load(RAIZ / "versionado/insumos/motor/policy_B_scale4.json")
    ultimo, out, lidas = max(documentos, key=lambda d: d["filing_date"]), [], 0
    for visao in ("pit", "restated"):
        for d in sorted(documentos, key=lambda d: d["reference_date"]):
            fim = d["reference_date"]
            if not "2014-03-31" <= fim <= "2018-12-31":
                continue
            obs = d if visao == "pit" else d | {"vintage_mode": "latest_known", "filing_date": ultimo["filing_date"]}
            a, b = (AdvancedIndicators(KnowledgeQuarters(linhas, documentos, obs, comparability_policy=politica), dic).calculate(fim) for dic in (sem, com))
            assert a.keys() == b.keys()
            lidas += len(a)
            for k in a:
                if a[k].value != b[k].value or a[k].reasons != b[k].reasons:
                    out.append({"visao": visao, "company_id": CIA, "reference_date": fim, "variable": k, **{n: "" if c.value is None else f"{c.value:.0f}" for n, c in (("antes", a[k]), ("depois", b[k]))}})
    print(lidas, "variáveis comparadas;", len(out), "mudam")
    return out


if __name__ == "__main__":
    documentos, linhas = ler(sys.argv[1])
    gravar("fechamento.csv", fechamento(documentos, linhas))
    gravar("celulas.csv", celulas(documentos, linhas))
