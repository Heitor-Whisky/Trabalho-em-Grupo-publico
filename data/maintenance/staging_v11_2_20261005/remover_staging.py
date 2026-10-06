"""Remove as pastas de staging da rodada contábil v11.2 em C:/motor_execucoes, depois da cópia conferida (regra do staging, 04/10/2026).

Executar da raiz: python data/maintenance/staging_v11_2_20261005/remover_staging.py [--simular]
Alvos (explícitos):
- C:/motor_execucoes/v11_2_20261005: rodada v11.2 (PIT, reapresentada e ICPC 09 das 369: as 368 da v11 e a Smiles S.A.). As saídas finais e os registros foram copiados
  para data/audits/v11_2_20261005 e conferidos pelo sha256 (copia_para_o_projeto.json: 1.901 arquivos, identica = true). O que fica só
  aqui são as saídas por etapa (basic, legacy, current), o painel longo intermediário da regeneração, a projeção das companhias novas e
  a conferência de 2011-2025, todos refeitos pelo código a partir dos insumos (mesmo recorte da v10f e da v10g);
- C:/motor_execucoes/v11_2_piloto: piloto da Smiles e das três companhias de conferência; a rodada completa o substitui.
Proteções: não segue junções nem links (falha se achar algum), só remove dentro de C:/motor_execucoes, exige a cópia conferida e
registra cada arquivo (caminho e bytes) em removidos.csv; resumo.json traz os totais e os erros.
"""
import json
import os
import shutil
import stat
import sys
from pathlib import Path

ROOT = Path.cwd()
O = Path(__file__).resolve().parent
BASE = Path("C:/motor_execucoes")
TARGETS = [BASE / "v11_2_20261005", BASE / "v11_2_piloto"]
COPY = ROOT / "data/audits/v11_2_20261005/copia_para_o_projeto.json"


def is_link(path):
    st = os.lstat(path)
    return stat.S_ISLNK(st.st_mode) or bool(getattr(st, "st_file_attributes", 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT)


def inventory(target):
    rows, links = [], []
    for dirpath, dirnames, filenames in os.walk(target, followlinks=False):
        for d in list(dirnames):
            if is_link(Path(dirpath) / d):
                links.append(str(Path(dirpath) / d))
                dirnames.remove(d)
        for f in filenames:
            p = Path(dirpath) / f
            if is_link(p):
                links.append(str(p))
                continue
            rows.append(dict(alvo=target.name, caminho=str(p.relative_to(BASE)).replace("\\", "/"), bytes=p.stat().st_size))
    return rows, links


def main():
    simulate = "--simular" in sys.argv[1:]
    copy = json.loads(COPY.read_text("utf8"))
    if not copy["identica"] or Path(copy["origem"]) != TARGETS[0]:
        raise SystemExit("cópia da v11.2 não conferida")
    rows, links, errors = [], [], []
    for target in TARGETS:
        if not target.exists():
            continue
        if is_link(target) or BASE not in target.resolve().parents:
            raise SystemExit(f"alvo fora de {BASE} ou é link: {target}")
        r, l = inventory(target)
        rows += r
        links += l
    if links:
        raise SystemExit(f"junções ou links encontrados: {links[:5]}")
    import csv
    with (O / ("removidos_simulacao.csv" if simulate else "removidos.csv")).open("w", newline="", encoding="utf8") as f:
        w = csv.DictWriter(f, fieldnames=["alvo", "caminho", "bytes"])
        w.writeheader()
        w.writerows(rows)
    if not simulate:
        for target in TARGETS:
            if target.exists():
                shutil.rmtree(target, onerror=lambda func, path, exc: errors.append(f"{path}: {exc[1]}"))
    summary = {"simulacao": simulate, "arquivos": len(rows), "bytes": sum(r["bytes"] for r in rows),
               "por_alvo": {t.name: dict(arquivos=sum(1 for r in rows if r["alvo"] == t.name), bytes=sum(r["bytes"] for r in rows if r["alvo"] == t.name))
                            for t in TARGETS},
               "erros": errors, "alvos_restantes": [str(t) for t in TARGETS if t.exists()] if not simulate else None,
               "copia_conferida": {"arquivo": str(COPY.relative_to(ROOT)), "arquivos": copy["arquivos"], "bytes": copy["bytes"]}}
    (O / ("resumo_simulacao.json" if simulate else "resumo.json")).write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf8")
    print(json.dumps(summary, ensure_ascii=False))


if __name__ == "__main__":
    main()
