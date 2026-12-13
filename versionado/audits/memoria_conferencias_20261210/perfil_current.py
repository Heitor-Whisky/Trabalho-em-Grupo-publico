"""Parte 3 da medição de memória (10/12/2026): onde vai a memória do current de uma companhia (a 015539 passa de 4 GB).

    python -m marketdata conferir --teto 4 data/audits/memoria_conferencias_20261210/perfil_current.py <pasta de saída> <clone do projeto> <visão> <companhia> [tracemalloc]

Refaz os passos de derived_regeneration._company_partition com o código deste worktree (a mesma configuração ativa da rodada4, em scratch, como
medir_regeneracao.py), medindo a memória residente depois de cada passo e de cada observação, quantos registros e quantos bytes de
calculation_json cada observação devolve, e, com "tracemalloc", o pico de alocações dentro de cada transform e as 25 linhas do código que mais
seguram memória no ponto de maior retenção. Nada é gravado fora da pasta de saída; a partição não é gravada."""
import gc
import json
import sys
import threading
import time
import tracemalloc
from pathlib import Path

import polars as pl
import psutil

sys.path.insert(0, str(Path(__file__).resolve().parent))
import medir_regeneracao as mr  # noqa: E402  (só as funções: importado, o módulo não mede nada)

OUT, REPO, VISAO, CIA = Path(sys.argv[1]), Path(sys.argv[2]), sys.argv[3], sys.argv[4]
TRACE = len(sys.argv) > 5 and sys.argv[5] == "tracemalloc"
OUT.mkdir(parents=True, exist_ok=True)
proc = psutil.Process()
pico = [0]


def ler():
    while True:
        pico[0] = max(pico[0], proc.memory_info().rss)
        time.sleep(0.02)


threading.Thread(target=ler, daemon=True).start()
gb = lambda b: round(b / 1e9, 3)  # noqa: E731
passos = []


def marca(nome, **extra):
    gc.collect()
    passos.append({"passo": nome, "rss_gb": gb(proc.memory_info().rss), "pico_ate_aqui_gb": gb(pico[0]), **extra})
    print(passos[-1], flush=True)


if TRACE:
    tracemalloc.start(8)
marca("inicio")
stage, raiz, ativa, documentos = mr.etapa(VISAO)
preservar = (str(raiz / stage["preserve_stage"] / "companies" / f"{CIA}.parquet")
             if stage.get("preserve_stage") and json.loads(ativa.read_text("utf8")).get("preserve_variables") else None)
from marketdata.services import derived_regeneration as dr  # noqa: E402
import os  # noqa: E402
os.chdir(REPO)  # os caminhos relativos do dicionário (evidências de layout) resolvem no clone principal, como em medir_regeneracao (ajuste do PC, parte 3)
service = dr._service(stage["engine"], str(ativa), preservar)
marca("servico", preservados=len(getattr(service, "preserved", {}) or {}))
docs = pl.scan_parquet(documentos).filter(pl.col("company_id") == CIA).collect().to_dicts()
marca("documentos", n=len(docs))
contas = pl.scan_parquet(mr.resolver(stage["accounts"])).filter(pl.col("company_id") == CIA).collect()
marca("contas_frame", n=contas.height, mb_arrow=round(contas.estimated_size() / 1e6, 1))
rows = contas.to_dicts()
del contas
marca("contas_dicts", n=len(rows))
result = dr._Records()
obs_list = list(getattr(service, "select_observations", service.observations)(docs))
marca("observacoes", n=len(obs_list))
por_obs, maior, foto = [], 0, None
for obs in obs_list:
    if TRACE:
        tracemalloc.reset_peak()
    t0 = time.perf_counter()
    out = service.transform(rows, docs, obs)
    calc = sum(len(r.get("calculation_json") or "") for r in out)
    item = {"obs": str(obs.get("reference_date") if isinstance(obs, dict) else obs)[:40], "registros": len(out), "mb_calculation_json": round(calc / 1e6, 1),
            "segundos": round(time.perf_counter() - t0, 2), "rss_gb": gb(proc.memory_info().rss)}
    if TRACE:
        atual, pico_t = tracemalloc.get_traced_memory()
        item.update(tracemalloc_atual_gb=gb(atual), tracemalloc_pico_no_transform_gb=gb(pico_t))
        if atual > maior:
            maior, foto = atual, tracemalloc.take_snapshot()
    result.extend(out)
    del out
    por_obs.append(item)
    print(item, flush=True)
marca("fim_transform", blocos=len(result.parts), pendentes=len(result.rows))
frame = result.frame()
marca("frame", linhas=frame.height, mb_arrow=round(frame.estimated_size() / 1e6, 1))
res = {"visao": VISAO, "company_id": CIA, "tracemalloc": TRACE, "passos": passos, "por_observacao": por_obs, "pico_gb": gb(pico[0]),
       "peak_wset_gb": gb(getattr(proc.memory_info(), "peak_wset", 0))}
if foto is not None:
    res["linhas_que_mais_seguram"] = [{"onde": str(s.traceback[0]), "mb": round(s.size / 1e6, 1), "blocos": s.count} for s in foto.statistics("lineno")[:25]]
    res["pilhas_que_mais_seguram"] = [{"pilha": [str(f) for f in s.traceback], "mb": round(s.size / 1e6, 1)} for s in foto.statistics("traceback")[:8]]
(OUT / f"perfil_{VISAO}_{CIA}{'_tracemalloc' if TRACE else ''}.json").write_text(json.dumps(res, ensure_ascii=False, indent=1, default=str), "utf8")
print("pico", res["pico_gb"], "GB", flush=True)
