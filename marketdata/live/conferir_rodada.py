"""As três conferências de uma rodada, com a rodada como parâmetro: a inicial (antes de rodar), a da leitura e a do catálogo (sobre o release montado ou publicado).

    python -m marketdata conferir scripts/conferir_rodada.py inicial rodada6 --pc --sha256 --saida <arquivo.json>
    python -m marketdata conferir scripts/conferir_rodada.py leitura rodada6 --saida <arquivo.json>
    python -m marketdata conferir scripts/conferir_rodada.py catalogo rodada6 --release rodada6 --saida <arquivo.json>

O que é de cada rodada está em config/conferencias/<rodada>.json, uma parte por conferência. Saída 0: passou. 1: reprovou, ou há item pendente. 2: faltou
configuração, release ou insumo, e nada foi conferido. Fora do fecho de imports das rodadas (marketdata/utils/code_identity.py).
"""
import argparse
import importlib
import json
import sys
from pathlib import Path

from marketdata.live import conferir_inicial
from marketdata.live.conferir_inicial import FORA, PENDENTE, ROOT, SemInsumo

CONFIGS = "config/conferencias"
CAMPOS = {"inicial": {"fase_f", "versao_ff3", "primeiro_ano_da_safra", "documentos", "capitalizacao_sem_documento", "insumos_nao_lidos", "nao_sao_regra"},
          "leitura": {"release", "datas", "data_das_razoes", "data_dos_tickers", "universo", "pregoes", "fca", "omissoes_conhecidas"},
          "catalogo": {"release", "datas", "formacoes", "crescimento", "amostra", "data_da_amostra", "releases_sem_base"}}


def parametros(rodada: str, qual: str, root: Path = ROOT) -> dict:
    """A parte ``qual`` da configuração da rodada, com todos os campos que a conferência lê."""
    path = Path(root) / CONFIGS / f"{rodada}.json"
    if not path.is_file():
        raise SemInsumo(f"a rodada {rodada} não tem configuração das conferências: falta {CONFIGS}/{rodada}.json")
    par = json.loads(path.read_text("utf8")).get(qual)
    if par is None:
        raise SemInsumo(f"{CONFIGS}/{rodada}.json não tem a parte {qual}")
    if faltam := sorted(CAMPOS[qual] - set(par)):
        raise SemInsumo(f"{CONFIGS}/{rodada}.json, parte {qual}: faltam {faltam}")
    return par


def inicial(par: dict, no_pc: bool, sha: bool, ano=None, variante=None, saida=None) -> dict:
    """Confere, grava e imprime o resumo, como scripts/conferir_fase_f.py sempre fez."""
    relatorio = conferir_inicial.conferir(par, no_pc, sha, ano, variante)
    texto = json.dumps(relatorio, ensure_ascii=False, indent=1, default=str)
    if saida:
        Path(saida).write_text(texto, encoding="utf8")
    print(json.dumps(relatorio["resumo"], ensure_ascii=False, indent=1))
    return relatorio


def _sobre_o_release(qual: str, par: dict, release, saida: Path) -> int:
    """A conferência da leitura ou do catálogo. A camada de leitura só é importada aqui: a inicial não precisa dela."""
    from marketdata.fundamentals.release import ReleaseError

    try:
        resultado = importlib.import_module(f"marketdata.live.conferir_{qual}").conferir(par, release or par["release"])
    except ReleaseError as erro:
        raise SemInsumo(str(erro)) from None
    saida.write_text(json.dumps(resultado, ensure_ascii=False, indent=1, default=str), encoding="utf8")
    print(json.dumps({k: resultado[k] for k in ("release", "sem_conferencia", "tudo_ok")}, ensure_ascii=False))
    if not resultado["tudo_ok"]:
        print(f"conferência reprovada: veja {saida}", file=sys.stderr)
    return int(not resultado["tudo_ok"])


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(prog="conferir_rodada", description=__doc__.splitlines()[0])
    partes = parser.add_subparsers(dest="qual", required=True)
    antes = partes.add_parser("inicial", help="o que tem de estar pronto antes da rodada")
    antes.add_argument("rodada", help=f"nome do arquivo em {CONFIGS}")
    antes.add_argument("--pc", action="store_true", help="no PC: confere também data/, C:/motor_execucoes e o disco; aí, item que não se confere também reprova")
    antes.add_argument("--sha256", action="store_true", help="grava o sha256 de cada insumo que é arquivo")
    antes.add_argument("--variante", help="JSON que troca campos de f4_base")
    antes.add_argument("--saida", help="arquivo JSON do relatório")
    for nome, ajuda in (("leitura", "a leitura do release contra o painel dele"), ("catalogo", "os indicadores e os múltiplos por identidades")):
        depois = partes.add_parser(nome, help=ajuda)
        depois.add_argument("rodada", help=f"nome do arquivo em {CONFIGS}")
        depois.add_argument("--release", help="nome do release ou caminho absoluto da pasta com release.json (padrão: o da configuração)")
        depois.add_argument("--saida", type=Path, required=True, help="arquivo JSON do relatório")
    args = parser.parse_args(argv)
    try:
        par = parametros(args.rodada, args.qual)
        if args.qual == "inicial":
            estados = inicial(par, args.pc, args.sha256, variante=args.variante, saida=args.saida)["resumo"].values()
            return int(PENDENTE in estados or (args.pc and FORA in estados))
        return _sobre_o_release(args.qual, par, args.release, args.saida)
    except (SemInsumo, FileNotFoundError) as erro:
        print(f"conferência {args.qual} não feita: {erro}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
