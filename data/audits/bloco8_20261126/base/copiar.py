"""Bloco 8, etapa 8.6: a base viva (a rodada 3, C:/motor_execucoes/bloco8_base_2/3/resultado) copiada para data/live/bases/viva_<último pregão das safras>, onde o
release a lê (python -m marketdata atualizar base <rotulo> --base <pasta>).

Executar da raiz, depois de trava.py: python data/audits/bloco8_20261126/base/copiar.py
A pasta de destino não pode existir. Cada arquivo copiado tem de ter o sha256 do original; a configuração usada (config_used.json) e a da rodada (base.json, que a
trava lê) vão juntas, sem mudança: os caminhos dela são os da rodada.
"""
import json
import shutil
from pathlib import Path

from marketdata.utils.files import compute_file_sha256

ROOT = Path.cwd()
RUN = Path("C:/motor_execucoes/bloco8_base_2/3")
MARKET = ROOT / "data/research/mercado_vivo_bloco8_20261126/manifest.json"


def main():
    end = json.loads(MARKET.read_text("utf8"))["fim"].replace("-", "")
    target = ROOT / "data/live/bases" / f"viva_{end}"
    if target.exists():
        raise SystemExit(f"{target} já existe")
    shutil.copytree(RUN / "resultado", target)
    shutil.copy2(RUN / "base.json", target / "base_rodada.json")
    pairs = [(p, target / p.relative_to(RUN / "resultado")) for p in sorted((RUN / "resultado").rglob("*")) if p.is_file()] + [(RUN / "base.json", target / "base_rodada.json")]
    bad = [str(b) for a, b in pairs if compute_file_sha256(a) != compute_file_sha256(b)]
    if bad:
        raise SystemExit(f"cópia diferente do original: {bad}")
    print(json.dumps({"pasta": target.relative_to(ROOT).as_posix(), "arquivos": len(pairs)}, ensure_ascii=False))


if __name__ == "__main__":
    main()
