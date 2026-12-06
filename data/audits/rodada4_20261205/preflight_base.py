"""Passo 7 (só leitura): o estado antes da base viva sobre o painel da rodada4. Grava base_viva/preflight.json.

Executar da raiz, depois do registro da rodada4 (passo 5 do LEIA_ME.md) e das conferências do passo 6: python data/audits/rodada4_20261205/preflight_base.py [--retomar]
Confere, e para (código 1) no que não estiver como esperado:
- o preflight da rodada (preflight.json) continua aprovado, com o mesmo fecho do motor, e as pastas protegidas e só de leitura estão como ele as viu (o mesmo retrato vale
  para a cadeia inteira);
- conferencia_painel.json e conferencia_calculo.json aprovaram, e o painel registrado (data/live/rodada4) tem o sha256 de cada arquivo conferido no staging; o latest do
  catálogo é rodada4, com anterior capunica_base. O registro remonta o release (publicar sem --so-montar refaz a publicação): se algum sha256 diferir do staging, rode
  conferir_painel.py --release data/live/rodada4 --saida conferencia_painel_registrado.json, e este preflight passa a usar essa conferência;
- a base vigente (viva_20261125_capunica) tem o sha256 que a trava dela registrou (base_capunica_20261204/trava.json); a formação da capunica é a refeita pelo passo 7a
  (C:/motor_execucoes/vivo_capunica_refeita/formacao; o staging original foi apagado em 05/12/2026), com base_viva/capunica_refeita/prova.json aprovado, cada arquivo com o
  sha256 da prova e o painel_formacao.parquet de A e de B com o sha256 de formacao/comparacao.json da capunica (o da B é o que a base leu); a camada de marcas e o log da
  marca (base_capunica_20261204/marcas/log_marca.csv, a cópia versionada) têm o sha256 de marcas/camada.json (regra b);
- as camadas da rodada3 que a capunica_base leu (data/research/base_viva_rodada3_20261201) têm o sha256 do manifest delas;
- disco (10 GB livres: a formação, as camadas e a base somam cerca de 3 GB) e nenhuma tarefa destacada ativa;
- o staging da base (C:/motor_execucoes/vivo_rodada4_base), data/live/bases/viva_20261125_rodada4 e o release rodada4_base estão livres.

--retomar: para rodar este preflight de novo depois do passo 8 (por exemplo, depois de mudar comum.py ou base_comum.py com decisão escrita). Aceita o staging da base já
existente; os passos seguintes continuam recusando subpasta que já existe, e a base copiada ou o release rodada4_base continuam parando a cadeia (guard_published).
Um preflight que reprova não apaga a aprovação anterior: se base_viva/preflight.json aprovado existe, o resultado reprovado vai para base_viva/preflight_reprovado.json.
"""
import argparse
import json
import shutil
import sys

from base_comum import (B_O, BASE_IDENTITY, CAP_COMPARISON, CAP_MARKS, CAP_TRAVA, DOCUMENTS, LINEAGE, PANEL, PANEL_CONFERENCE, REFEITA, approved_refeita, guard_published)
from comum import (BASE_LABEL, BASE_STAGING, CAP_LOG, CATALOG, ENGINE, LABEL, LIVE, NEW_BASE, O, OLD_BASE, OLD_FORMATION, OLD_LAYERS, OLD_MARKS, PREVIOUS, approved,
                   approved_preflight, assert_writable, identity, keep_approved, read_json, rel, require_snapshot, sha, write_json)

MIN_FREE_GB = 10


def check_panel() -> dict:
    """O painel registrado: o da conferência do registrado, se ela existe (o registro remonta o release), ou o da conferência do staging (base_comum.PANEL_CONFERENCE)."""
    name = PANEL_CONFERENCE
    painel = approved(name)
    if name != "conferencia_painel.json":
        approved("conferencia_painel.json")
    calculo = approved("conferencia_calculo.json")
    catalog = read_json(CATALOG)
    entry = (catalog.get("releases") or {}).get(LABEL) or {}
    folder = LIVE / LABEL
    recorded = painel.get("sha256") or {}
    now = {n: sha(folder / n) if (folder / n).exists() else None for n in recorded if not n.startswith("celulas_")}
    differ = {n: [recorded[n], v] for n, v in now.items() if v != recorded[n]}
    receipt = read_json(folder / "release.json") if (folder / "release.json").exists() else {}
    out = {"conferencia": name, "latest": catalog.get("latest"), "registrado": bool(entry), "anterior": receipt.get("anterior"), "diferentes_do_conferido": differ,
           "sha256": sha(PANEL) if PANEL.exists() else None, "documentos_sha256": sha(DOCUMENTS) if DOCUMENTS.exists() else None,
           "linhagem_sha256": sha(LINEAGE) if LINEAGE.exists() else None, "calculo_ok": calculo.get("tudo_ok")}
    out["ok"] = catalog.get("latest") == LABEL and bool(entry) and receipt.get("anterior") == PREVIOUS and not differ and out["sha256"] is not None
    return out


def check_capunica() -> dict:
    trava = read_json(CAP_TRAVA)
    files = {n: sha(OLD_BASE / n) for n in ("base_principal.parquet", "observacoes_auditadas.parquet", "config_used.json", "manifest.json")}
    base_ok = all(files[n] == (trava.get("sha256") or {}).get(n) for n in files) and sha(OLD_BASE / "base_rodada.json") == trava["sha256"].get("base.json")
    refeita = approved_refeita()  # para aqui se o passo 7a não aprovou ou se um arquivo da formação refeita mudou depois dele
    formation = {r: sha(OLD_FORMATION / r / "resultado/painel_formacao.parquet") for r in ("A", "B")}
    comparison = read_json(CAP_COMPARISON).get("sha256") or {}
    marks = read_json(CAP_MARKS).get("sha256") or {}
    out = {"base": files, "base_igual_a_trava_da_capunica": base_ok, "formacao_pasta": str(OLD_FORMATION).replace("\\", "/"), "formacao_prova": REFEITA,
           "formacao_prova_aprovada": bool(refeita.get("tudo_ok")), "formacao": formation,
           "formacao_igual_a_da_capunica": formation["A"] == comparison.get("painel_A") and formation["B"] == comparison.get("painel_B"),
           "marcas": sha(OLD_MARKS), "marcas_iguais": sha(OLD_MARKS) == marks.get("marcas.csv"), "log_marca_igual": sha(CAP_LOG) == marks.get("log_marca.csv")}
    layers = read_json(OLD_LAYERS / "manifest.json").get("saidas") or {}
    out["camadas_rodada3"] = {n: sha(OLD_LAYERS / n) == (layers.get(n) or {}).get("sha256") for n in ("metadados.parquet", "revisoes_conhecidas_por_linha.csv",
                                                                                                       "equivalencia_escopo_b3.csv", "equivalencia_escopo_b3_teste.csv")}
    out["ok"] = base_ok and out["formacao_prova_aprovada"] and out["formacao_igual_a_da_capunica"] and out["marcas_iguais"] and out["log_marca_igual"] and all(out["camadas_rodada3"].values())
    return out


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--retomar", action="store_true", help="aceita o staging da base já existente (ver o docstring)")
    args = parser.parse_args()
    guard_published()
    approved_preflight()
    require_snapshot()
    from preflight import check_jobs

    free = shutil.disk_usage(ENGINE.anchor if ENGINE.anchor else "C:/").free / 1e9
    busy = {"catalogo": [BASE_LABEL] if BASE_LABEL in (read_json(CATALOG).get("releases") or {}) else [],
            "pastas": [rel(p) for p in (BASE_STAGING, NEW_BASE, LIVE / BASE_LABEL) if p.exists() and not (args.retomar and p == BASE_STAGING)]}
    if args.retomar:
        busy["staging_aceito_na_retomada"] = BASE_STAGING.exists()
    checks = {"painel": check_panel(), "capunica": check_capunica(), "disco": {"livre_gb": round(free, 1), "exigido_gb": MIN_FREE_GB, "ok": free >= MIN_FREE_GB},
              "tarefas": check_jobs(), "livres": {**busy, "ok": not (busy["catalogo"] or busy["pastas"])}}
    assert_writable(B_O, BASE_STAGING, NEW_BASE)
    ok = all(c["ok"] for c in checks.values())
    B_O.mkdir(exist_ok=True)
    result = {"tudo_ok": ok, "retomada": args.retomar, "checagens": checks, "identidade": identity(*BASE_IDENTITY)}
    name = keep_approved("base_viva/preflight.json", result)
    write_json(O / name, result)
    print(json.dumps({k: v["ok"] for k, v in checks.items()}, ensure_ascii=False))
    if not ok:
        sys.exit(f"preflight da base reprovado: veja {name}" + ("; o base_viva/preflight.json aprovado anterior foi mantido" if name != "base_viva/preflight.json" else ""))


if __name__ == "__main__":
    main()
