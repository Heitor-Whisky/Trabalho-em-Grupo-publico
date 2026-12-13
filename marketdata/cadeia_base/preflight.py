"""Etapa 1: o preflight da base nova (só leitura). Cópia fiel de data/audits/rodada5_base_20261212/preflight.py, com uma troca: os scripts que a
cadeia carregava por caminho (montar.py do Bloco 8 e a trava do Bloco 8) saem da lista de insumos e de congelados, porque agora são código do
pacote (entram pela identidade e pelo commit); entram no lugar a configuração da linhagem e as tabelas curadas das marcas, que eles liam.

Confere:
- git: o commit de agora, sem mudança local no motor (marketdata, com esta cadeia) nem nas regras;
- catálogo: o latest é o rótulo do painel, com o anterior da configuração, e o rótulo da base está livre;
- painéis: o novo e o anterior com o sha256 que os recibos gravaram;
- a base anterior com o sha256 que a trava dela aprovou (recibos_anterior/trava.json);
- a formação e as camadas da base anterior no staging dela com o sha256 que a cadeia dela aprovou (comparacao.json, relatorio.json);
- os insumos de que a cadeia depende existem: a trilha da rodada, as contas candidatas, as fontes curadas das marcas;
- disco: 10 GB livres; nenhuma trava pesado.lock; as variáveis de ambiente do CLAUDE.md;
- o staging e a base nova não existem (com --retomar, o staging pode existir; a base nova, nunca).
Grava preflight.json, com o sha256 de todo arquivo congelado (congelados), que cada etapa confere de novo.
"""
import json
import sys
from pathlib import Path

from marketdata.cadeia_base.comum import (
    CODE_ROOT,
    LAYER_OUTPUTS,
    STAGES,
    code_commit,
    environment_ok,
    free_gb,
    git,
    identity,
    local_changes,
    preflight_identity,
    read_json,
    rel,
    same_checkout,
    sha,
    write_json,
)


def check(name, ok, **detail):
    return name, {"ok": bool(ok), **detail}


def main(c, retomar: bool = False):
    checks = {}
    commit = code_commit(c)
    dirty = local_changes(c)
    # código e dados em checkouts diferentes (worktree com MARKETDATA_ROOT): grava os dois commits
    extra = {} if same_checkout(c) else {"commit_dos_dados": git(c, "rev-parse", "HEAD"), "checkout_do_codigo": CODE_ROOT.as_posix()}
    checks.update([check("git", not dirty, commit=commit, mudancas_locais=dirty[:20], **extra)])
    catalog = read_json(c.CATALOG)
    entry = catalog["releases"].get(c.LABEL, {})
    receipt = read_json(c.RECEIPT)
    checks.update([check("catalogo", catalog.get("latest") == c.LABEL and receipt.get("anterior") == c.PREVIOUS and c.BASE_LABEL not in catalog["releases"]
                         and c.PREVIOUS in catalog["releases"], latest=catalog.get("latest"), anterior=receipt.get("anterior"), releases=sorted(catalog["releases"]),
                         painel_no_catalogo=entry.get("panel"))])
    old_receipt = read_json(c.LIVE / c.PREVIOUS / "release.json")
    panel_ok = sha(c.PANEL) == receipt["sha256"]["painel_fundamentos.parquet"] and sha(c.OLD_PANEL) == old_receipt["sha256"]["painel_fundamentos.parquet"]
    checks.update([check("paineis", panel_ok, **{c.LABEL: sha(c.PANEL), c.PREVIOUS: sha(c.OLD_PANEL)})])
    trava = read_json(c.OLD_CHAIN / "trava.json")
    base_files = {n: sha(c.OLD_BASE / n) for n in trava["sha256"] if n != "base.json"}
    base_ok = (trava["tudo_ok"] and base_files == {n: v for n, v in trava["sha256"].items() if n != "base.json"}
               and sha(c.OLD_BASE / "base_rodada.json") == trava["sha256"]["base.json"])
    checks.update([check(f"base_{c.PREVIOUS}", base_ok, arquivos=base_files)])
    comparison = read_json(c.OLD_CHAIN / "formacao/comparacao.json")
    formation = {r: sha(c.OLD_FORMATION / r / "resultado/painel_formacao.parquet") for r in ("A", "B")}
    form_ok = comparison["tudo_ok"] and all(formation[r] == comparison["sha256"][f"painel_{r}"] for r in ("A", "B"))
    checks.update([check(f"formacao_{c.PREVIOUS}", form_ok, painel=formation)])
    layers = read_json(c.OLD_CHAIN / "camadas/relatorio.json")
    layer_now = {n: sha(c.OLD_LAYERS / n) for n in LAYER_OUTPUTS}
    layer_ok = layers["tudo_ok"] and all(layer_now[n] == layers["sha256"][n] for n in LAYER_OUTPUTS)
    checks.update([check(f"camadas_{c.PREVIOUS}", layer_ok, sha256=layer_now)])
    stages = {s["name"]: s["accounts"] for s in read_json(c.RUN_PIT)["stages"]}
    needed = [c.TRAIL, c.RUN_PIT, c.RUN_RESTATED, c.path(read_json(c.RUN_RESTATED)["documents"]), c.LINEAGE_CONFIG, *c.curated_files(), c.CHANGES, c.DOCUMENTS,
              c.LINEAGE, c.PUBLICATION / "fontes_mudadas.parquet", *[c.path(stages[s]) for s in STAGES if s in stages]]
    missing = [str(p) for p in needed if not Path(p).exists()] + [s for s in STAGES if s not in stages]
    checks.update([check("insumos", not missing, ausentes=missing)])
    free = free_gb(c.ENGINE)
    lock = (c.ENGINE / "pesado.lock").exists()
    checks.update([check("disco_e_trava", free >= 10 and not lock, livre_gb=round(free, 2), pesado_lock=lock), check("ambiente", **environment_ok())])
    staging = c.BASE_STAGING.exists()
    checks.update([check("livres", not c.NEW_BASE.exists() and not c.NEW_BASE.with_name(c.NEW_BASE.name + ".partial").exists() and (retomar or not staging),
                         staging_existe=staging, base_nova_existe=c.NEW_BASE.exists(), retomar=retomar)])
    frozen = [c.PANEL, c.OLD_PANEL, c.DOCUMENTS, c.LINEAGE, c.CHANGES, c.RECEIPT, c.LIVE / c.PREVIOUS / "release.json", c.OLD_BASE / "base_rodada.json",
              *[c.OLD_BASE / n for n in base_files], *[c.OLD_FORMATION / r / "resultado" / f for r in ("A", "B") for f in ("painel_formacao.parquet", "manifest.json")],
              *[c.OLD_FORMATION / r / "formacao.json" for r in ("A", "B")], *[c.OLD_LAYERS / n for n in LAYER_OUTPUTS], c.LINEAGE_CONFIG, *c.curated_files(),
              c.PUBLICATION / "fontes_mudadas.parquet"]
    checks["congelados"] = {"ok": True, "sha256": {rel(c, p): sha(p) for p in dict.fromkeys(frozen)}}
    ok = all(v["ok"] for v in checks.values())
    result = {"tudo_ok": ok, "checagens": checks, "identidade": identity(c, *preflight_identity()), f"regras_da_{c.LABEL}": [r["id"] for r in receipt.get("regras") or []]}
    name = "preflight.json" if ok or not (c.O / "preflight.json").exists() or not read_json(c.O / "preflight.json").get("tudo_ok") else "preflight_reprovado.json"
    write_json(c.O / name, result)
    print(json.dumps({"tudo_ok": ok, **{k: v["ok"] for k, v in checks.items()}}, ensure_ascii=False))
    if not ok:
        sys.exit(f"preflight reprovado ({name})")
