"""v11: catálogos v3 de regras documentais (controles contábeis e metadados de período), a partir dos temas verificados.

Executar da raiz: python data/audits/v11_20261004/montar_catalogos.py
- Controles: documentary_control_rules_v3.json = v2 (data/audits/heranca_escopo_final_B_20260926/documentary_control_rules_v2.json)
  sem as regras substituídas, mais as regras propostas e verificadas dos temas E05 (CVC e Padtec) e E07 (lucros nulos).
  v11_changed_companies lista as companhias cujas regras mudaram: o passo 'anexos' de preparar_v11.py recalcula os
  controles delas com o v3, depois de provar que o v2 reproduz os controles congelados.
- Metadados de período: documentary_metadata_v3.json = v2 da v10b (data/audits/v10b_20260930/documentary_metadata_v2.json) mais as
  regras de período do E07 (e, quando verificadas, as do E06). O motor as aplica no corte de cada observação.
Só entram itens com veredito confirmado/corrigido e decisão final 'corrigir' no verificacao.json do tema; o restante fica
registrado como limitação no tema. Nada é editado nos catálogos v2.
"""
import json
from pathlib import Path

from marketdata.utils.files import compute_file_sha256

ROOT = Path.cwd()
O = Path(__file__).resolve().parent
EV = ROOT / "data/audits/revisao_v11_20261004/evidencias"
CONTROLS_V2 = ROOT / "data/audits/heranca_escopo_final_B_20260926/documentary_control_rules_v2.json"
METADATA_V2 = ROOT / "data/audits/v10b_20260930/documentary_metadata_v2.json"


def verified(theme):
    v = json.loads((EV / theme / "verificacao.json").read_text("utf8"))
    bad = [i["id"] for i in v["itens"] if i["veredito"] == "refutado" and i["decisao_final"] == "corrigir"]
    if bad:
        raise SystemExit(f"{theme}: item refutado marcado para corrigir: {bad}")
    return v


def main():
    v2 = json.loads(CONTROLS_V2.read_text("utf8"))
    e05 = json.loads((EV / "E05_cvc_padtec/regras_propostas.json").read_text("utf8"))
    e07 = json.loads((EV / "E07_lucros_nulos/regras_propostas.json").read_text("utf8"))
    verified("E05_cvc_padtec"); verified("E07_lucros_nulos")
    superseded = {x["rule_id"] if isinstance(x, dict) else x for x in e05.get("supersedes_rule_ids", [])} | {r for x in e07["rules"] for r in (x.get("substitui_rule_id") or [])}
    by_id = {r["rule_id"]: r for r in v2["rules"]}
    missing = sorted(superseded - set(by_id))
    if missing:
        raise SystemExit(f"regras a substituir que não existem no v2: {missing[:5]}")
    new_rules = e05["rules"] + e07["rules"]
    ids = [r["rule_id"] for r in new_rules]
    if len(ids) != len(set(ids)) or set(ids) & (set(by_id) - superseded):
        raise SystemExit("regra nova com identificador repetido")
    changed = sorted({r["match"]["company_id"] for r in new_rules} | {by_id[i]["match"]["company_id"] for i in superseded})
    v3 = {**{k: v for k, v in v2.items() if k != "rules"}, "version": v2["version"] + "+v11-revisao",
          "rules": [r for r in v2["rules"] if r["rule_id"] not in superseded] + new_rules,
          "v11_changed_companies": changed, "v11_superseded_rule_ids": sorted(superseded),
          "v11_sources": {"E05_cvc_padtec": len(e05["rules"]), "E07_lucros_nulos": len(e07["rules"])},
          "v11_base_catalog": {"path": str(CONTROLS_V2.relative_to(ROOT)), "sha256": compute_file_sha256(CONTROLS_V2), "rules": len(v2["rules"])}}
    (O / "documentary_control_rules_v3.json").write_text(json.dumps(v3, ensure_ascii=False, indent=1), encoding="utf8")
    m2 = json.loads(METADATA_V2.read_text("utf8"))
    meta_new = json.loads((EV / "E07_lucros_nulos/regras_metadados_propostas.json").read_text("utf8"))["rules"]
    extra = EV / "E06_escopo_tenda_rni_schulz/regras_metadados_v11.json"
    if extra.exists() and (EV / "E06_escopo_tenda_rni_schulz/verificacao.json").exists():
        meta_new = meta_new + json.loads(extra.read_text("utf8"))["rules"]
    mids = [r["rule_id"] for r in meta_new]
    if len(mids) != len(set(mids)) or set(mids) & {r["rule_id"] for r in m2["rules"]}:
        raise SystemExit("regra de metadado com identificador repetido")
    m3 = {"schema_version": m2["schema_version"], "version": m2["version"] + "+v11-revisao", "rules": m2["rules"] + meta_new}
    (O / "documentary_metadata_v3.json").write_text(json.dumps(m3, ensure_ascii=False, indent=1), encoding="utf8")
    from marketdata.services.documentary_metadata import DocumentaryMetadata
    DocumentaryMetadata(O / "documentary_metadata_v3.json")  # validates every rule and its evidence hash
    scope = scope_policy()
    print(json.dumps({"controles": {"v2": len(v2["rules"]), "substituidas": len(superseded), "novas": len(new_rules), "v3": len(v3["rules"]),
                                    "companhias_alteradas": changed},
                      "metadados": {"v2": len(m2["rules"]), "novas": len(meta_new), "v3": len(m3["rules"])},
                      "escopo": {"versao": scope["version"], "ausencia_documentada": len(scope["documented_consolidated_absence"])}}, ensure_ascii=False, indent=1))


SCOPE_V1 = ROOT / "data/audits/heranca_escopo_final_B_20260926/scope_policy.json"


def scope_policy():
    """scope_policy_v11.json: the v1 policy plus the documents of E06 (a) whose verified decision is 'corrigir' (consolidated
    only as a zero-filled template, absence of subsidiaries documented, individual equivalent). Lean on purpose: the digest
    of the file enters every observation, so descriptions stay in the theme folder."""
    theme = EV / "E06_escopo_tenda_rni_schulz"
    items = verified("E06_escopo_tenda_rni_schulz")["itens"]
    fix = {i["id"].rsplit("-", 1)[1] for i in items if i["id"].startswith("E06-a-") and i["decisao_final"] == "corrigir"}
    proposed = json.loads((theme / "escopo_proposto.json").read_text("utf8"))["documented_consolidated_absence"]
    chosen = [d for d in proposed if d["document_key"].rsplit("|", 1)[1] in fix]
    if len(chosen) != len(fix):
        raise SystemExit("E06: documento corrigido pelo verificador fora da lista proposta")
    v1 = json.loads(SCOPE_V1.read_text("utf8"))
    policy = {**v1, "version": "individual-inheritance-documented-absence-v2",
              "assumption": v1["assumption"] + " Exceção revisada (revisão v11, tema E06): nos documentos de documented_consolidated_absence o "
                            "consolidado existe só como preenchimento com zeros, a ausência de controladas está documentada no próprio protocolo e o "
                            "individual é equivalente; cada um conta como sem consolidado a partir de evidence_available_date.",
              "documented_consolidated_absence": [{"document_key": d["document_key"], "evidence_available_date": d["evidence_available_date"]}
                                                  for d in sorted(chosen, key=lambda d: d["document_key"])]}
    from marketdata.analytics.scope_policy import ScopePolicy
    ScopePolicy(policy)
    (O / "scope_policy_v11.json").write_text(json.dumps(policy, ensure_ascii=False, indent=2), encoding="utf8")
    return policy


if __name__ == "__main__":
    main()
