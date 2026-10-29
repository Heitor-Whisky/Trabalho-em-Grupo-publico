"""Quais camadas da entrega vigente uma cópia do repositório consegue refazer (desde a v15.5; a v16 estima pelo módulo, com estimation_config).

Uso, da raiz: python scripts/verificar_clone.py
Lê o catálogo (ENTREGA_FINAL/catalogo.json) e as configurações da entrega e, para cada camada, confere se os insumos existem nesta
cópia (e se estão no git):
1. estimação, análises e planilha a partir da base: a base (base_principal.parquet e o seu manifesto) e os scripts da estimação;
2. base a partir do painel e da formação: os insumos da configuração da base (prepare-estimation);
3. formação a partir dos preços e do painel: os insumos da configuração da formação;
4. painel a partir dos documentos da CVM (motor PIT): a camada analítica longa (analytical_long).
Desde a v15.5 os insumos da camada 2 (cerca de 53 MB) estão no git; os das camadas 3 e 4 (preços, séries da B3, versões do RAD, a camada
analítica de cerca de 2 GB) ficam só na máquina do pesquisador. Não altera nada; só informa.
"""
import json
import os
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def paths(value, folder):
    for x in value if isinstance(value, list) else [value]:
        if isinstance(x, str) and ("/" in x or "\\" in x):
            yield Path(os.path.normpath(folder / x)) if not os.path.isabs(x) else Path(x)


def layer(name, files, tracked):
    files = list(dict.fromkeys(files))
    missing = [f for f in files if not f.exists()]
    outside = [f for f in files if f.exists() and f.relative_to(ROOT).as_posix() not in tracked]
    return {"camada": name, "insumos": len(files), "ausentes": [f.relative_to(ROOT).as_posix() for f in missing][:10],
            "fora_do_git": len(outside), "reproduzivel_nesta_copia": not missing}


def main():
    out = subprocess.run(["git", "ls-files"], cwd=ROOT, capture_output=True, text=True, encoding="utf8")
    tracked = set(out.stdout.splitlines()) if out.returncode == 0 else set()
    c = json.loads((ROOT / "ENTREGA_FINAL/catalogo.json").read_text("utf8"))
    base = ROOT / c["didactic_base"]
    prep = ROOT / c["didactic_config"]
    cfg = json.loads(prep.read_text("utf8"))
    est = ROOT / c["estimation_results"]
    form_cfg = ROOT / c["formation_config"]
    fcfg = json.loads(form_cfg.read_text("utf8"))
    layers = [
        layer("1. estimação, análises e planilha a partir da base", [base / "base_principal.parquet", base / "manifest.json", base / "config_used.json"]
              + sorted(est.parent.glob("*.py"))  # scripts de versão (até a v15.5)
              + ([ROOT / c["estimation_config"]] if c.get("estimation_config") else []), tracked),  # módulo de estimação (desde a v16)
        layer("2. base a partir do painel e da formação", [p for v in cfg["inputs"].values() for p in paths(v, prep.parent)], tracked),
        layer("3. formação a partir dos preços e do painel", [p for v in fcfg["inputs"].values() for p in paths(v, form_cfg.parent)], tracked),
        layer("4. painel a partir dos documentos da CVM (motor PIT)", [ROOT / c["analytical_long"], ROOT / c["analytical_long_restated"]], tracked),
    ]
    for item in layers:
        state = "sim" if item["reproduzivel_nesta_copia"] else "não"
        print(f"{item['camada']}: {state} ({item['insumos']} insumos, {item['fora_do_git']} fora do git"
              + (f"; ausentes: {', '.join(item['ausentes'])}" if item["ausentes"] else "") + ")")
    return layers


if __name__ == "__main__":
    main()
