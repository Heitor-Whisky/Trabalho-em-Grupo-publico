"""v10f: a integração com gravação por companhia reproduz a integração anterior (rodada piloto).

Executar da raiz: python data/audits/v10f_20261002/teste_integracao/equivalencia_piloto.py
Refaz integrate_analytical (código atual) sobre os arquivos por etapa do piloto da v10f, que foi
integrado com o código anterior (sink_parquet), e compara linha a linha, na mesma ordem:
analytical_long, analytical_wide (por chave), cada partição de integração e as mudanças de receita do contrato.
Resultado em equivalencia_piloto.json; a saída temporária é apagada.
"""
import json
import shutil
from pathlib import Path

import polars as pl

from marketdata.services.analytical_export import integrate_analytical
from marketdata.utils.files import compute_file_sha256

ROOT = Path.cwd()
O = Path(__file__).resolve().parent
PILOT = ROOT / "data/audits/v10f_20261002/pit_piloto/regeneracao"


def main():
    run = json.loads((ROOT / "data/audits/v10f_20261002/run_pit_piloto.json").read_text("utf8"))
    out = O / "saida_equivalencia"
    if out.exists():
        shutil.rmtree(out)
    result = integrate_analytical(PILOT / "current/full_fundamentals.parquet", {"round7": PILOT / "basic/full_fundamentals.parquet"},
                                  out / "analytical_long.parquet", out / "analytical_wide.parquet", run["integration"]["dependency_contract"])
    check = {}
    for name in ["analytical_long.parquet", "analytical_wide.parquet", "integration_recipe_changes.parquet"]:
        a, b = pl.read_parquet(PILOT / name), pl.read_parquet(out / name)
        if name == "analytical_wide.parquet":
            # The wide table's row order comes from an inner join without maintained order (never sorted,
            # before or after this change); the reintegration rewrites it sorted. Compare by key.
            a, b = a.sort("company_id", "reference_date"), b.sort("company_id", "reference_date")
        check[name] = {"rows": [a.height, b.height], "same_schema": a.schema == b.schema, "equal": a.equals(b)}
    parts = sorted(p.name for p in (PILOT / "integration_partitions").glob("*.parquet"))
    check["integration_partitions"] = {"files": len(parts), "equal": all(
        pl.read_parquet(PILOT / "integration_partitions" / n).equals(pl.read_parquet(out / "integration_partitions" / n)) for n in parts),
        "same_names": parts == sorted(p.name for p in (out / "integration_partitions").glob("*.parquet"))}
    check["result"] = {k: v for k, v in result.items() if k != "legacy_catalog"}
    check["code_sha256"] = compute_file_sha256(ROOT / "marketdata/services/analytical_export.py")
    check["all_equal"] = all(v["equal"] for k, v in check.items() if isinstance(v, dict) and "equal" in v)
    (O / "equivalencia_piloto.json").write_text(json.dumps(check, ensure_ascii=False, indent=2, default=str), encoding="utf8")
    shutil.rmtree(out)
    print(json.dumps(check, ensure_ascii=False, default=str))


if __name__ == "__main__":
    main()
