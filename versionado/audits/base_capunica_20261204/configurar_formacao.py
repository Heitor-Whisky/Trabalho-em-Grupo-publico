"""Passo 2: as configurações das formações A e B com a capitalização única, copiadas das da rodada3 (C:/motor_execucoes/rodada3_formacao/<A|B>/formacao.json).

Executar da raiz, depois de preflight.py: python data/audits/base_capunica_20261204/configurar_formacao.py
Adaptado de data/audits/auditoria_20261128/base_viva/configurar_formacao.py, que fez a mesma troca de capitalização sobre o Bloco 8. Mudam só inputs.market_capitalization (da
capitalização da auditoria para ff3_capitalizacao_unica_20261203, com o sha256 aprovado pelo preflight) e output (C:/motor_execucoes/vivo_capunica/formacao/<A|B>/resultado).
As configurações não são derivadas de novo: partem das usadas na rodada3, e cada insumo que não muda tem de ter o sha256 que o manifest.json da formação da rodada3 registrou
(o painel é o da rodada3, conferido aqui pelo mesmo manifest). A pasta nova não pode existir.
Depois: python -m marketdata formation C:/motor_execucoes/vivo_capunica/formacao/A/formacao.json (e B), uma de cada vez.
Saída: formacao/configuracao.json (os insumos conferidos e o que mudou).
"""
import json
from pathlib import Path

from comum import (CAPITALIZATION, FORMATION, O, OLD_CAP_SHA, OLD_CAPITALIZATION, OLD_FORMATION, approved_capitalization, assert_writable, guard_published, norm, plain,
                   require_snapshot, sha, write_json)


def paths(value) -> list:
    """Os caminhos de um insumo; as configurações foram gravadas com caminhos absolutos, e só assim valem noutra pasta."""
    out = [Path(v) for v in value] if isinstance(value, list) else [Path(value)]
    if not all(p.is_absolute() for p in out):
        raise SystemExit(f"caminho relativo na configuração da rodada3: {value}")
    return out


def main():
    guard_published()
    cap = approved_capitalization()
    require_snapshot()
    out, summary, writes = O / "formacao", {}, {}
    assert_writable(out, FORMATION)
    for run in ("A", "B"):  # valida as duas antes de criar qualquer pasta: uma falha não deixa staging pela metade
        old = OLD_FORMATION / run
        cfg = json.loads((old / "formacao.json").read_text("utf8"))
        manifest = json.loads((old / "resultado/manifest.json").read_text("utf8"))
        recorded = {norm(k): v for k, v in manifest["inputs"].items()}
        old_cap = cfg["inputs"]["market_capitalization"]
        if not norm(old_cap).endswith(norm(OLD_CAPITALIZATION.relative_to(OLD_CAPITALIZATION.parents[2]))) or recorded.get(norm(old_cap)) != OLD_CAP_SHA:
            raise SystemExit(f"{run}: a capitalização da formação da rodada3 não é a da auditoria com o sha256 {OLD_CAP_SHA}: {old_cap}")
        checked, bad = 0, []
        for name, value in cfg["inputs"].items():
            for p in paths(value):
                digest = recorded.get(norm(p))
                if digest is None or not p.exists() or sha(p) != digest:
                    bad.append(f"{name}: {p}")
                checked += 1
        if bad:
            raise SystemExit(f"{run}: insumos ausentes ou diferentes do manifest da formação da rodada3: {bad}")
        folder = FORMATION / run
        if folder.exists():
            raise SystemExit(f"{folder} já existe")
        new = json.loads(json.dumps(cfg))
        new["inputs"]["market_capitalization"] = plain(CAPITALIZATION)
        new["output"] = str(folder / "resultado")
        changed = sorted(k for k in set(cfg) | set(new) if cfg.get(k) != new.get(k))
        changed_inputs = sorted(k for k in set(cfg["inputs"]) | set(new["inputs"]) if cfg["inputs"].get(k) != new["inputs"].get(k))
        if changed != ["inputs", "output"] or changed_inputs != ["market_capitalization"]:
            raise SystemExit(f"{run}: a configuração mudou além da capitalização e da saída: {changed} {changed_inputs}")
        writes[folder] = new
        summary[run] = {"origem": str(old / "formacao.json").replace("\\", "/"), "origem_sha256": sha(old / "formacao.json"),
                        "configuracao": str(folder / "formacao.json").replace("\\", "/"), "insumos_conferidos": checked,
                        "capitalizacao": {"antes": old_cap, "antes_sha256": OLD_CAP_SHA, "depois": new["inputs"]["market_capitalization"], "depois_sha256": cap["sha256"]},
                        "codigo_identidade_rodada3": manifest.get("code_identity")}
    for folder, new in writes.items():
        folder.mkdir(parents=True)
        (folder / "formacao.json").write_text(json.dumps(new, ensure_ascii=False, indent=1) + "\n", encoding="utf8")
    out.mkdir(exist_ok=True)
    write_json(out / "configuracao.json", summary)
    print(json.dumps({k: v["configuracao"] for k, v in summary.items()}, ensure_ascii=False))


if __name__ == "__main__":
    main()
