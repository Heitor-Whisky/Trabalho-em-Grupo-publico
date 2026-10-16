"""E17a, passo auxiliar: para cada alvo (ticker e data ex), lista os trechos dos textos baixados (textos/) que citam proporção,
razão ou data ex do evento em ações, para a leitura que preenche EVENTOS em decidir.py. Só lê arquivos desta pasta.

Saída: tmp/trechos_candidatos.txt. Uso (da raiz, P314, PYTHONUTF8=1):
    python data/audits/revisao_v11_1_20261004/evidencias/E17a_quebras_eventos_acoes/trechos_candidatos.py
"""
import json
import re
from pathlib import Path

PASTA = Path(__file__).resolve().parent
PADRAO = re.compile(r"(?i)(.{0,220}(?:propor[çc][ãa]o|raz[ãa]o de|bonifica[çc][ãa]o de \d|\d+[,.]?\d*\s?%|para cada|"
                    r"ex[- ]?(?:direito|bonifica|grupamento|desdobramento)|negociad[ao]s? .{0,40}(?:ex|grupad|desdobrad)|a partir d[eo] dia).{0,260})")


def main():
    fontes = json.loads((PASTA / "fontes.json").read_text(encoding="utf-8"))
    por_alvo = {}
    for f in fontes:
        for a in f.get("alvos", [f["alvo"]]):
            por_alvo.setdefault(a, []).append(f)
    out = []
    for alvo in sorted(por_alvo):
        out.append(f"######## {alvo}")
        for f in sorted(por_alvo[alvo], key=lambda x: x["data_disponibilidade"]):
            t = (PASTA / "textos" / (Path(f["arquivo"]).stem + ".txt")).read_text(encoding="utf-8")
            t = " ".join(t.split())
            out.append(f"--- protocolo {f['protocolo_ipe']} ({f['data_disponibilidade']}, {f['motivo_selecao']}): {f['descricao'][:160]}")
            vistos = 0
            for m in PADRAO.finditer(t):
                out.append("   > " + m.group(1))
                vistos += 1
                if vistos >= 6:
                    break
            if not t:
                out.append("   > [sem texto extraído: PDF digitalizado]")
    (PASTA / "tmp" / "trechos_candidatos.txt").write_text("\n".join(out), encoding="utf-8")
    print(len(por_alvo), "alvos")


if __name__ == "__main__":
    main()
