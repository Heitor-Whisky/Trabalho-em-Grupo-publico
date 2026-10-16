"""Integridade da trilha por referência (lineage_mode "reference") de uma variante da amostra.

Executar da raiz: python data/audits/desempenho_20261003/verificar_referencias.py <variante> [--rodadas pit restated]

Para cada partição de saída de uma passada do contrato (integração: regeneracao/integration_partitions;
reintegração: reintegrado/partitions), lê as linhas cujo calculation_json declara lineage_mode = reference e confere,
na saída da passada que escreveu cada trilha (campo "contract"; uma receita não recalculada na reintegração mantém a
trilha da integração, que se resolve nas partições da integração):
- cada componente selecionado: existe, na mesma partição, a linha (company_id, reference_date, variable) do
  componente, e o sha256 do seu calculation_json é o registrado;
- a receita substituída: existe, na entrada da passada, a linha da mesma chave com o sha256 registrado. A entrada da
  integração é o estágio "current" (regeneracao/current/companies), cujo painel longo intermediário é sobrescrito; a da
  reintegração são as partições da integração.
Também mede o tamanho da trilha (bytes de calculation_json) por partição. Grava referencias_<variante>.json.
"""
import argparse
import hashlib
import json
from pathlib import Path

import polars as pl
import pyarrow.parquet as pq

O = Path(__file__).resolve().parent
import sys
sys.path.insert(0, str(O))
from pastas import pasta
KEY = ["company_id", "reference_date", "variable"]


def digest(text):
    return hashlib.sha256((text or "{}").encode()).hexdigest()


def hashes(path):
    """(company, date, variable) -> sha256 of calculation_json, read in small batches."""
    out = {}
    for batch in pq.ParquetFile(path).iter_batches(batch_size=256, columns=KEY + ["calculation_json"]):
        f = pl.from_arrow(batch)
        for c, d, v, text in f.iter_rows():
            out[(c, d, v)] = digest(text)
    return out


def check(output, passes):
    """References in ``output``. ``passes`` maps each contract version to the files where the references
    that pass wrote resolve: (file holding its operands' rows, file holding the superseded routes). Rows
    whose recipe was not recomputed in a later pass (only_if_dependency_changed) keep the earlier pass's
    lineage, so they resolve against that pass's output, not against this file."""
    cache = {}

    def lookup(path):
        if path is None:
            return None
        if path not in cache:
            cache[path] = hashes(path) if Path(path).exists() else {}
        return cache[path]
    stats = dict(rows=0, reference_rows=0, components=0, components_embedded=0, components_missing=0, components_mismatch=0,
                 superseded=0, superseded_embedded=0, superseded_missing=0, superseded_mismatch=0, unknown_pass=0,
                 lineage_bytes=0, by_pass={}, examples=[])
    for batch in pq.ParquetFile(output).iter_batches(batch_size=256, columns=KEY + ["calculation_json"]):
        f = pl.from_arrow(batch)
        for c, d, v, text in f.iter_rows():
            stats["rows"] += 1
            stats["lineage_bytes"] += len((text or "").encode())
            if not text or '"lineage_mode": "reference"' not in text:
                continue
            calc = json.loads(text)
            if calc.get("lineage_mode") != "reference":
                continue
            stats["reference_rows"] += 1
            version = calc.get("contract")
            stats["by_pass"][version] = stats["by_pass"].get(version, 0) + 1
            if version not in passes:
                stats["unknown_pass"] += 1
                continue
            components_file, superseded_file = passes[version]
            for comp in calc.get("selected_components", []):
                stats["components"] += 1
                if "calculation_json_sha256" not in comp:
                    stats["components_embedded"] += 1
                    continue
                found = lookup(components_file).get((c, d, comp["variable"]))
                if found is None:
                    stats["components_missing"] += 1
                elif found != comp["calculation_json_sha256"]:
                    stats["components_mismatch"] += 1
                    if len(stats["examples"]) < 5:
                        stats["examples"].append(dict(kind="component", key=[c, d, v], component=comp["variable"], contract=version))
            sup = calc.get("superseded_recipe") or {}
            if "calculation_json_sha256" in sup:
                stats["superseded"] += 1
                found = (lookup(superseded_file) or {}).get((c, d, v))
                if found is None:
                    stats["superseded_missing"] += 1
                elif found != sup["calculation_json_sha256"]:
                    stats["superseded_mismatch"] += 1
                    if len(stats["examples"]) < 5:
                        stats["examples"].append(dict(kind="superseded", key=[c, d, v], contract=version))
            elif sup:
                stats["superseded_embedded"] += 1
    return stats


def contract_version(path):
    return json.loads(Path(path).read_text("utf8"))["version"]


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("variante")
    parser.add_argument("--rodadas", nargs="+", default=["pit", "restated"])
    args = parser.parse_args()
    report = {}
    for run in args.rodadas:
        reg = pasta(args.variante) / run / "regeneracao"
        run_cfg = json.loads((O / "configs" / f"run_{run}_{args.variante}.json").read_text("utf8"))
        rein_cfg = json.loads((O / "configs" / f"reintegrar_{run}_{args.variante}.json").read_text("utf8"))
        first, second = contract_version(run_cfg["integration"]["dependency_contract"]), contract_version(rein_cfg["contract"])
        integration = reg / "integration_partitions"
        reintegrated = pasta(args.variante) / run / "reintegrado" / "partitions"
        for label, folder, passes_of in [
                ("integracao", integration, lambda f: {first: (f, reg / "current" / "companies" / f.name)}),
                ("reintegracao", reintegrated, lambda f: {second: (f, integration / f.name), first: (integration / f.name, None)})]:
            total = {}
            for f in sorted(folder.glob("*.parquet")):
                s = check(f, passes_of(f))
                for k, v in s.items():
                    if k == "examples":
                        total.setdefault(k, []).extend(v[: max(0, 5 - len(total.get(k, [])))])
                    elif k == "by_pass":
                        for kk, vv in v.items():
                            total.setdefault(k, {})[kk] = total.get(k, {}).get(kk, 0) + vv
                    else:
                        total[k] = total.get(k, 0) + v
            report[f"{run}/{label}"] = total
            print(run, label, {k: v for k, v in total.items() if k != "examples"}, flush=True)
    ok = all(v.get("components_missing", 0) == v.get("components_mismatch", 0) == v.get("superseded_missing", 0)
             == v.get("superseded_mismatch", 0) == v.get("unknown_pass", 0) == 0 for v in report.values())
    report["ok"] = ok
    (O / f"referencias_{args.variante}.json").write_text(json.dumps(report, ensure_ascii=False, indent=2), "utf8")
    print(json.dumps({"ok": ok}))


if __name__ == "__main__":
    main()
