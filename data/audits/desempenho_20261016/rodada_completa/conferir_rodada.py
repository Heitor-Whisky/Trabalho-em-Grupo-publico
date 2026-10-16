"""Confere a rodada completa de 16/10/2026 contra a rodada oficial v11.2, companhia a companhia (igualdade exata).

Executar da raiz, depois de rodar.sh (sem outra rodada pesada em curso: lê uma partição por vez):
    python data/audits/desempenho_20261016/rodada_completa/conferir_rodada.py [pasta_da_rodada]
A pasta padrão é o staging C:/motor_execucoes/desempenho_20261016. Compara com polars.equals, sem folga de ordem nem de tipo:
- pit e restated: regeneracao/integration_partitions e reintegrado/partitions (369 partições cada) e os dois analytical_wide;
- icpc09: regeneracao/individual/companies e o analytical_wide;
- lacunas de pit e restated: todas as tabelas Parquet de <rodada>/lacunas contra as da v11.2;
- manifestos: variáveis e catálogo da integração iguais (no catálogo, source_file aponta o arquivo da etapa dentro da pasta da própria rodada:
  compara-se o caminho relativo à pasta da rodada).
Grava conferencia_rodada.json nesta pasta, com o tempo de cada etapa (memoria.log) e os picos de memória por etapa
(regeneration_checkpoints.json). Termina com erro se algo diferir.
"""
import json
import re
import sys
from pathlib import Path

import polars as pl

ROOT = Path.cwd()
HERE = Path(__file__).resolve().parent
OFFICIAL = ROOT / "data/audits/v11_2_20261005"
NEW = Path(sys.argv[1]) if len(sys.argv) > 1 else Path("C:/motor_execucoes/desempenho_20261016")
PARTS = [("pit", "regeneracao/integration_partitions"), ("pit", "reintegrado/partitions"), ("restated", "regeneracao/integration_partitions"),
         ("restated", "reintegrado/partitions"), ("icpc09", "regeneracao/individual/companies")]
FILES = ["pit/regeneracao/analytical_wide.parquet", "pit/reintegrado/analytical_wide.parquet", "restated/regeneracao/analytical_wide.parquet",
         "restated/reintegrado/analytical_wide.parquet", "icpc09/regeneracao/analytical_wide.parquet"]


def same(a, b):
    return pl.read_parquet(a).equals(pl.read_parquet(b))


def stage_times(log):
    """Seconds of each finished stage in memoria.log (lines '== fim <etapa> <config>: <s> s')."""
    out = {}
    if log.exists():
        for line in log.read_text("utf8", errors="replace").splitlines():
            m = re.match(r"== fim (\w+) .*?(run|reintegrar)_(\w+)\.json: (\d+) s", line)
            if m:
                out.setdefault(f"{m.group(3)}_{m.group(1)}", []).append(int(m.group(4)))
    return out


def main():
    result = {"rodada": str(NEW), "oficial": str(OFFICIAL.relative_to(ROOT)), "partes": {}, "arquivos": {}, "lacunas": {}, "catalogo": {}}
    for run, sub in PARTS:
        old = {p.stem: p for p in (OFFICIAL / run / sub).glob("*.parquet")}
        new = {p.stem: p for p in (NEW / run / sub).glob("*.parquet")}
        differ = [c for c in sorted(old) if c in new and not same(new[c], old[c])]
        result["partes"][f"{run}/{sub}"] = {"oficial": len(old), "nova": len(new), "faltando": sorted(set(old) - set(new)),
                                            "so_na_nova": sorted(set(new) - set(old)), "diferentes": differ}
        print(run, sub, len(new), "/", len(old), "diferentes:", differ[:5], flush=True)
    for rel in FILES:
        result["arquivos"][rel] = same(NEW / rel, OFFICIAL / rel) if (NEW / rel).exists() else "ausente"
    for run in ("pit", "restated"):
        old = {p.name: p for p in (OFFICIAL / run / "lacunas").glob("*.parquet")}
        result["lacunas"][run] = {n: (same(NEW / run / "lacunas" / n, p) if (NEW / run / "lacunas" / n).exists() else "ausente") for n, p in sorted(old.items())}
        a = json.loads((NEW / run / "regeneracao/regeneration_manifest.json").read_text("utf8"))["integration"]
        b = json.loads((OFFICIAL / run / "regeneracao/regeneration_manifest.json").read_text("utf8"))["integration"]
        relative = lambda catalog: [{**x, "source_file": Path(x["source_file"]).as_posix().split(f"/{run}/regeneracao/", 1)[-1]} for x in catalog or []]
        result["catalogo"][run] = {k: a.get(k) == b.get(k) for k in ("observations", "variables", "rows")}
        result["catalogo"][run]["legacy_catalog_relativo_a_rodada"] = relative(a.get("legacy_catalog")) == relative(b.get("legacy_catalog"))
    result["tempos_s"] = stage_times(NEW / "memoria.log")
    peaks = {}
    for checkpoint in sorted(NEW.glob("*/regeneracao/*/regeneration_checkpoints.json")):
        state = json.loads(checkpoint.read_text())
        values = sorted((r.get("task_peak_gb") or 0) for r in state.values())
        key = f"{checkpoint.parts[-4]}/{checkpoint.parts[-2]}"
        peaks[key] = {"companhias": len(values), "pico_max_gb": values[-1] if values else None, "pico_mediano_gb": values[len(values) // 2] if values else None,
                      "segundos_somados": round(sum(r.get("seconds") or 0 for r in state.values()), 1)}
    result["memoria_e_tempo_por_etapa"] = peaks
    ok = (all(not p["diferentes"] and not p["faltando"] and not p["so_na_nova"] for p in result["partes"].values())
          and all(v is True for v in result["arquivos"].values()) and all(v is True for g in result["lacunas"].values() for v in g.values())
          and all(all(v.values()) for v in result["catalogo"].values()))
    result["identica_a_v11_2"] = ok
    (HERE / "conferencia_rodada.json").write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf8")
    print(json.dumps({k: result[k] for k in ("identica_a_v11_2", "arquivos", "catalogo", "tempos_s")}, ensure_ascii=False, indent=1))
    if not ok:
        raise SystemExit("a rodada difere da v11.2: ver conferencia_rodada.json")


if __name__ == "__main__":
    main()
