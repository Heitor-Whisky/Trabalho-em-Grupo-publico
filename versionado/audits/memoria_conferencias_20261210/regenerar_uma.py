"""Um processo: a etapa de uma companhia na regeneração (derived_regeneration._company_partition), com o código da pasta dada.
Uso: python regenerar_uma.py <pasta do código> <pedido.json> <saida.json>. Chamado por medir_regeneracao.py, um processo por companhia e código."""
import json
import sys
from pathlib import Path

codigo, pedido, saida = Path(sys.argv[1]).resolve(), json.loads(Path(sys.argv[2]).read_text("utf8")), Path(sys.argv[3])
sys.path.insert(0, str(codigo))
import marketdata  # noqa: E402
assert Path(marketdata.__file__).resolve().is_relative_to(codigo), marketdata.__file__
from marketdata.services.derived_regeneration import _company_partition  # noqa: E402

company, recibo = _company_partition(**pedido)
import psutil  # noqa: E402
info = psutil.Process().memory_info()
recibo["pico_processo_gb"] = round(getattr(info, "peak_wset", info.rss) / 1e9, 2)
saida.write_text(json.dumps(recibo, ensure_ascii=False), "utf8")
