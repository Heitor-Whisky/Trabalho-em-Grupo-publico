"""Limpeza de 04/10/2026: a área temporária C:/motor_execucoes depois da base v9 e do painel v10g.

Executar da raiz: python data/maintenance/limpeza_20261004/limpar.py [--apagar]
Sem --apagar, só grava o inventário. A pedido do pesquisador, C:/motor_execucoes é só de passagem: as rodadas pesadas
gravam lá, as saídas finais vêm para o projeto e o resto é apagado. Alvos:
- C:/motor_execucoes/v10g_20261003: as saídas finais já estão em data/audits/v10g_20261003, conferidas pelo sha256
  (copia_para_o_projeto.json); a conferência é refeita aqui antes de apagar. O resto são as saídas por etapa, o painel
  longo intermediário da regeneração e os caches de projeção da preparação;
- C:/motor_execucoes/v10g_piloto: o piloto de 11 companhias, registrado em data/audits/v10g_20261003/piloto_*.json;
- C:/motor_execucoes/desempenho_20261003/pit_completa: a validação PIT das 277 com o código novo; os registros pequenos
  estão em data/audits/desempenho_20261003/pit_completa_registros e as comparações em JSON, e a rodada v10g reproduziu
  as 277 idênticas a ela.
Recusa apagar se encontrar junção ou link simbólico dentro de um alvo (nunca segue junções).
Saídas: inventario.csv (arquivo, bytes), resumo.json.
"""
import csv
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

O = Path(__file__).resolve().parent
ROOT = O.parents[2]
TARGETS = [Path("C:/motor_execucoes/v10g_20261003"), Path("C:/motor_execucoes/v10g_piloto"),
           Path("C:/motor_execucoes/desempenho_20261003/pit_completa")]


def walk(root):
    links, files = [], []
    for dirpath, dirnames, filenames in os.walk(root, followlinks=False):
        for d in list(dirnames):
            p = Path(dirpath) / d
            if p.is_symlink() or p.is_junction():
                links.append(str(p)); dirnames.remove(d)
        for f in filenames:
            p = Path(dirpath) / f
            if p.is_symlink():
                links.append(str(p))
            else:
                files.append((str(p), p.stat().st_size))
    return links, files


def main():
    apply = "--apagar" in sys.argv
    rows, summary = [], {"alvos": {}}
    for t in TARGETS:
        if not t.exists():
            summary["alvos"][str(t)] = "não existe"
            continue
        if t.is_symlink() or t.is_junction():
            raise SystemExit(f"alvo é link ou junção: {t}")
        links, files = walk(t)
        if links:
            raise SystemExit(f"junção ou link dentro de {t}: {links[:5]}")
        rows += files
        summary["alvos"][str(t)] = {"arquivos": len(files), "bytes": sum(s for _, s in files)}
    with open(O / "inventario.csv", "w", newline="", encoding="utf8") as fh:
        w = csv.writer(fh); w.writerow(["arquivo", "bytes"]); w.writerows(rows)
    summary["total_bytes"] = sum(s for _, s in rows)
    if apply:
        check = subprocess.run([sys.executable, str(ROOT / "data/audits/v10g_20261003/conferir_copia.py")], cwd=ROOT, capture_output=True, text=True)
        if check.returncode != 0 or '"identica": true' not in check.stdout:
            raise SystemExit("a cópia da v10g no projeto não confere com a origem; nada foi apagado\n" + check.stdout + check.stderr)
        summary["conferencia_v10g_antes_de_apagar"] = json.loads(check.stdout.strip().splitlines()[-1])
        for t in TARGETS:
            if t.exists():
                shutil.rmtree(t)
        summary["apagados"] = [str(t) for t in TARGETS if not t.exists()]
        parent = Path("C:/motor_execucoes/desempenho_20261003")
        if parent.exists() and not any(parent.iterdir()):
            parent.rmdir(); summary["apagados"].append(str(parent) + " (vazia)")
    (O / "resumo.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf8")
    print(json.dumps({k: v for k, v in summary.items() if k != "conferencia_v10g_antes_de_apagar"}, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
