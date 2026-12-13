"""Passo 4: a configuração da base viva com a capitalização da auditoria, copiada da rodada 3 do Bloco 8 (C:/motor_execucoes/bloco8_base_2/3/base.json, a que fez a viva_20261125).

Executar da raiz, depois de data/research/base_viva_auditoria_20261128/montar.py: python data/audits/auditoria_20261128/base_viva/configurar_base.py
Mudam só os três arquivos da formação B (panel, returns, fallback_panel: os de C:/motor_execucoes/auditoria_20261128_formacao/B/resultado), as marcas (row_flags: o marcas.csv
de base_viva_auditoria_20261128) e a saída (C:/motor_execucoes/auditoria_20261128_base/resultado). A configuração da rodada 3 tem de ser a copiada com a viva_20261125
(base_rodada.json), e cada insumo que não muda tem de ter o sha256 que o manifest da viva_20261125 registrou. Nenhum texto da configuração nova pode citar a formação ou as
marcas do Bloco 8. A pasta nova não pode existir.
Depois: python -m marketdata prepare-estimation C:/motor_execucoes/auditoria_20261128_base/base.json
Saída: base/configuracao.json.
"""
import json
from pathlib import Path

from comum import FORMATION, LAYERS, O, OLD_BASE, OLD_FORMATION, OLD_LAYERS, OLD_RUN, RUN, approved_formation, norm, plain

from marketdata.utils.files import compute_file_sha256

FORMATION_FILES = {"panel": "painel_formacao.parquet", "returns": "retornos_formacao.parquet", "fallback_panel": "demonstracoes_anteriores.parquet"}


def strings(value):
    if isinstance(value, dict):
        for v in value.values():
            yield from strings(v)
    elif isinstance(value, list):
        for v in value:
            yield from strings(v)
    elif isinstance(value, str):
        yield value


def main():
    approved_formation()
    old_path = OLD_RUN / "base.json"
    if compute_file_sha256(old_path) != compute_file_sha256(OLD_BASE / "base_rodada.json"):
        raise SystemExit("a configuração da rodada 3 do Bloco 8 difere da copiada com a viva_20261125")
    cfg = json.loads(old_path.read_text("utf8"))
    recorded = {norm(k): v for k, v in json.loads((OLD_BASE / "manifest.json").read_text("utf8"))["inputs"].items()}
    new = json.loads(json.dumps(cfg))
    replaced = {}
    for name, file in FORMATION_FILES.items():
        if norm(cfg["inputs"][name]) != norm(OLD_FORMATION / "B/resultado" / file):
            raise SystemExit(f"{name} da rodada 3 não é o da formação B do Bloco 8: {cfg['inputs'][name]}")
        new["inputs"][name] = str(FORMATION / "B/resultado" / file)
    if norm(cfg["inputs"]["row_flags"]) != norm(plain(OLD_LAYERS / "marcas.csv")):
        raise SystemExit(f"row_flags da rodada 3 não é o marcas.csv do Bloco 8: {cfg['inputs']['row_flags']}")
    new["inputs"]["row_flags"] = plain(LAYERS / "marcas.csv")
    new["output"] = str(RUN / "resultado")
    for name in [*FORMATION_FILES, "row_flags"]:
        p = Path(new["inputs"][name])
        replaced[name] = {"antes": cfg["inputs"][name], "depois": new["inputs"][name], "sha256": compute_file_sha256(p)}
    changed = sorted(k for k in set(cfg) | set(new) if cfg.get(k) != new.get(k))
    changed_inputs = sorted(k for k in set(cfg["inputs"]) | set(new["inputs"]) if cfg["inputs"].get(k) != new["inputs"].get(k))
    if changed != ["inputs", "output"] or changed_inputs != sorted([*FORMATION_FILES, "row_flags"]):
        raise SystemExit(f"a configuração mudou além da formação, das marcas e da saída: {changed} {changed_inputs}")
    stale = [s for s in strings(new) if "bloco8_formacao_2" in s or norm(s).endswith(norm("base_viva_bloco8_20261126/marcas.csv"))]
    if stale:
        raise SystemExit(f"a configuração nova ainda cita a formação ou as marcas do Bloco 8: {stale}")
    bad, checked = [], 0
    for name, value in new["inputs"].items():
        if name in replaced:
            continue
        for p in (value if isinstance(value, list) else [value]):
            checked += 1
            if recorded.get(norm(p)) != (compute_file_sha256(Path(p)) if Path(p).exists() else None):
                bad.append(f"{name}: {p}")
    if bad:
        raise SystemExit(f"insumos diferentes do manifest da viva_20261125: {bad}")
    if RUN.exists():
        raise SystemExit(f"{RUN} já existe")
    RUN.mkdir(parents=True)
    (RUN / "base.json").write_text(json.dumps(new, ensure_ascii=False, indent=1) + "\n", encoding="utf8")
    out = O / "base"
    out.mkdir(exist_ok=True)
    summary = {"origem": str(old_path).replace("\\", "/"), "origem_sha256": compute_file_sha256(old_path), "configuracao": str(RUN / "base.json").replace("\\", "/"),
               "trocados": replaced, "insumos_conferidos": checked}
    (out / "configuracao.json").write_text(json.dumps(summary, ensure_ascii=False, indent=1) + "\n", encoding="utf8")
    print(json.dumps({"configuracao": summary["configuracao"], "insumos_conferidos": checked}, ensure_ascii=False))


if __name__ == "__main__":
    main()
