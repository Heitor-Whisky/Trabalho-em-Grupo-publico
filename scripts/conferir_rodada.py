"""As conferências de uma rodada, antes e depois dela, pelo pacote (marketdata/live/conferir_rodada.py).

    python -m marketdata conferir scripts/conferir_rodada.py inicial|leitura|catalogo <rodada> [argumentos]
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from marketdata.live.conferir_rodada import main  # noqa: E402

if __name__ == "__main__":
    raise SystemExit(main())
