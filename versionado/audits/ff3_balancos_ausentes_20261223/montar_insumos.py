"""Declara na FF3 2.25 os balanços que o baixar_balancos.py guardou, arquivo a arquivo (sha256 e bytes), e monta a configuração que os lê.

Uso, na raiz do checkout:
  python versionado/audits/ff3_balancos_ausentes_20261223/montar_insumos.py --lista <csv> --baixados <pasta> --destino <pasta> --saida-ff3 <pasta da rodada> --copia <pasta> [--primeiros N] [--config <json>]

--destino recebe v2_25_pacote.json e insumos_v2_25.csv, os do checkout mais os balanços; os do checkout não mudam. Os arquivos são
copiados para --copia, a pasta que a etapa e02 lê: ela lê a pasta inteira, e a vigia recusa arquivo não declarado. Com --primeiros, só os N primeiros da lista
entram (o ensaio, com o download ainda andando). Com --config, os balanços se somam aos daquela configuração: é assim que
a segunda lista (4.295) entra depois da primeira (7.687). Cada arquivo é conferido contra o manifesto. Para se um documento do conjunto falta. Os divergentes ficam de fora
e saem no resumo, salvo os que só diferem no código CVM (registro antigo da mesma companhia): esses entram, e o e02 confere o código contra o índice da CVM, onde
para se for de outra companhia."""
import argparse
import csv
import hashlib
import json
import re
import shutil
from pathlib import Path

CONFIG = Path("config/ff3/v2_25_pacote.json")


def escolher(lista, manifesto, primeiros=None):
    """Os registros do manifesto dos documentos da lista, na ordem dela, e os divergentes. O manifesto guarda também as tentativas que falharam."""
    prontos = {r["doc_id"]: r for r in manifesto if r["situacao"] in ("ok", "sem_composicao", "divergente")}
    pedidos = [r["doc_id"] for r in lista[:primeiros]]
    if faltam := [d for d in pedidos if d not in prontos]:
        raise SystemExit(f"{len(faltam)} documentos ainda sem baixar, por exemplo {faltam[:5]}")
    registros = [prontos[d] for d in pedidos]
    entra = [bool(r["arquivo"]) and (r["situacao"] != "divergente" or re.fullmatch(r"company_id=BR_CVM_[^;]+", r["divergencia"])) for r in registros]
    return [r for r, e in zip(registros, entra) if e], [r for r, e in zip(registros, entra) if not e]


def conferir(registros, baixados, copia):
    """As linhas da declaração, com o arquivo lido de novo do disco e copiado."""
    linhas = []
    for r in registros:
        origem = baixados / r["arquivo"]
        conteudo = origem.read_bytes()
        if hashlib.sha256(conteudo).hexdigest() != r["sha256_arquivo"]:
            raise SystemExit(f"arquivo diferente do manifesto: {origem}")
        destino = copia / "docs" / origem.name
        destino.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(origem, destino)
        linhas.append({"caminho": destino.as_posix(), "sha256": r["sha256_arquivo"], "bytes": len(conteudo)})
    return sorted(linhas, key=lambda r: r["caminho"])


def ler(arquivo):
    with open(arquivo, encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def main():
    p = argparse.ArgumentParser()
    for nome in ("--lista", "--baixados", "--destino", "--saida-ff3", "--copia"):
        p.add_argument(nome, required=True, type=Path)
    p.add_argument("--primeiros", type=int)
    p.add_argument("--config", type=Path, default=CONFIG)
    a = p.parse_args()
    if a.copia.exists() and any(a.copia.iterdir()):
        raise SystemExit(f"a pasta da cópia já tem arquivos: {a.copia}")
    escolhidos, fora = escolher(ler(a.lista), ler(a.baixados / "manifesto.csv"), a.primeiros)
    novas = conferir(escolhidos, a.baixados, a.copia)
    dados = json.loads(a.config.read_text("utf8"))
    declarados = ler(dados["insumos_declarados"])
    a.destino.mkdir(parents=True, exist_ok=True)
    declaracao = a.destino / "insumos_v2_25.csv"
    with open(declaracao, "w", encoding="utf8", newline="") as f:
        w = csv.DictWriter(f, ["caminho", "sha256", "bytes"], lineterminator="\n")
        w.writeheader()
        w.writerows(declarados + novas)
    pastas = dados["documentos_extra"]
    dados.update(saida=a.saida_ff3.as_posix(), insumos_declarados=declaracao.resolve().as_posix(),
                 documentos_extra=([pastas] if isinstance(pastas, str) else pastas) + [a.copia.as_posix()])
    (a.destino / CONFIG.name).write_text(json.dumps(dados, ensure_ascii=False, indent=1) + "\n", encoding="utf8", newline="\n")
    print(f"declarados {len(declarados)} + {len(novas)} | sem_composicao {sum(r['situacao'] == 'sem_composicao' for r in escolhidos)} | código CVM diferente {[r['doc_id'] for r in escolhidos if r['situacao'] == 'divergente']} | fora {[r['doc_id'] for r in fora]}")


if __name__ == "__main__":
    main()
