"""Passo 8: as configurações das formações A e B sobre o painel da rodada4, copiadas das da capunica refeita pelo passo 7a
(C:/motor_execucoes/vivo_capunica_refeita/formacao/<A|B>/formacao.json: a configuração da capunica, com a saída na pasta refeita; a prova de que ela é a da capunica está em
base_viva/capunica_refeita/prova.json, conferida por approved_base_preflight).

Executar da raiz, depois de preflight_base.py: python data/audits/rodada4_20261205/configurar_formacao.py
Mudam só inputs.panel (do painel da rodada3 para data/live/rodada4/painel_fundamentos.parquet, com o sha256 que preflight_base.py conferiu) e output
(C:/motor_execucoes/vivo_rodada4_base/formacao/<A|B>/resultado). O painel antigo tem de ter o sha256 do painel da rodada3, e cada insumo mantido o sha256 que o manifest da
formação da capunica registrou (a capitalização única, o mercado, os candidatos). A pasta nova não pode existir.
Depois: python -m marketdata formation C:/motor_execucoes/vivo_rodada4_base/formacao/A/formacao.json (e B), uma de cada vez.
Saída: base_viva/formacao/configuracao.json.
"""
import json
from pathlib import Path

from base_comum import B_O, OLD_PANEL, PANEL, approved_base_preflight, guard_published
from comum import FORMATION, OLD_FORMATION, assert_writable, norm, plain, require_snapshot, sha, write_json


def paths(value) -> list:
    out = [Path(v) for v in value] if isinstance(value, list) else [Path(value)]
    if not all(p.is_absolute() for p in out):
        raise SystemExit(f"caminho relativo na configuração da capunica: {value}")
    return out


def main():
    guard_published()
    pre = approved_base_preflight()
    require_snapshot()
    out, summary, writes = B_O / "formacao", {}, {}
    assert_writable(out, FORMATION)
    old_panel_sha = sha(OLD_PANEL)
    for run in ("A", "B"):  # valida as duas antes de criar qualquer pasta
        old = OLD_FORMATION / run
        cfg = json.loads((old / "formacao.json").read_text("utf8"))
        manifest = json.loads((old / "resultado/manifest.json").read_text("utf8"))
        recorded = {norm(k): v for k, v in manifest["inputs"].items()}
        before = cfg["inputs"]["panel"]
        if recorded.get(norm(before)) != old_panel_sha or sha(before) != old_panel_sha:
            raise SystemExit(f"{run}: o painel da formação da capunica não é o da rodada3 ({before})")
        checked, bad = 0, []
        for name, value in cfg["inputs"].items():
            for p in paths(value):
                if recorded.get(norm(p)) is None or not p.exists() or sha(p) != recorded[norm(p)]:
                    bad.append(f"{name}: {p}")
                checked += 1
        if bad:
            raise SystemExit(f"{run}: insumos ausentes ou diferentes do manifest da formação da capunica: {bad}")
        folder = FORMATION / run
        if folder.exists():
            raise SystemExit(f"{folder} já existe")
        new = json.loads(json.dumps(cfg))
        new["inputs"]["panel"] = plain(PANEL)
        new["output"] = str(folder / "resultado")
        changed = sorted(k for k in set(cfg) | set(new) if cfg.get(k) != new.get(k))
        changed_inputs = sorted(k for k in set(cfg["inputs"]) | set(new["inputs"]) if cfg["inputs"].get(k) != new["inputs"].get(k))
        if changed != ["inputs", "output"] or changed_inputs != ["panel"]:
            raise SystemExit(f"{run}: a configuração mudou além do painel e da saída: {changed} {changed_inputs}")
        writes[folder] = new
        summary[run] = {"origem": str(old / "formacao.json").replace("\\", "/"), "origem_sha256": sha(old / "formacao.json"),
                        "configuracao": str(folder / "formacao.json").replace("\\", "/"), "insumos_conferidos": checked,
                        "painel": {"antes": before, "antes_sha256": old_panel_sha, "depois": new["inputs"]["panel"], "depois_sha256": pre["checagens"]["painel"]["sha256"]},
                        "codigo_identidade_capunica_refeita": manifest.get("code_identity")}
    if sha(PANEL) != pre["checagens"]["painel"]["sha256"]:
        raise SystemExit("o painel da rodada4 mudou depois de preflight_base.py")
    for folder, new in writes.items():
        folder.mkdir(parents=True)
        (folder / "formacao.json").write_text(json.dumps(new, ensure_ascii=False, indent=1) + "\n", encoding="utf8")
    out.mkdir(parents=True, exist_ok=True)
    write_json(out / "configuracao.json", summary)
    print(json.dumps({k: v["configuracao"] for k, v in summary.items()}, ensure_ascii=False))


if __name__ == "__main__":
    main()
