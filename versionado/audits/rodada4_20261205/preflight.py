"""Passo 1 (só leitura): o estado antes da rodada4. Grava preflight.json e preflight/protegidos.json (o retrato das pastas protegidas e só de leitura).

Executar da raiz: python data/audits/rodada4_20261205/preflight.py [--retomar]
Confere, e para (código 1) no que não estiver como esperado:
- git: o commit atual descende de 1695c84 (o master com a saída do ticker, as 5 exceções, a ordem das linhas novas e a fila com registro) e não há mudança local em marketdata/,
  nos arquivos de data/live que a rodada lê nem nos scripts desta pasta (comum.WATCHED); o código tem as quatro mudanças (DROPPED_COLUMNS, v10d_ticker opcional na formação,
  a fila com carry e a conferência de um ttm_policy_sha256 por visão). Os passos seguintes amarram o commit pelo fecho do motor (comum.ENGINE_PATHS): um commit que só mexe
  em documentação ou num script de conferência não invalida o preflight;
- disco: C:/ com pelo menos MIN_FREE_GB livres (o preparo da rodada inteira exige 52 GB e a rodada escreve cerca de 27 GB; a margem cobre a publicação e a base);
- nenhuma tarefa destacada ativa (uma rodada pesada por vez);
- a safra: SAFRA (comum.py) é a do preparo.json da rodada3, com manifest; uma safra mais nova em data/raw/safras para a cadeia (LEIA_ME.md, "Qual safra");
- o ponto de partida do preparo (o a_partir do preparo.json da rodada3) existe em C:/motor_execucoes, com as configurações;
- os insumos: as 5 exceções de quebras_excecoes.json iguais às da prova, versoes_fora.json com as versões que a rodada3 tirou, o registro de curadoria com 11 decisões
  válidas (curation.load_decisions), o arquivo de regra da rodada4 válido (rules.load);
- o catálogo: o latest é a capunica_base, cujo painel é o da rodada3 (o mesmo sha256), e rodada4 e rodada4_base estão livres (catálogo, data/live e staging);
- as pastas protegidas e só de leitura: o retrato (tamanho e data de cada arquivo, sem seguir junction); nenhuma saída da cadeia cai dentro delas.

--retomar: para rodar o preflight de novo depois do passo 2 (por exemplo, depois de mudar comum.py com decisão escrita, ou de um commit no fecho do motor). Aceita o staging
da rodada (C:/motor_execucoes/vivo_rodada4) quando o preparo.json dele é o da cadeia (conferir_painel.check_preparo: a safra, o ponto de partida, os documentos, as versões e
as quebras da rodada3, mais as 5 exceções), o staging da base, e o registro da rodada4 já feito (latest rodada4 com anterior capunica_base). Nunca aceita a base copiada
(data/live/bases/viva_20261125_rodada4) nem o release rodada4_base. Exige o retrato das pastas protegidas igual ao do preflight anterior, quando há um.
Um preflight que reprova não apaga a aprovação anterior: se preflight.json aprovado existe, o resultado reprovado vai para preflight_reprovado.json.
"""
import argparse
import json
import shutil
import sys
from pathlib import Path


from comum import (PREFLIGHT_IDENTITY, BASE_COMMIT, BASE_LABEL, BASE_STAGING, CATALOG, DECISIONS, DECISIONS_COUNT, ENGINE, EXCEPTIONS, LABEL, LIVE, NEW_BASE, O, OLD_RUN, PREVIOUS,
                   PANEL_OF_PREVIOUS, PROTECTED, READ_ONLY, ROOT, RULE_FILE, RUN, SAFRA, SAFRAS, SNAPSHOT, VERSIONS, assert_writable, folders, git, identity, keep_approved,
                   local_changes, new_exceptions, read_json, rel, sha, snapshot, snapshot_changes, write_json)

MIN_FREE_GB = 60  # 52 do preparo inteiro (update.MIN_FREE_GB) + 8 de margem para a publicação (cerca de 2 GB), a formação e a base (cerca de 3 GB)
MIN_FREE_GB_RESUME = 10  # na retomada a rodada já está no disco: sobra a publicação, a formação e a base


def check_git() -> dict:
    head = git("rev-parse", "HEAD")
    import subprocess

    ancestor = subprocess.run(["git", "merge-base", "--is-ancestor", BASE_COMMIT, "HEAD"], cwd=ROOT).returncode == 0
    dirty = local_changes()
    from marketdata.live import curation, release, update
    from marketdata.services import formation_panel

    code = {"release.DROPPED_COLUMNS": release.DROPPED_COLUMNS == ["ticker"],
            "formation_panel tolera a ausência de ticker": '[c for c in ["v10d_ticker"] if c in merged.columns]' in Path(formation_panel.__file__).read_text("utf8"),
            "curation.carry": hasattr(curation, "carry") and hasattr(curation, "load_decisions"),
            "update.single_ttm_policy": hasattr(update, "single_ttm_policy")}
    return {"commit": head, "descende_de": BASE_COMMIT, "descende": ancestor, "mudancas_locais": dirty, "codigo": code,
            "ok": ancestor and not dirty and all(code.values())}


def check_disk(resume: bool = False) -> dict:
    free = shutil.disk_usage(ENGINE.anchor if ENGINE.anchor else "C:/").free / 1e9
    need = MIN_FREE_GB_RESUME if resume and RUN.exists() else MIN_FREE_GB
    return {"livre_gb": round(free, 1), "exigido_gb": need, "ok": free >= need}


def check_jobs() -> dict:
    from marketdata.services import job_runner

    roots = [job_runner.jobs_root(), *sorted(ENGINE.glob("*/tarefas"))]
    active = []
    for root in roots:
        if not Path(root).exists():
            continue
        for job in job_runner.list_jobs(Path(root)):
            if job.get("status") in job_runner.ACTIVE:
                active.append({"tarefa": job.get("name"), "status": job.get("status"), "pasta": str(root)})
    return {"ativas": active, "ok": not active}


def check_safra() -> dict:
    preparo = read_json(OLD_RUN / "preparo.json")
    used = str(preparo.get("safra") or "").replace("\\", "/").rstrip("/").rsplit("/", 1)[-1]
    found = sorted(p.name for p in SAFRAS.iterdir() if p.is_dir() and (p / "manifest.json").exists()) if SAFRAS.exists() else []
    newer = [n for n in found if n > SAFRA.name]
    after = preparo.get("a_partir")
    start = ENGINE / f"vivo_{after}" if after else None
    out = {"safra": rel(SAFRA), "safra_da_rodada3": preparo.get("safra"), "safras_com_manifest": found, "mais_novas": newer,
           "a_partir_da_rodada3": after, "pasta_do_a_partir": str(start) if start else None,
           "a_partir_tem_configuracoes": bool(start and (start / "configs/run_pit.json").exists() and (start / "configs/run_restated.json").exists()),
           "rodada3_com_versoes_fora": bool(preparo.get("versoes_fora")), "rodada3_com_quebras_receita": bool(preparo.get("quebras_receita")),
           "corte_reapresentado_da_rodada3": preparo.get("corte_reapresentado"), "manifest_da_safra": (SAFRA / "manifest.json").exists()}
    if out["manifest_da_safra"]:
        out["baixada_em"] = read_json(SAFRA / "manifest.json").get("baixada_em")
    out["ok"] = (used == SAFRA.name and not newer and out["manifest_da_safra"] and out["a_partir_tem_configuracoes"] and out["rodada3_com_versoes_fora"]
                 and out["rodada3_com_quebras_receita"])
    if newer:
        out["motivo"] = (f"há safra mais nova que a da rodada3 ({newer}): a rodada4 foi preparada para mudar só regras; decida com o pesquisador (LEIA_ME.md, 'Qual safra') "
                         "antes de trocar SAFRA em comum.py")
    return out


def check_inputs(preparo: dict) -> dict:
    from marketdata.live import curation, rules

    found, problems = new_exceptions(read_json(EXCEPTIONS))
    versions = read_json(VERSIONS)
    listed = sorted(v["document_key"] for v in versions.get("versoes", []))
    out_before = preparo.get("versoes_fora") or {}
    before = sorted(out_before.get("versoes", [])) if isinstance(out_before, dict) else sorted(out_before)
    same_versions = sorted(str(x) for x in before) in (sorted(str(v["document_id"]) for v in versions.get("versoes", [])), listed)
    try:
        decisions = curation.load_decisions(DECISIONS, ROOT / curation.RULES)
        decision_problem = None
    except Exception as error:  # o registro inválido para a publicação: aqui só se registra
        decisions, decision_problem = None, str(error)
    try:
        rule = rules.load([RULE_FILE], ROOT)[0]
        rule_problem = None
    except Exception as error:
        rule, rule_problem = None, str(error)
    out = {"excecoes_novas": len(found), "problemas_das_excecoes": problems, "versoes_fora": listed, "versoes_fora_iguais_as_da_rodada3": same_versions,
           "versoes_da_rodada3": before, "decisoes": None if decisions is None else decisions.height, "problema_do_registro": decision_problem,
           "regra": None if rule is None else {"id": rule["id"], "sha256": rule["sha256"]}, "problema_da_regra": rule_problem,
           "regras_curadas": len(read_json(ROOT / curation.RULES).get("rules", [])) if (ROOT / curation.RULES).exists() else 0,
           "regras_curadas_na_rodada3": preparo.get("regras_curadas")}
    out["ok"] = (not problems and same_versions and decisions is not None and decisions.height == DECISIONS_COUNT and rule is not None
                 and (preparo.get("regras_curadas") is None or out["regras_curadas"] == preparo.get("regras_curadas")))
    return out


def chain_preparo() -> dict:
    """O preparo.json do staging da rodada é o da cadeia (o mesmo critério de conferir_painel.py)."""
    if not (RUN / "preparo.json").exists():
        return {"ok": False, "motivo": f"{RUN} existe sem preparo.json: o staging não é o de um preparo completo (apagar pede autorização)"}
    from conferir_painel import check_preparo

    return check_preparo()


def registered_panel(releases: dict) -> dict:
    """O registro da rodada4 já feito: latest rodada4, com anterior capunica_base."""
    receipt = read_json(LIVE / LABEL / "release.json") if (LIVE / LABEL / "release.json").exists() else {}
    return {"registrado": LABEL in releases, "anterior": receipt.get("anterior"), "ok": LABEL in releases and receipt.get("anterior") == PREVIOUS}


def check_catalog(resume: bool = False) -> dict:
    catalog = read_json(CATALOG)
    releases = catalog.get("releases", {})
    prev, panel_rel = LIVE / PREVIOUS, LIVE / PANEL_OF_PREVIOUS
    receipt = read_json(prev / "release.json") if (prev / "release.json").exists() else {}
    panel_sha = {"anterior": sha(prev / "painel_fundamentos.parquet") if (prev / "painel_fundamentos.parquet").exists() else None,
                 PANEL_OF_PREVIOUS: sha(panel_rel / "painel_fundamentos.parquet") if (panel_rel / "painel_fundamentos.parquet").exists() else None,
                 "recibo_do_anterior": (receipt.get("sha256") or {}).get("painel_fundamentos.parquet")}
    queue = (receipt.get("arquivos") or {}).get("curation")
    free = {"catalogo": [x for x in (LABEL, BASE_LABEL) if x in releases], "data_live": [rel(p) for p in (LIVE / LABEL, LIVE / BASE_LABEL, NEW_BASE) if p.exists()],
            "staging": [str(p) for p in (RUN, BASE_STAGING) if p.exists()]}
    out = {"latest": catalog.get("latest"), "esperado": PREVIOUS, "sha256_catalogo": sha(CATALOG), "painel": panel_sha, "fila_do_anterior": queue,
           "fila_existe": bool(queue) and (prev / queue).exists(), "ocupados": free, "retomada": resume}
    latest_ok = catalog.get("latest") == PREVIOUS
    if resume:
        # Aceitos na retomada: o staging da rodada com o preparo da cadeia, o staging da base e o registro da rodada4. Nunca a base copiada nem o rodada4_base.
        accepted = {}
        if RUN.exists():
            accepted["staging_da_rodada"] = chain_preparo()
        if BASE_STAGING.exists():
            accepted["staging_da_base"] = {"ok": True}
        if LABEL in releases or (LIVE / LABEL).exists():
            accepted["registro_da_rodada4"] = registered_panel(releases)
            latest_ok = catalog.get("latest") == LABEL and accepted["registro_da_rodada4"]["ok"]
        out["aceitos_na_retomada"] = accepted
        free = {"catalogo": [x for x in free["catalogo"] if x != LABEL or "registro_da_rodada4" not in accepted],
                "data_live": [p for p in free["data_live"] if p != rel(LIVE / LABEL) or "registro_da_rodada4" not in accepted],
                "staging": []}
        out["ocupados_nao_aceitos"] = free
        if not all(a["ok"] for a in accepted.values()):
            free["staging"] = [k for k, a in accepted.items() if not a["ok"]]
    out["ok"] = (latest_ok and PREVIOUS in releases and panel_sha["anterior"] is not None
                 and panel_sha["anterior"] == panel_sha[PANEL_OF_PREVIOUS] == panel_sha["recibo_do_anterior"] and out["fila_existe"] and not any(free.values()))
    return out


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--retomar", action="store_true", help="aceita o staging e o registro da cadeia (ver o docstring)")
    args = parser.parse_args()
    checks = {"git": check_git(), "disco": check_disk(args.retomar), "tarefas": check_jobs()}
    if not (OLD_RUN / "preparo.json").exists():
        sys.exit(f"{OLD_RUN / 'preparo.json'} ausente: sem ele não há como saber a safra e o ponto de partida da rodada3")
    preparo = read_json(OLD_RUN / "preparo.json")
    checks["safra"] = check_safra()
    checks["insumos"] = check_inputs(preparo)
    checks["catalogo"] = check_catalog(args.retomar)
    assert_writable(RUN, BASE_STAGING, NEW_BASE, LIVE / LABEL, LIVE / BASE_LABEL, O / "preflight.json")
    resolved = [str(p) for p in folders([*PROTECTED, *READ_ONLY])]
    shot = snapshot()
    checks["protegidos"] = {"pastas": resolved, "ausentes": [k for k, v in shot.items() if v is None], "arquivos": sum(len(v) for v in shot.values() if v),
                            "ok": True}  # uma pasta protegida ausente não reprova: o retrato registra o estado, e os passos conferem que ele não muda
    if args.retomar and SNAPSHOT.exists():
        changed = snapshot_changes(read_json(SNAPSHOT), shot)
        checks["protegidos"] |= {"mudancas_desde_o_retrato_anterior": changed, "ok": not changed}
    ok = all(c["ok"] for c in checks.values())
    if ok:  # o retrato só é trocado por um preflight aprovado: o reprovado não invalida a aprovação anterior
        SNAPSHOT.parent.mkdir(parents=True, exist_ok=True)
        SNAPSHOT.write_text(json.dumps(shot, ensure_ascii=False) + "\n", encoding="utf8")
    result = {"tudo_ok": ok, "retomada": args.retomar, "checagens": checks, "protegidos_sha256": sha(SNAPSHOT) if ok else None,
              "identidade": identity(*PREFLIGHT_IDENTITY)}
    name = keep_approved("preflight.json", result)
    write_json(O / name, result)
    print(json.dumps({k: v["ok"] for k, v in checks.items()} | {"commit": checks["git"]["commit"], "livre_gb": checks["disco"]["livre_gb"],
                                                                "a_partir": checks["safra"]["a_partir_da_rodada3"]}, ensure_ascii=False))
    if not ok:
        sys.exit(f"preflight reprovado: veja {name} (checagens com ok falso)" + ("; o preflight.json aprovado anterior foi mantido" if name != "preflight.json" else ""))


if __name__ == "__main__":
    main()
