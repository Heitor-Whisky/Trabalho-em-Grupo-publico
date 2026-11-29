"""Passo 1: as configurações das formações A e B com a capitalização da auditoria, copiadas das do Bloco 8 (C:/motor_execucoes/bloco8_formacao_2/<A|B>/formacao.json).

Executar da raiz: python data/audits/auditoria_20261128/base_viva/configurar_formacao.py
Mudam só inputs.market_capitalization (para ff3_capitalizacao_auditoria_20261128) e output (C:/motor_execucoes/auditoria_20261128_formacao/<A|B>/resultado). As configurações
não são derivadas de novo (formacao/configurar.py do Bloco 8 troca uma série emendada pela da v17 em silêncio quando a cópia some): partem das usadas, e cada insumo
que não muda tem de ter o sha256 que o manifest.json da rodada do Bloco 8 registrou. A pasta nova não pode existir.
Depois: python -m marketdata formation C:/motor_execucoes/auditoria_20261128_formacao/A/formacao.json (e B), uma de cada vez.
Saída: formacao/configuracao.json (os insumos conferidos e o que mudou).
"""
import json
from pathlib import Path

from comum import CAPITALIZATION, FORMATION, O, OLD_CAPITALIZATION, OLD_FORMATION, corrections, norm, plain

from marketdata.utils.files import compute_file_sha256


def paths(value) -> list:
    """Os caminhos de um insumo; as configurações do Bloco 8 foram gravadas com caminhos absolutos (absolute_paths=True), e só assim valem noutra pasta."""
    out = [Path(v) for v in value] if isinstance(value, list) else [Path(value)]
    if not all(p.is_absolute() for p in out):
        raise SystemExit(f"caminho relativo na configuração do Bloco 8: {value}")
    return out


def main():
    corrections()  # sha256 das duas capitalizações contra a curadoria
    out, summary, writes = O / "formacao", {}, {}
    for run in ("A", "B"):  # valida as duas antes de criar qualquer pasta: uma falha não deixa staging pela metade
        old = OLD_FORMATION / run
        cfg = json.loads((old / "formacao.json").read_text("utf8"))
        manifest = json.loads((old / "resultado/manifest.json").read_text("utf8"))
        recorded = {norm(k): v for k, v in manifest["inputs"].items()}
        if norm(cfg["inputs"]["market_capitalization"]) != norm(plain(OLD_CAPITALIZATION)):
            raise SystemExit(f"{run}: a capitalização da rodada do Bloco 8 não é ff3_capitalizacao_bloco8_20261126")
        checked, bad = 0, []
        for name, value in cfg["inputs"].items():
            for p in paths(value):
                digest = recorded.get(norm(p))
                if digest is None or not p.exists() or compute_file_sha256(p) != digest:
                    bad.append(f"{name}: {p}")
                checked += 1
        if bad:
            raise SystemExit(f"{run}: insumos ausentes ou diferentes do manifest da rodada do Bloco 8: {bad}")
        folder = FORMATION / run
        if folder.exists():
            raise SystemExit(f"{folder} já existe")
        new = json.loads(json.dumps(cfg))
        new["inputs"]["market_capitalization"] = plain(CAPITALIZATION)
        new["output"] = str(folder / "resultado")
        changed = sorted(k for k in set(cfg) | set(new) if cfg.get(k) != new.get(k))
        changed_inputs = sorted(k for k in cfg["inputs"] if cfg["inputs"][k] != new["inputs"][k])
        if changed != ["inputs", "output"] or changed_inputs != ["market_capitalization"]:
            raise SystemExit(f"{run}: a configuração mudou além da capitalização e da saída: {changed} {changed_inputs}")
        writes[folder] = new
        summary[run] = {"origem": str(old / "formacao.json").replace("\\", "/"), "origem_sha256": compute_file_sha256(old / "formacao.json"),
                        "configuracao": str(folder / "formacao.json").replace("\\", "/"), "insumos_conferidos": checked,
                        "capitalizacao": {"antes": compute_file_sha256(OLD_CAPITALIZATION), "depois": compute_file_sha256(CAPITALIZATION)},
                        "codigo_identidade_bloco8": manifest.get("code_identity")}
    for folder, new in writes.items():
        folder.mkdir(parents=True)
        (folder / "formacao.json").write_text(json.dumps(new, ensure_ascii=False, indent=1) + "\n", encoding="utf8")
    out.mkdir(exist_ok=True)
    (out / "configuracao.json").write_text(json.dumps(summary, ensure_ascii=False, indent=1) + "\n", encoding="utf8")
    print(json.dumps({k: v["configuracao"] for k, v in summary.items()}, ensure_ascii=False))


if __name__ == "__main__":
    main()
