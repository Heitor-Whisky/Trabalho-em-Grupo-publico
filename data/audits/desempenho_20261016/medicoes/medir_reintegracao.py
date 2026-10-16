"""Tempo da reintegração (contrato de dependências) por partição, com o código desta pasta de trabalho ou com outro, em série.

Executar da raiz, sem rodada pesada em curso:
    python data/audits/desempenho_20261016/medicoes/medir_reintegracao.py <rótulo> [--codigo <pasta com marketdata/>]
Aplica o contrato da reintegração PIT da v11.2 (data/audits/desempenho_20261016/rodada_completa/configs/reintegrar_pit.json) às
partições de integração oficiais das companhias de COMPANIES (data/audits/v11_2_20261005/pit/regeneracao/integration_partitions), uma por
vez, como reintegrate_panel._one, e grava as saídas em C:/motor_execucoes/medir_reintegracao_<rótulo>. Grava medicoes/reintegracao_<rótulo>.json.
"""
import argparse
import json
import sys
import time
from pathlib import Path

ROOT = Path.cwd()
HERE = Path(__file__).resolve().parent
COMPANIES = ["BR_CVM_009512", "BR_CVM_000094", "BR_CVM_021393", "BR_CVM_002437"]


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("rotulo")
    parser.add_argument("--codigo", type=Path)
    args = parser.parse_args()
    if args.codigo:
        sys.path.insert(0, str(args.codigo.resolve()))
    import marketdata
    from marketdata.services.reintegrate_panel import _one
    cfg = json.loads((ROOT / "data/audits/desempenho_20261016/rodada_completa/configs/reintegrar_pit.json").read_text("utf8"))
    contract = json.loads(Path(cfg["contract"]).read_text("utf8"))
    out_dir = Path(f"C:/motor_execucoes/medir_reintegracao_{args.rotulo}")
    out_dir.mkdir(parents=True, exist_ok=True)
    out = {"rotulo": args.rotulo, "codigo": str(Path(marketdata.__file__).resolve().parent), "medicoes": []}
    for company in COMPANIES:
        source = ROOT / "data/audits/v11_2_20261005/pit/regeneracao/integration_partitions" / f"{company}.parquet"
        started = time.perf_counter()
        receipt = _one(str(source), str(out_dir / f"{company}.parquet"), contract)
        out["medicoes"].append(dict(companhia=company, segundos=round(time.perf_counter() - started, 2), linhas=receipt["rows"], sha256=receipt["sha256"]))
        print(company, out["medicoes"][-1], flush=True)
    (HERE / f"reintegracao_{args.rotulo}.json").write_text(json.dumps(out, ensure_ascii=False, indent=2), encoding="utf8")


if __name__ == "__main__":
    main()
