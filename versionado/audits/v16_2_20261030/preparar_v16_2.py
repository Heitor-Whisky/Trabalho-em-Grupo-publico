"""v16.2: das 9 entradas antigas de equivalência individual restritas à DRE que a v16.1 não estendeu (PENDENCIAS §4), as 7 cujo ano
comparativo só tem demonstrações individuais passam a cobrir também os fluxos (e a DRE acumulada) dos blocos zerados da mesma janela; e
o ITR 1T16 da Raia Drogasil (55338), que não tinha entrada, ganha uma, com a mesma evidência (decisão do pesquisador de 30/10/2026).

Executar da raiz: python data/audits/v16_2_20261030/preparar_v16_2.py
Medição antes da decisão (piloto do PIT das 6 companhias com todas as 9 estendidas, contra o PIT da v16.1): só a Raia 60212 muda a base
(linha formada em 31/12/2016); as outras recuperam no painel as comparações do FCO com o ano anterior. A conferência documental
(conferir_ano_comparativo_v16_2.py, conferencia_ano_comparativo_v16_2.json) separou:
- EXTEND (7): os documentos do ano comparativo publicados pela companhia têm só o individual em todas as demonstrações de fluxo, então
  o comparativo consolidado não apresentado é o próprio individual, como a entrada já reconhecia para a DRE;
- fora (2): TIM 123456 (os ITR 2021 publicam os dois escopos e as subcontas do DFC diferem, FiberCo; o 4T21 não é conferível) e Sendas
  99878 (nenhum documento de 2018 no acervo). Ficam NA, como ausência justificada.
NEW (1): Raia 55338. Consolidação desde 01/10/2015 (4Bio), os três ITR de 2015 só individuais, o comparativo consolidado do 1T15 zerado
(pacote do RAD em escopo_raia/, lido no PDF). O acumulado corrente difere nos dois escopos (por isso a v16 não criou a entrada
mecânica), mas a diferença é do ano corrente e não alcança o comparativo.
Saídas nesta pasta:
- scope_policy_v16_2.json: a política v16.1 com as 7 entradas estendidas (restricted_windows refeitas por preparar_v16._windows sobre os
  blocos zerados de fluxo e da DRE; restricted_windows_v16_1 guarda as anteriores; extended_in = "v16.2") e a entrada nova;
- configs/: as configurações das rodadas da v16.1 com a política v16.2, a saída em C:/motor_execucoes/v16_2_20261030 e a auditoria final
  de lacunas contra a v16.1;
- preparar_v16_2.json: recibo com as janelas antes e depois e os sha256.
"""
import importlib.util
import json
from pathlib import Path

import polars as pl

ROOT = Path.cwd()
OUT = Path(__file__).resolve().parent
V16, V161 = ROOT / "data/audits/v16_20261028", ROOT / "data/audits/v16_1_20261029"
SCOPE_V161, SCOPE_V162 = V161 / "scope_policy_v16_1.json", OUT / "scope_policy_v16_2.json"
EXEC_V161, EXEC = "C:\\motor_execucoes\\v16_1_20261029", "C:\\motor_execucoes\\v16_2_20261030"
CONFIGS_V161, CONFIGS = V161 / "configs", OUT / "configs"
SOURCES = OUT / "escopo_raia"
FLOWS = {"DRE", "DFC_MI", "DFC_MD", "DVA", "DRA"}
RAIA = "BR_CVM_005258"
# document_id: the comparative-year documents of the company, all individual-only in every flow statement (conferencia_ano_comparativo)
EXTEND = {
    "60212": "Raia: ITR 3T15 (51182) só individual; consolidação desde 01/10/2015 (4Bio); nota 2, p.40 do ITR 3T16: DFC e DVA consolidados "
             "desde a aquisição em outubro de 2015",
    "58482": "Raia: ITR 2T15 (49342) só individual; idem 60212",
    "67276": "Locamerica: ITR 2T16 (58680) só individual; consolidação desde 11/05/2017 (Auto Ricci)",
    "69260": "Locamerica: ITR 3T16 (60190) só individual; idem 67276",
    "72888": "Locamerica: DFP 2016 (62479 e 65995) só individual; idem 67276",
    "102392": "Bemobi: DFP 2019 (97790) só individual; aquisições a partir de 30/09/2020",
    "124603": "Boa Safra: DFP 2021 (113184 e 113253) só individual; consolidado só em 2022",
}
NOT_EXTENDED = {
    "123456": "TIM: os ITR 2021 publicam os dois escopos e as subcontas do DFC diferem (FiberCo/I-Systems; totais 6.01 a 6.05 iguais até o 9M21); "
              "a venda de 51% da FiberCo no 4T21 não é conferível (DFP 2021 só individual)",
    "99878": "Sendas: nenhum documento de 2018 no acervo; a equivalência dos fluxos dependeria só da nota da DFP 2019",
}
NEW = {
    "55338": dict(
        basis="ITR 1T15 (46215) só individual; consolidação desde 01/10/2015 (aquisição de 55% da 4Bio); comparativo consolidado do 1T15 "
              "zerado em todas as demonstrações de fluxo; o individual do mesmo documento é o original do ITR 1T15",
        location="Notas: p.38 nota 1: 'Em 1º de outubro de 2015, a Companhia adquiriu o controle da 4Bio Medicamentos S.A.'; p.39 nota 2: o "
                 "resultado, o DFC e a DVA consolidados contemplam 3 meses de operação da Companhia e da Controlada; release p.22: 'A partir "
                 "do 4T15, nossas demonstrações financeiras passaram a ser consolidadas'. Formulário: p.18 DFs Consolidadas/DFC, coluna "
                 "01/01/2015 a 31/03/2015 zerada; p.9 DFs Individuais/DFC com o 1T15",
        alert="aquisição da 4Bio em 10/2015"),
}


def _load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def _sources():
    from marketdata.utils.files import compute_file_sha256
    entries = {Path(e["arquivo"]).stem: e for e in json.loads((SOURCES / "fontes.json").read_text("utf8"))}
    for doc, e in entries.items():
        if compute_file_sha256(SOURCES / e["arquivo"]) != e["sha256"]:
            raise ValueError(f"pacote {doc} com sha256 diferente do registrado")
    return entries


def scope_policy():
    from marketdata.analytics.scope_policy import ScopePolicy
    from marketdata.utils.files import compute_file_sha256
    P16 = _load("preparar_v16", V16 / "preparar_v16.py")
    scan = _load("varrer_comparativos_zerados_v16", V16 / "varrer_comparativos_zerados_v16.py")
    sources = _sources()
    scope = json.loads(SCOPE_V161.read_text("utf8"))
    rows = scan.released_rows(set(EXTEND) | set(NEW))
    blocks = scan.zero_blocks(rows).filter(pl.col("statement_type").is_in(sorted(FLOWS)))
    receipt, entries, seen = {"estendidas": {}, "novas": {}, "nao_estendidas": NOT_EXTENDED}, [], set()
    existing = {e["document_key"].split("|")[-1] for e in scope["operand_level_individual_equivalent"]}
    if set(NEW) & existing:
        raise ValueError(f"entrada nova já existe: {sorted(set(NEW) & existing)}")
    for e in scope["operand_level_individual_equivalent"]:
        doc = e["document_key"].split("|")[-1]
        if doc not in EXTEND:
            entries.append(e)
            continue
        if e.get("equivalence") != "equivalente" or doc in seen or e.get("extended_in"):
            raise ValueError(f"{doc}: entrada não equivalente, repetida ou já estendida")
        seen.add(doc)
        new = P16._windows(blocks.filter(pl.col("document_id") == doc), rows.filter(pl.col("document_id") == doc))
        before = {(w["start_date"], w["end_date"]): dict(s.split(":") for s in w["statements"].split(",")) for w in e["restricted_windows"]}
        after = {(w["start_date"], w["end_date"]): dict(s.split(":") for s in w["statements"].split(",")) for w in new}
        for win, sts in before.items():  # the old statements stay, with the same consolidated counts
            if any(after.get(win, {}).get(s) != n for s, n in sts.items()):
                raise ValueError(f"{doc} {win}: a janela nova não contém a anterior {sts} -> {after.get(win)}")
        added = {f"{w[0]}..{w[1]}": sorted(set(after[w]) - set(before.get(w, {}))) for w in after}
        if not any(added.values()):
            raise ValueError(f"{doc}: nada a estender")
        extra = {}
        if doc in sources:  # the RAD package read in v16.2 joins the evidence
            extra = {"evidence": e["evidence"] | {"local_package_v16_2": (SOURCES / sources[doc]["arquivo"]).relative_to(ROOT).as_posix(),
                                                  "local_package_v16_2_sha256": sources[doc]["sha256"],
                                                  "source_location_v16_2": "Notas: p.39 nota 1 (controle da 4Bio desde 01/10/2015); p.40 nota 2: 'o resultado, as "
                                                                           "demonstrações do fluxo de caixa e as demonstrações do valor adicionado consolidados, "
                                                                           "contemplam o período de três e nove meses de operação da Companhia e de sua Controlada, "
                                                                           "desde a aquisição em Outubro de 2015'. Formulário: p.19 DFs Consolidadas/DFC, coluna "
                                                                           "01/01/2015 a 30/09/2015 zerada"}}
        entries.append(e | {"restricted_windows": new, "restricted_windows_v16_1": e["restricted_windows"], "extended_in": "v16.2",
                            "extension_basis": "v16.2 (pesquisador, 30/10/2026): os documentos do ano comparativo publicados pela companhia têm "
                                               "só o individual em todas as demonstrações de fluxo, então o comparativo consolidado não "
                                               f"apresentado é o próprio individual; {EXTEND[doc]}"} | extra)
        receipt["estendidas"][doc] = {"companhia": e["company_id"], "acrescentadas": {k: v for k, v in added.items() if v}}
    if seen != set(EXTEND):
        raise ValueError(f"entradas não encontradas: {sorted(set(EXTEND) - seen)}")
    released = {r["document_id"]: r for r in rows.select("document_id", "company_id", "document_type", "reference_date", "filing_version")
                .unique("document_id").iter_rows(named=True)}
    for doc, info in NEW.items():
        meta, src = released[doc], sources[doc]
        b = blocks.filter(pl.col("document_id") == doc)
        if meta["company_id"] != RAIA or not b.filter(pl.col("statement_type") == "DFC_MI").height:
            raise ValueError(f"{doc}: companhia diferente ou sem bloco zerado do DFC")
        windows = P16._windows(b, rows.filter(pl.col("document_id") == doc))
        key = "|".join([RAIA, meta["document_type"], str(meta["reference_date"])[:10], str(meta["filing_version"]), doc])
        entries.append({"document_key": key, "company_id": RAIA, "empresa": "Raia Drogasil S.A.", "restricted_windows": windows,
                        "equivalence": "equivalente", "basis": info["basis"], "comparability_alert": info["alert"],
                        "evidence_available_date": src["data_disponibilidade"], "created_in": "v16.2",
                        "evidence": {"rules": "data/audits/v16_20261028/documentary_control_rules_v7.json (MECHANICAL_ZERO_COMPARATIVE_55338_*)",
                                     "source_url": src["url"], "source_sha256": src["sha256"], "source_location": info["location"],
                                     "local_package": (SOURCES / src["arquivo"]).relative_to(ROOT).as_posix(),
                                     "mechanical": "dados abertos da CVM: blocos consolidados do penúltimo exercício todo zerados com o individual "
                                                   f"não zerado ({'; '.join(w['statements'] for w in windows)})"}})
        receipt["novas"][doc] = {"companhia": RAIA, "document_key": key, "janelas": windows}
    out = scope | {"version": scope["version"] + "+v16.2-20261030", "operand_level_individual_equivalent": entries}
    SCOPE_V162.write_text(json.dumps(out, ensure_ascii=False, indent=2), encoding="utf8")
    ScopePolicy.load(SCOPE_V162)
    return receipt | {"sha256_v16_1": compute_file_sha256(SCOPE_V161), "sha256_v16_2": compute_file_sha256(SCOPE_V162)}


def configs():
    """The v16.1 run configurations with the v16.2 scope policy, the v16.2 output and the final gap audit against v16.1. Every other string
    stays; the check below fails if anything else changes."""
    replacements = {str(SCOPE_V161): str(SCOPE_V162), EXEC_V161: EXEC,
                    str(V16 / "pit/lacunas_final/celulas.parquet"): str(V161 / "pit/lacunas_final/celulas.parquet")}

    def rewrite(x):
        if isinstance(x, dict):
            return {k: rewrite(v) for k, v in x.items()}
        if isinstance(x, list):
            return [rewrite(v) for v in x]
        if isinstance(x, str):
            for a, b in replacements.items():
                if x == a or x.startswith(a + "\\"):
                    return b + x[len(a):]
        return x

    CONFIGS.mkdir(exist_ok=True)
    done = {}
    for path in sorted(CONFIGS_V161.glob("*_v16_1*.json")):
        if "piloto" in path.name:
            continue
        cfg = json.loads(path.read_text("utf8"))
        new = rewrite(cfg)
        a, b = json.dumps(cfg, ensure_ascii=False), json.dumps(new, ensure_ascii=False)
        if a == b:
            raise ValueError(f"{path.name}: nada mudou")
        target = CONFIGS / path.name.replace("_v16_1", "_v16_2")
        target.write_text(json.dumps(new, ensure_ascii=False, indent=2), encoding="utf8")
        done[path.name] = target.name
    texts = {p.name: p.read_text("utf8") for p in CONFIGS.glob("*.json")}
    if any("scope_policy_v16_1.json" in t or "motor_execucoes\\\\v16_1_20261029" in t or "v16_20261028\\\\pit\\\\lacunas_final" in t
           for t in texts.values()):
        raise ValueError("configuração v16.2 ainda aponta para a política, a saída ou as lacunas anteriores")
    return done


if __name__ == "__main__":
    receipt = {"politica_de_escopo": scope_policy(), "configuracoes": configs()}
    (OUT / "preparar_v16_2.json").write_text(json.dumps(receipt, ensure_ascii=False, indent=2), encoding="utf8")
    print(json.dumps(receipt, ensure_ascii=False)[:3000])
