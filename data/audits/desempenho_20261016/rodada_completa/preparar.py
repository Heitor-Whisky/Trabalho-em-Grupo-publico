"""Configurações da rodada completa de conferência (16/10/2026): as da rodada v11.2, só com outra saída no staging.

Executar da raiz: python data/audits/desempenho_20261016/rodada_completa/preparar.py
Lê data/audits/desempenho_20261003/configs/{run,reintegrar,lacunas}_*_v11_2.json e grava em configs/ (nesta pasta) as mesmas
configurações com C:/motor_execucoes/v11_2_20261005 trocado por C:/motor_execucoes/desempenho_20261016. Nada mais muda: seleção,
documentos, contas, regras, políticas, contrato, conhecimento diferido, corte do reapresentado.
"""
import json
from pathlib import Path

ROOT = Path.cwd()
HERE = Path(__file__).resolve().parent
SOURCE = ROOT / "data/audits/desempenho_20261003/configs"
OLD, NEW = "C:\\motor_execucoes\\v11_2_20261005", "C:\\motor_execucoes\\desempenho_20261016"


def main():
    out = HERE / "configs"
    out.mkdir(exist_ok=True)
    for kind in ("run", "reintegrar", "lacunas"):
        for run in ("pit", "restated", "icpc09"):
            src = SOURCE / f"{kind}_{run}_v11_2.json"
            if not src.exists():
                continue
            text = src.read_text("utf8")
            if OLD.replace("\\", "\\\\") not in text:
                raise SystemExit(f"{src.name}: saída da v11.2 não encontrada")
            cfg = json.loads(text.replace(OLD.replace("\\", "\\\\"), NEW.replace("\\", "\\\\")))
            (out / f"{kind}_{run}.json").write_text(json.dumps(cfg, ensure_ascii=False, indent=2), encoding="utf8")
            print(src.name, "->", f"configs/{kind}_{run}.json")


if __name__ == "__main__":
    main()
