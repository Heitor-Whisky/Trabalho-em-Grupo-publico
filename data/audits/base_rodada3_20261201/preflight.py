"""Passo 1: as pré-condições da cadeia, antes de qualquer rodada. Os outros passos exigem um preflight.json aprovado e atual (comum.approved_preflight: o recibo da rodada3,
as regras, as versões retiradas, o catálogo, comum.py, este arquivo e as decisões têm de ter o sha256 de quando ele aprovou).

Executar da raiz: python data/audits/base_rodada3_20261201/preflight.py
O que se confere, e por quê:
- o recibo da rodada3 (data/live/rodada3/release.json): o anterior é o bloco8_3 (a base vigente foi feita sobre o painel dele), os arquivos que a cadeia lê (painel, documentos,
  linhagem, mudanças contra o bloco8_3) têm o sha256 registrado, as três regras têm o sha256 dos arquivos de data/live/regras_release, as versões retiradas são as de
  data/live/versoes_fora.json, a única companhia com entrada nova é a Smart Fit e nenhuma andou pelo corte do reapresentado (outra causa que esta cadeia não aceita), e o
  mercado é o do bloco8_3 (a base guarda as datas de mercado da auditoria);
- o catálogo vivo tem rodada3 como latest, e o rótulo do release novo (rodada3_base) ainda está livre;
- a rodada da rodada3 no PC (C:/motor_execucoes/vivo_rodada3), de onde as camadas e as classes leem o que o release não publica: a trilha completa
  (pit/reintegrado/analytical_long.parquet, com calculation_json), configs/run_pit.json e as contas candidatas das etapas basic, legacy e current que ele cita, os documentos
  da rodada (o documentos.parquet publicado é cópia deles), e da publicação: fontes_mudadas.parquet (as células da linhagem que mudaram, que rules.summary_changes lê),
  reescritas_por_regra.parquet e gate_pit_no_rewrite.json (aprovado contra o bloco8_3);
- os protegidos têm o sha256 conhecido: o painel do bloco8_3 e a base_principal da viva_20261125_auditoria.
Saída: preflight.json nesta pasta (um anterior nunca sobrevive a esta execução, salvo depois de copiar.py ou do release rodada3_base: então o script para antes de apagar).
"""
import json
import sys
from pathlib import Path

from comum import (CATALOG, CHANGES, DOCUMENTS, FORMATION, GATE, LINEAGE, NEW_BASE, NEW_RELEASE_LABEL, O, OLD_LABEL, OLD_RELEASE, PANEL, PROTECTED, REWRITES, ROOT, RUN,
                   RUN_BASE, RUN_PIT, SMARTFIT, SOURCES_CHANGED, STAGES, TRAIL, VERSIONS, decisions, guard_published, load_rules, norm, preflight_identity, read_json,
                   receipt, rel, sha, withdrawn, write_json)


def check(results: dict, name: str, ok: bool, **detail) -> bool:
    results[name] = {"ok": bool(ok), **detail}
    return bool(ok)


def main():
    guard_published()  # depois do release rodada3_base o preflight nunca mais aprova: não se apaga o que aprovou a base publicada
    out = O / "preflight.json"
    out.unlink(missing_ok=True)
    before = preflight_identity()
    r, res = receipt(), {}
    check(res, "decisoes", True, **decisions())
    check(res, "anterior", r.get("anterior") == OLD_LABEL, anterior=r.get("anterior"))
    recorded = r.get("sha256") or {}
    files = {p.name: p for p in (PANEL, DOCUMENTS, LINEAGE, CHANGES)}
    digests = {n: sha(p) if p.exists() else None for n, p in files.items()}
    check(res, "arquivos_da_rodada3", all(digests[n] is not None and digests[n] == recorded.get(n) for n in files),
          sha256=digests, registrado={n: recorded.get(n) for n in files})
    try:
        rules = load_rules(r)
        check(res, "regras", True, regras=[{"id": x["id"], "sha256": x["sha256"]} for x in rules])
    except SystemExit as error:
        check(res, "regras", False, erro=str(error))
    versions = sorted((r.get("versoes_fora") or {}).get("versoes") or [])
    expected = sorted(e["document_key"] for e in withdrawn())
    check(res, "versoes_fora", versions == expected, recibo=versions, arquivo=expected, arquivo_sha256=sha(VERSIONS))
    check(res, "entrada_nova", list(r.get("companhias_com_entrada_nova") or []) == [SMARTFIT], companhias=r.get("companhias_com_entrada_nova"))
    check(res, "corte_do_reapresentado", not r.get("companhias_pelo_corte"), companhias_pelo_corte=r.get("companhias_pelo_corte"))
    old = read_json(OLD_RELEASE / "release.json")
    check(res, "mercado", r.get("mercado") == old.get("mercado") and r.get("mercado_de") == old.get("mercado_de"), mercado_de=r.get("mercado_de"),
          mercado_de_bloco8_3=old.get("mercado_de"))
    catalog = read_json(CATALOG)
    check(res, "catalogo", catalog.get("latest") == "rodada3" and "rodada3" in catalog.get("releases", {}) and NEW_RELEASE_LABEL not in catalog.get("releases", {})
          and not (ROOT / "data/live" / NEW_RELEASE_LABEL).exists(), latest=catalog.get("latest"))
    check(res, "rodada", norm(r.get("rodada", "")) == norm(RUN), rodada=r.get("rodada"))
    run_files = {"trilha": TRAIL, "run_pit": RUN_PIT, "fontes_mudadas": SOURCES_CHANGED, "reescritas_por_regra": REWRITES, "gate": GATE}
    present = {k: p.exists() for k, p in run_files.items()}
    accounts, run_documents = {}, None
    if RUN_PIT.exists():
        pit = read_json(RUN_PIT)
        stages = {s["name"]: s["accounts"] for s in pit.get("stages", [])}
        accounts = {s: {"caminho": stages.get(s), "existe": bool(stages.get(s)) and Path(stages[s]).exists()} for s in STAGES}
        run_documents = pit.get("documents")
    check(res, "pasta_da_rodada", all(present.values()) and accounts and all(a["existe"] for a in accounts.values()), arquivos=present, contas=accounts)
    same_documents = bool(run_documents) and norm(run_documents) == norm(r.get("documentos_da_rodada", "")) and Path(run_documents).exists() \
        and sha(run_documents) == digests.get(DOCUMENTS.name)
    check(res, "documentos_da_rodada", same_documents, run_pit=run_documents, recibo=r.get("documentos_da_rodada"))
    gate = read_json(GATE) if GATE.exists() else {}
    check(res, "gate_pit_no_rewrite", bool(gate.get("ok")) and gate.get("contra") == f"release {OLD_LABEL}", contra=gate.get("contra"),
          reescritas_por_regra=gate.get("reescritas_por_regra"), reescritas_versoes_fora=gate.get("reescritas_versoes_fora"))
    protected = {k: sha(ROOT / k) if (ROOT / k).exists() else None for k in PROTECTED}
    old_recorded = (old.get("sha256") or {}).get("painel_fundamentos.parquet")
    check(res, "protegidos", protected == PROTECTED and old_recorded == PROTECTED["data/live/bloco8_3/painel_fundamentos.parquet"], sha256=protected,
          painel_no_recibo_bloco8_3=old_recorded)
    res["pastas_novas"] = {"informativo": True, **{rel(p): p.exists() for p in (FORMATION, RUN_BASE, NEW_BASE)}}
    if preflight_identity() != before:
        raise SystemExit("um arquivo conferido mudou durante o preflight: rode de novo")
    ok = all(v["ok"] for k, v in res.items() if k != "pastas_novas")
    result = {"tudo_ok": ok, "checagens": res, "identidade": before}
    write_json(out, result)
    print(json.dumps({"tudo_ok": ok, "reprovadas": [k for k, v in res.items() if k != "pastas_novas" and not v["ok"]]}, ensure_ascii=False))
    if not ok:
        sys.exit("pré-condição reprovada (preflight.json)")


if __name__ == "__main__":
    main()
