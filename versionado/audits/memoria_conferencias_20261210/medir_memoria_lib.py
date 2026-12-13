"""Funções da medição de memória de 10/12/2026, rodadas cada uma num processo novo por marketdata.live.conferencia.tarefa."""
import json
import threading
import time
from pathlib import Path


class _Pico:
    """Maior memória residente deste processo enquanto o bloco roda (lida a cada 50 ms; no Windows, também o peak_wset do processo)."""

    def __enter__(self):
        import psutil
        self.p, self.pico, self.parar = psutil.Process(), 0, threading.Event()
        self.base = self.p.memory_info().rss

        def ler():
            while not self.parar.is_set():
                self.pico = max(self.pico, self.p.memory_info().rss)
                self.parar.wait(0.05)
        self.t = threading.Thread(target=ler, daemon=True)
        self.t.start()
        return self

    def __exit__(self, *exc):
        self.parar.set()
        self.t.join()
        info = self.p.memory_info()
        self.gb = round(max(self.pico, getattr(info, "peak_wset", 0)) / 1e9, 2)


def jeito_antigo(origem, contrato, destino):
    """Como as conferências K2/K3 faziam: a partição guardada, apply_contract (saída inteira em memória) sobre um clone, e a saída gravada."""
    import polars as pl
    from marketdata.services.analytical_contract import apply_contract
    c = json.loads(Path(contrato).read_text("utf8"))
    with _Pico() as pico:
        inicio = time.perf_counter()
        frame0 = pl.read_parquet(origem)
        o, _ = apply_contract(frame0.clone(), c)
        o.write_parquet(destino)
        del o, frame0
    return {"pico_gb": pico.gb, "segundos": round(time.perf_counter() - inicio, 1)}


def custo_do_contrato(contrato):
    """Memória para ler o contrato em Python (a trava de provas inteira entra em cada processo da reintegração)."""
    import gc
    texto = Path(contrato).read_text("utf8")
    with _Pico() as pico:
        import psutil
        antes = psutil.Process().memory_info().rss
        c = json.loads(texto)
        gc.collect()
        depois = psutil.Process().memory_info().rss
    aq = c.get("accepted_quarters", {})
    partes = {k: len(json.dumps(v)) for k, v in aq.items() if isinstance(v, (dict, list))}
    return {"bytes_arquivo": len(texto.encode("utf8")), "mb_em_python": round((depois - antes) / 1e6, 1), "pico_gb": pico.gb,
            "bytes_por_chave_accepted_quarters": dict(sorted(partes.items(), key=lambda kv: -kv[1])[:8])}
