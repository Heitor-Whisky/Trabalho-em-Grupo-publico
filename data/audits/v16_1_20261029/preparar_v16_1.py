"""v16.1: as entradas antigas de equivalência individual restritas à DRE passam a cobrir também as demonstrações de fluxo que o bloco
dos comparativos zerados da v16 anula na mesma janela (decisão do pesquisador de 29/10/2026).

Executar da raiz: python data/audits/v16_1_20261029/preparar_v16_1.py
Motivo: na v16, as regras dos comparativos zerados (catálogo v7) anulam o comparativo consolidado de todas as demonstrações do bloco zerado
(DRE, DFC, DVA, DRA), mas 21 entradas antigas da política de escopo (curadorias E06 e v12, lidas no PDF) cobrem só a DRE. Nos fluxos fora
da entrada, o valor que usava o zero fica NA: o FCO TTM do Sabesp no 1T24 e no 2T24 e o da TIM no 1T23, por exemplo.
Só entram as entradas que seguem o critério da decisão 1 (varrer_comparativos_zerados_v16: acumulado corrente da receita igual nos dois
escopos, atual_igual_b3) e cuja base documental é a primeira consolidação (nenhuma controlada no período comparativo): as 12 de ELIGIBLE,
conferidas uma a uma em 29/10/2026. As outras 9 entradas com a lacuna têm o acumulado corrente diferente nos dois escopos (houve
aquisição no ano corrente) e ficam como estão, para revisão (PENDENCIAS).
Os saldos (BPA, BPP) não entram: o saldo do ano anterior já segue a regra da v14 do saldo individual (correção 7 da v16, marca
ativo_anterior_individual), e uma entrada de equivalência no saldo trocaria o mecanismo das linhas que a correção 7 restaurou.
Saídas nesta pasta:
- scope_policy_v16_1.json: a política v16 com as 12 entradas estendidas (restricted_windows refeitas por preparar_v16._windows sobre os
  blocos zerados de fluxo; restricted_windows_v16 guarda as janelas anteriores; extended_in = "v16.1");
- configs/: as configurações das rodadas da v16 com a política v16.1, a saída em C:/motor_execucoes/v16_1_20261029 e a auditoria final de
  lacunas contra a v16. Catálogo v7, contas candidatas, documentos, controles e configurações das etapas são os da v16;
- preparar_v16_1.json: recibo com as janelas antes e depois e os sha256.
"""
import importlib.util
import json
from pathlib import Path

import polars as pl

ROOT = Path.cwd()
OUT = Path(__file__).resolve().parent
V16 = ROOT / "data/audits/v16_20261028"
SCOPE_V16, SCOPE_V161 = V16 / "scope_policy_v16.json", OUT / "scope_policy_v16_1.json"
EXEC_V16, EXEC = "C:\\motor_execucoes\\v16_20261028", "C:\\motor_execucoes\\v16_1_20261029"
CONFIGS_V16, CONFIGS = V16 / "configs", OUT / "configs"
FLOWS = {"DRE", "DFC_MI", "DFC_MD", "DVA", "DRA"}
# document_id: what the entry's basis says about the comparative window (all first consolidated statements; current year-to-date
# revenue equal in both scopes in the v16 scan)
ELIGIBLE = {
    "64774": "Unipar: DFP 2015 só individual; primeiras demonstrações consolidadas em 31/12/2016 (Indupa)",
    "136948": "Sabesp: ITR 1T23 só individual; a Olímpia iniciou em 11/12/2023",
    "140663": "Sabesp: ITR 2T23 só individual (idem)",
    "10847": "EMAE: Pirapora constituída em 22/12/2010; a DFP 2011 publica 2010 consolidado = individual",
    "12724": "EMAE: idem 10847",
    "68951": "Priner: Priner Locação constituída em 18/03/2016",
    "100058": "TIM: DFP 2019 só individual; FiberCo constituída em dezembro de 2020",
    "125935": "TIM: ITR 1T22 só individual; Cozani adquirida em 20/04/2022",
    "109529": "Pet Center: ITR 3T20 só individual; primeiras aquisições depois de 30/06/2021",
    "113174": "Pet Center: DFP 2020 só individual; idem",
    "98612": "Méliuz: DFP 2019 só individual; Gana consolidada desde 22/08/2020",
    "102488": "Méliuz: DFP 2019 só individual; nota 2.1: sem controladas em 2019",
}


def _load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def scope_policy():
    from marketdata.analytics.scope_policy import ScopePolicy
    from marketdata.utils.files import compute_file_sha256
    P16 = _load("preparar_v16", V16 / "preparar_v16.py")
    scan = _load("varrer_comparativos_zerados_v16", V16 / "varrer_comparativos_zerados_v16.py")
    table = pl.read_csv(V16 / "comparativos_zerados_v16.csv", infer_schema_length=0)
    equal = {r["document_id"] for r in table.iter_rows(named=True) if r["atual_igual_b3"] == "true"}
    if not set(ELIGIBLE) <= equal:
        raise ValueError(f"documento sem acumulado corrente igual nos dois escopos: {sorted(set(ELIGIBLE) - equal)}")
    scope = json.loads(SCOPE_V16.read_text("utf8"))
    rows = scan.released_rows(set(ELIGIBLE))
    blocks = scan.zero_blocks(rows)
    blocks = blocks.filter(pl.col("statement_type").is_in(sorted(FLOWS)))
    receipt, entries, seen = {}, [], set()
    for e in scope["operand_level_individual_equivalent"]:
        doc = e["document_key"].split("|")[-1]
        if doc not in ELIGIBLE:
            entries.append(e)
            continue
        if e.get("equivalence") != "equivalente" or doc in seen:
            raise ValueError(f"{doc}: entrada não equivalente ou repetida")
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
        entries.append(e | {"restricted_windows": new, "restricted_windows_v16": e["restricted_windows"], "extended_in": "v16.1",
                            "extension_basis": "v16.1 (pesquisador, 29/10/2026): a mesma evidência documental (primeira consolidação, sem "
                                               "controlada no período comparativo) vale para todas as demonstrações de fluxo da janela; "
                                               f"{ELIGIBLE[doc]}"})
        receipt[doc] = {"companhia": e["company_id"], "acrescentadas": {k: v for k, v in added.items() if v}}
    if seen != set(ELIGIBLE):
        raise ValueError(f"entradas não encontradas: {sorted(set(ELIGIBLE) - seen)}")
    out = scope | {"version": scope["version"] + "+v16.1-20261029", "operand_level_individual_equivalent": entries}
    SCOPE_V161.write_text(json.dumps(out, ensure_ascii=False, indent=2), encoding="utf8")
    ScopePolicy.load(SCOPE_V161)
    return {"entradas_estendidas": receipt, "sha256_v16": compute_file_sha256(SCOPE_V16), "sha256_v16_1": compute_file_sha256(SCOPE_V161)}


def configs():
    """The v16 run configurations with the v16.1 scope policy, the v16.1 output and the final gap audit against v16. Every other string
    stays; the check below fails if anything else changes."""
    replacements = {str(SCOPE_V16): str(SCOPE_V161), EXEC_V16: EXEC,
                    str(ROOT / "data/audits/v15_1_20261026/pit/lacunas_final/celulas.parquet"): str(V16 / "pit/lacunas_final/celulas.parquet")}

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
    for path in sorted(CONFIGS_V16.glob("*_v16*.json")):
        if "piloto" in path.name:
            continue
        cfg = json.loads(path.read_text("utf8"))
        new = rewrite(cfg)
        a, b = json.dumps(cfg, ensure_ascii=False), json.dumps(new, ensure_ascii=False)
        if a == b:
            raise ValueError(f"{path.name}: nada mudou")
        target = CONFIGS / path.name.replace("_v16", "_v16_1")
        target.write_text(json.dumps(new, ensure_ascii=False, indent=2), encoding="utf8")
        done[path.name] = target.name
    texts = {p.name: p.read_text("utf8") for p in CONFIGS.glob("*.json")}
    if any("v16_20261028\\\\scope_policy_v16.json" in t or "motor_execucoes\\\\v16_20261028" in t for t in texts.values()):
        raise ValueError("configuração v16.1 ainda aponta para a política ou a saída da v16")
    return done


if __name__ == "__main__":
    receipt = {"politica_de_escopo": scope_policy(), "configuracoes": configs()}
    (OUT / "preparar_v16_1.json").write_text(json.dumps(receipt, ensure_ascii=False, indent=2), encoding="utf8")
    print(json.dumps(receipt, ensure_ascii=False)[:3000])
