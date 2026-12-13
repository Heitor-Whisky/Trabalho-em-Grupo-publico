"""Bloco 8, etapa 8.0: as receitas de mercado que a limpeza 25ca24c4 (24/10/2026) tirou da árvore, restauradas do commit anterior, byte a byte.

Executar da raiz: python data/audits/bloco8_20261126/restaurar_receitas.py
Elas não são executadas daqui: servem de molde para marketdata/live/market.py (8.1), que as promove a funções com caminhos explícitos.
Cada arquivo sai do git (git show <commit>:<caminho>) para receitas/<caminho original> (um texto .md ganha .txt, porque os links dele são
relativos ao lugar original); o recibo receitas/restauradas.json guarda o commit, o
sha256 do blob e o do arquivo gravado, que têm de ser iguais. A v15 fez o mesmo com o construtor da série B3 v12 (serie_b3_v15_20261024/LEIA_ME.md).
"""
import hashlib
import json
import subprocess
from pathlib import Path

ROOT = Path.cwd()
O = Path(__file__).resolve().parent / "receitas"
COMMIT = "25ca24c4^"
RECEITAS = {
    "data/research/precos_yahoo_v12_20261017/gerar_pedido.py": "pedido de extração do Yahoo para os símbolos novos",
    "data/research/precos_yahoo_v12_20261017/consolidar.py": "consolidação das capturas do Yahoo em precos.parquet e fontes.csv",
    "data/research/precos_yahoo_v12_20261017/LEIA_ME.md": "texto da coleta do Yahoo v12",
    "data/research/eventos_b3_v12_20261017/coletar_eventos.py": "coleta dos proventos e eventos em ações na consulta pública da B3",
    "data/research/eventos_b3_v12_20261017/LEIA_ME.md": "texto da coleta de eventos v12",
    "data/audits/formacao_v12_20261017/candidatos/preparar_candidatos_v12.py": "candidatos: papéis, classes, janelas e antecessores",
    "data/audits/formacao_v11_20261004/liquidez_cotahist/montar_volumes.py": "volumes de liquidez da COTAHIST",
}


def main():
    O.mkdir(exist_ok=True)
    recibo = {"commit": subprocess.run(["git", "rev-parse", COMMIT], capture_output=True, text=True, cwd=ROOT, check=True).stdout.strip(), "arquivos": {}}
    for caminho, papel in RECEITAS.items():
        conteudo = subprocess.run(["git", "show", f"{COMMIT}:{caminho}"], capture_output=True, cwd=ROOT, check=True).stdout
        destino = O / (caminho + ".txt" if caminho.endswith(".md") else caminho)  # um .md restaurado tem links relativos ao lugar original
        destino.parent.mkdir(parents=True, exist_ok=True)
        destino.write_bytes(conteudo)
        sha = hashlib.sha256(destino.read_bytes()).hexdigest()
        if sha != hashlib.sha256(conteudo).hexdigest():
            raise SystemExit(f"{caminho}: o arquivo gravado difere do blob")
        recibo["arquivos"][caminho] = {"papel": papel, "gravado_em": destino.relative_to(O).as_posix(), "sha256": sha, "bytes": len(conteudo)}
    (O / "restauradas.json").write_text(json.dumps(recibo, ensure_ascii=False, indent=1) + "\n", encoding="utf8")
    print(json.dumps({"commit": recibo["commit"], "arquivos": len(recibo["arquivos"])}, ensure_ascii=False))


if __name__ == "__main__":
    main()
