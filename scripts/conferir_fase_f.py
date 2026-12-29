"""Conferência da preparação da rodada inteira da fase F, para a rodada6 (roteiro em docs/pesquisa/FASE_F_RODADA_INTEIRA.md).

Chamada antiga de ``scripts/conferir_rodada.py inicial rodada6``, com os mesmos argumentos, a mesma saída e o mesmo código de sempre. O que ela confere está em
marketdata/live/conferir_inicial.py, e o que é da rodada6, em config/conferencias/rodada6.json.

    python scripts/conferir_fase_f.py                         # contêiner ou PC: o que dá para conferir por arquivo
    python scripts/conferir_fase_f.py --pc --sha256           # no PC: também disco livre e sha256 dos insumos de config/insumos.json
    python scripts/conferir_fase_f.py --saida <arquivo.json>  # grava o relatório

Com algum item ``pendente`` a saída é 1, e a rodada não começa.
"""
import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from marketdata.live import conferir_rodada  # noqa: E402

RODADA = "rodada6"


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--pc", action="store_true", help="no PC: confere também data/, C:/motor_execucoes e o disco")
    parser.add_argument("--sha256", action="store_true", help="grava o sha256 de cada insumo que é arquivo")
    parser.add_argument("--ano-safra", type=int, help="primeiro ano da safra de sete anos (padrão 2020, uma safra baixada em 2026)")
    parser.add_argument("--saida", help="arquivo JSON do relatório")
    parser.add_argument("--variante", help="JSON que troca campos de f4_base (reserva se a coleta de janeiro falhar: config/fase_f/rodada6_ate_20261125.json)")
    args = parser.parse_args(argv)
    relatorio = conferir_rodada.inicial(conferir_rodada.parametros(RODADA, "inicial"), args.pc, args.sha256, args.ano_safra, args.variante, args.saida)
    return int(conferir_rodada.PENDENTE in relatorio["resumo"].values())


if __name__ == "__main__":
    raise SystemExit(main())
