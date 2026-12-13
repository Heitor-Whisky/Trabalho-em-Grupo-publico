"""Tarefa C1 (13/12/2026): os arquivos que saíram de pasta datada para versionado/insumos/ continuam achados por quem os lê.

Executar da raiz do projeto, com o branch do C1: python versionado/audits/insumos_c1_20261213/conferir_movidos.py [--saida <json>] [config ...]
Só leitura. Confere:
1. cada linha de versionado/insumos/movidos.csv: o destino existe e tem o sha256 registrado;
2. cada caminho escrito nas configurações gravadas que leem os insumos (as do motor da rodada5, a da base viva, as da formação da base,
   a receita da v17 e as da cadeia; outras podem ser dadas na linha de comando): achado por localizar, existe; e, quando o caminho
   antigo está no mapa movidos, chega ao destino novo com o mesmo sha256.
Saída: JSON com o resumo e as listas; código 1 se algum movido não confere ou se algum caminho citado não existe e não existia antes
(a lista "ausentes" traz os dois casos, com a marca "movido" quando o caminho é do mapa).
"""
import argparse
import csv
import glob
import json
import os
import sys
from pathlib import Path

from marketdata.utils.files import compute_file_sha256
from marketdata.utils.paths import _movido, localizar, project_root

PADRAO = ["C:/motor_execucoes/vivo_rodada5/configs/*.json", "data/live/bases/viva_20261125_rodada4/base_rodada.json",
          "data/live/bases/viva_20261125_rodada4/config_used.json", "C:/motor_execucoes/vivo_rodada4_base/formacao/*/formacao.json",
          "C:/motor_execucoes/vivo_rodada5_base/formacao/*/formacao.json", "C:/motor_execucoes/vivo_rodada5_base/base/base.json",
          "examples/prepare_didactic_panel_v17.json", "config/cadeia_base/*.json"]


def textos(valor):
    if isinstance(valor, dict):
        for v in valor.values():
            yield from textos(v)
    elif isinstance(valor, list):
        for v in valor:
            yield from textos(v)
    elif isinstance(valor, str) and ("/" in valor or "\\" in valor) and " " not in valor.strip() and len(valor) < 400:
        yield valor


def relativo(texto: str, raiz: Path):
    norm = texto.replace("\\", "/")
    prefixo = raiz.as_posix() + "/"
    if norm.startswith(prefixo):
        norm = norm[len(prefixo):]
    head, _, tail = norm.partition("/")
    return tail if head in ("data", "versionado") and tail else None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("configs", nargs="*")
    ap.add_argument("--saida", type=Path, default=Path("data/audits/insumos_c1_20261213/conferencia_movidos.json"))
    a = ap.parse_args()
    raiz = project_root()
    movidos, ruins = [], []
    with open(raiz / "versionado/insumos/movidos.csv", encoding="utf8", newline="") as fh:
        for r in csv.DictReader(fh):
            destino = raiz / r["destino"]
            ok = destino.exists() and compute_file_sha256(destino) == r["sha256"]
            movidos.append(r["destino"])
            if not ok:
                ruins.append(r["destino"])
    sha = {r["origem"].split("/", 1)[1]: r["sha256"] for r in csv.DictReader(open(raiz / "versionado/insumos/movidos.csv", encoding="utf8"))}
    lidos, citados, ausentes, redirecionados = [], 0, [], []
    for padrao in a.configs or PADRAO:
        p = padrao if os.path.isabs(padrao) else str(raiz / padrao)
        for arquivo in sorted(glob.glob(p)):
            lidos.append(arquivo)
            try:
                valor = json.loads(Path(arquivo).read_text(encoding="utf8"))
            except (OSError, ValueError) as erro:
                ausentes.append({"config": arquivo, "caminho": None, "erro": str(erro)})
                continue
            base = Path(arquivo).parent
            for t in textos(valor):
                tail = relativo(t, raiz)
                if tail is None and not os.path.isabs(t):
                    cand = os.path.normpath(base / t)
                    tail = relativo(cand, raiz)
                if tail is None:
                    continue
                citados += 1
                achado = Path(localizar(f"data/{tail}", raiz))
                novo = _movido(tail)
                if novo is not None and not (raiz / "versionado" / tail).exists() and not (raiz / "data" / tail).exists():
                    esperado = sha.get(tail)
                    certo = achado == raiz / "versionado" / novo and achado.exists() and (esperado is None or compute_file_sha256(achado) == esperado)
                    redirecionados.append({"config": arquivo, "caminho": t, "achado": achado.as_posix(), "ok": certo})
                    if not certo:
                        ausentes.append({"config": arquivo, "caminho": t, "movido": True})
                elif not achado.exists() and not any(c in tail for c in "*?"):
                    ausentes.append({"config": arquivo, "caminho": t, "movido": False})
    falhou = bool(ruins) or any(x.get("movido") for x in ausentes)
    saida = {"movidos": len(movidos), "movidos_sem_sha": ruins, "configs_lidas": lidos, "caminhos_citados": citados,
             "redirecionados": redirecionados, "ausentes": ausentes, "tudo_ok": not falhou}
    a.saida.parent.mkdir(parents=True, exist_ok=True)
    a.saida.write_text(json.dumps(saida, ensure_ascii=False, indent=1) + "\n", encoding="utf8")
    print(json.dumps({k: (len(v) if isinstance(v, list) else v) for k, v in saida.items()}, ensure_ascii=False))
    return 0 if not falhou else 1


if __name__ == "__main__":
    sys.exit(main())
