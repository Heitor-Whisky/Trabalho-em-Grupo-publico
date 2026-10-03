"""Tempos por etapa e pico de memória de uma variante da amostra de desempenho.

Executar da raiz: python data/audits/desempenho_20261003/tempos.py <variante> [...]

Fontes:
- `execucao_<grupo>.log`: não é lido; os limites vêm dos próprios arquivos, que não dependem de quem lançou;
- horários de gravação: `<etapa>_config.json` (início da etapa), `companies/*.parquet` (fim de cada companhia),
  `full_fundamentals.parquet` (fim da etapa), `integration_partitions/*.parquet`, `analytical_wide.parquet`
  (fim da integração), `reintegrado/partitions/*.parquet` e `reintegrado/manifest.json` (fim da reintegração),
  `lacunas/manifest.json`;
- `<variante>/memoria.log`: memória livre por segundo (mínimo por trecho) e suspensões detectadas.
Grava tempos_<variante>.json.
"""
import json
import re
import sys
from datetime import datetime
from pathlib import Path

O = Path(__file__).resolve().parent
sys.path.insert(0, str(O))
from pastas import pasta


def mtime(p):
    return datetime.fromtimestamp(p.stat().st_mtime) if p.exists() else None


def span(a, b):
    return round((b - a).total_seconds(), 1) if a and b else None


def memory(log):
    rows, gaps = [], []
    if not log.exists():
        return rows, gaps
    day = None
    for line in log.read_text("utf8").splitlines():
        m = re.match(r"== (\d{4}-\d{2}-\d{2}) ", line)
        if m:
            day = m.group(1)
            continue
        m = re.match(r"(\d{2}:\d{2}:\d{2}) livre=([\d.]+)GB", line)
        if m and day:
            rows.append((datetime.fromisoformat(f"{day} {m.group(1)}"), float(m.group(2))))
        if "suspensão detectada" in line:
            gaps.append(line)
    return rows, gaps


def min_free(rows, start, end):
    vals = [v for t, v in rows if start and end and start <= t <= end]
    return min(vals) if vals else None


def run_times(root, rows):
    reg = root / "regeneracao"
    out = {"stages": {}}
    configs = sorted(reg.glob("*_config.json"), key=lambda p: p.stat().st_mtime)
    for cfg in configs:
        name = cfg.stem.removesuffix("_config")
        start = mtime(cfg)
        companies = sorted(mtime(p) for p in (reg / name / "companies").glob("*.parquet"))
        end = mtime(reg / name / "full_fundamentals.parquet")
        out["stages"][name] = {"seconds": span(start, end), "companies_done_seconds": span(start, companies[-1]) if companies else None,
                               "min_free_gb": min_free(rows, start, end)}
    last_stage_end = max((mtime(reg / s / "full_fundamentals.parquet") for s in out["stages"]), default=None)
    parts = sorted(mtime(p) for p in (reg / "integration_partitions").glob("*.parquet"))
    wide = mtime(reg / "analytical_wide.parquet")
    out["integration"] = {"seconds": span(last_stage_end, wide),
                          "partition_loop_seconds": span(parts[0], parts[-1]) if parts else None,
                          "min_free_gb": min_free(rows, last_stage_end, wide)}
    rein = root / "reintegrado"
    rparts = sorted(mtime(p) for p in (rein / "partitions").glob("*.parquet"))
    rend = mtime(rein / "manifest.json")
    if rparts:
        out["reintegration"] = {"seconds": span(wide, rend), "partition_loop_seconds": span(rparts[0], rparts[-1]),
                                "consolidation_seconds": span(rparts[-1], rend), "min_free_gb": min_free(rows, wide, rend)}
    gaps = mtime(root / "lacunas" / "manifest.json")
    if gaps:
        out["gaps"] = {"seconds": span(rend, gaps)}
    first = mtime(configs[0]) if configs else None
    final = gaps or rend or wide
    out["total_seconds"] = span(first, final)
    return out


def main():
    for variant in sys.argv[1:]:
        folder = pasta(variant)
        rows, gaps = memory(folder / "memoria.log")
        result = {"variant": variant, "suspensions": gaps, "runs": {}}
        for run in ["pit", "restated", "icpc09"]:
            if (folder / run / "regeneracao").exists():
                result["runs"][run] = run_times(folder / run, rows)
        result["total_seconds"] = round(sum(r["total_seconds"] or 0 for r in result["runs"].values()), 1)
        (O / f"tempos_{variant}.json").write_text(json.dumps(result, ensure_ascii=False, indent=2), "utf8")
        print(json.dumps(result, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
