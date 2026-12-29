"""Junta a coleta da 6a e a da 6b numa só, porque `atualizar ebitda-divulgado` lê um par coleta e documentos. Para se um exercício se repete.

Uso: python juntar_coletas.py <pasta nova>
"""
import csv
import sys
from pathlib import Path

AQUI = Path(__file__).resolve().parent
ANTERIOR = AQUI.parent / "ebitda_divulgado_calibracao_20261129"


def ler(caminho):
    with caminho.open(encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def gravar(caminho, linhas, colunas):
    with caminho.open("w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, colunas, extrasaction="ignore")
        w.writeheader()
        w.writerows(linhas)


def main(saida):
    coletas = [ler(p / "coleta_final/coleta.csv") for p in (ANTERIOR, AQUI)]
    chaves = [{(r["company_id"], r["exercicio"]) for r in c} for c in coletas]
    if repetidas := chaves[0] & chaves[1]:
        raise SystemExit(f"exercícios nas duas coletas: {sorted(repetidas)}")
    documentos = [ler(p / "documentos_candidatos.csv") for p in (ANTERIOR, AQUI)]
    saida = Path(saida)
    saida.mkdir(parents=True)
    gravar(saida / "coleta.csv", coletas[0] + coletas[1], list(coletas[0][0]))
    gravar(saida / "documentos_candidatos.csv", documentos[0] + documentos[1], list(documentos[0][0]))
    print(f"{len(coletas[0])} + {len(coletas[1])} exercícios em {saida}")


if __name__ == "__main__":
    main(*sys.argv[1:])
