"""Perfil (cProfile) de uma etapa da regeneração para uma companhia, com os insumos congelados da v10f.

Executar da raiz, com PYTHONHASHSEED=0:
  python data/audits/desempenho_20261003/perfil.py <pit|restated|icpc09> <etapa> <company_id> [--legado <companies/X.parquet>]

Monta a configuração ativa da etapa como `derived_regeneration.regenerate` (políticas, conhecimento diferido,
início das observações, modo reapresentado), constrói o serviço uma vez (fora do perfil), lê as linhas da
companhia e mede só o laço de observações. Saídas em perfil/<rodada>_<etapa>_<company>.{prof,txt}; nada é gravado
nas pastas das rodadas.
"""
import argparse
import cProfile
import io
import json
import pstats
import tempfile
import time
from pathlib import Path

import polars as pl

from marketdata.services.derived_regeneration import ENGINES

ROOT = Path.cwd()
O = Path(__file__).resolve().parent
RUNS = {"pit": "run_pit_completo2.json", "restated": "run_restated_completo2.json", "icpc09": "run_icpc09_completo2.json"}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("run")
    parser.add_argument("stage")
    parser.add_argument("company")
    parser.add_argument("--legado", help="arquivo da etapa legacy da companhia (para a etapa current)")
    args = parser.parse_args()
    cfg = json.loads((ROOT / "data/audits/v10f_20261002" / RUNS[args.run]).read_text("utf8"))
    cfg["comparability_policy"] = str(ROOT / "data/audits/v10a_20260929/policy_B_v10a.json")
    cfg["scope_policy"] = str(ROOT / "data/audits/heranca_escopo_final_B_20260926/scope_policy.json")
    stage = next(s for s in cfg["stages"] if s["name"] == args.stage)
    settings = json.loads(Path(stage["config"]).read_text("utf8"))
    work = Path(tempfile.mkdtemp(prefix="perfil_", dir=O))
    settings["output"] = str(work / args.stage)
    for key in ("comparability_policy", "scope_policy", "deferred_knowledge", "observation_start", "vintage_mode", "snapshot_cutoff", "restated_start"):
        if cfg.get(key):
            settings[key] = cfg[key]
    if settings.get("preserve_variables"):
        if not args.legado:
            raise SystemExit("a etapa current preserva variáveis do legacy: informe --legado")
        settings["preserve_from"] = str(Path(args.legado).resolve())
    else:
        settings.pop("preserve_from", None)
    active = work / f"{args.stage}_config.json"
    active.write_text(json.dumps(settings, ensure_ascii=False, indent=2), "utf8")
    t = time.time()
    service = (ENGINES[stage["engine"]](active, preserve_source=settings.get("preserve_from"))
               if stage["engine"] == "conventions" else ENGINES[stage["engine"]](active))
    built = time.time() - t
    docs = pl.scan_parquet(cfg["documents"]).filter(pl.col("company_id") == args.company).collect().to_dicts()
    rows = pl.scan_parquet(stage["accounts"]).filter(pl.col("company_id") == args.company).collect().to_dicts()
    observations = getattr(service, "select_observations", service.observations)(docs)
    profile = cProfile.Profile()
    t = time.time()
    profile.enable()
    out = []
    for obs in observations:
        out.extend(service.transform(rows, docs, obs))
    profile.disable()
    elapsed = time.time() - t
    (O / "perfil").mkdir(exist_ok=True)
    name = f"{args.run}_{args.stage}_{args.company}"
    profile.dump_stats(O / "perfil" / f"{name}.prof")
    text = io.StringIO()
    stats = pstats.Stats(profile, stream=text).strip_dirs()
    text.write(f"serviço: {built:.1f} s; laço: {elapsed:.1f} s; observações: {len(observations)}; registros: {len(out)}; linhas de contas: {len(rows)}\n\n")
    stats.sort_stats("tottime").print_stats(35)
    stats.sort_stats("cumulative").print_stats(45)
    (O / "perfil" / f"{name}.txt").write_text(text.getvalue(), "utf8")
    print(text.getvalue()[:6000])
    for p in sorted(work.rglob("*"), reverse=True):
        p.unlink() if p.is_file() else p.rmdir()
    work.rmdir()


if __name__ == "__main__":
    main()
