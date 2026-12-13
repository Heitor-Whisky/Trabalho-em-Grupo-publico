"""E1, passo 3: trechos dos textos baixados que falam do valor recebido (preço por ação, relação de troca, resgate, leilão, falência), para leitura.

Lê os .txt tirados dos documentos da pasta própria (só texto) e grava, por companhia, <pasta>/<company_id>/_trechos.txt com cada trecho e o
documento de onde veio. Uso: python -I trechos.py <pasta_docs> [company_id ...]
"""
import re
import sys
from pathlib import Path

PADROES = [r"R\$\s?[\d.]+,\d{2,}[^.;\n]{0,60}por a[çc][ãa]o", r"por a[çc][ãa]o[^.;\n]{0,40}R\$\s?[\d.]+,\d{2,}", r"rela[çc][ãa]o de (troca|substitui)",
           r"pre[çc]o (da oferta|por a[çc][ãa]o|final|de aquisi)", r"para cada (1|uma) a[çc][ãa]o", r"a[çc][ãa]o(es)? (ordin[áa]ria|preferencial)s? de emiss[ãa]o d[ao] .{0,60}para cada",
           r"valor de resgate", r"leil[ãa]o (foi )?realizado", r"atualizad[oa] pela (taxa )?SELIC|corrigid[oa] pela", r"grupamento|desdobramento",
           r"decret(ou|ada) a fal[êe]ncia|convola", r"montante (total )?(de|a ser pago)"]
RX = re.compile("|".join(f"(?:{p})" for p in PADROES), re.I)


def main(pasta: str, *cias: str) -> None:
    raiz = Path(pasta)
    for d in sorted(p for p in raiz.iterdir() if p.is_dir() and (not cias or p.name in cias)):
        saida = []
        for t in sorted(d.glob("*.txt")):
            if t.name.startswith("_"):
                continue
            texto = re.sub(r"[ \t]+", " ", t.read_text(encoding="utf-8", errors="replace"))
            vistos = set()
            for m in RX.finditer(texto):
                a, b = max(0, m.start() - 220), min(len(texto), m.end() + 220)
                trecho = texto[a:b].replace("\n", " ")
                chave = trecho[150:300]
                if chave in vistos:
                    continue
                vistos.add(chave)
                saida.append(f"[{t.stem}] ...{trecho}...")
                if len(vistos) >= 12:
                    break
        (d / "_trechos.txt").write_text("\n".join(saida), encoding="utf-8")
        print(d.name, len(saida), "trechos")


if __name__ == "__main__":
    main(*sys.argv[1:])
