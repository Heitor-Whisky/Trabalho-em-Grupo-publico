"""Tempo do motor contábil por etapa e companhia, com o código desta pasta de trabalho ou com outro (antes/depois), em série.

Executar da raiz, sem rodada pesada em curso:
    python data/audits/desempenho_20261016/medicoes/medir_motor.py <rótulo> [--codigo <pasta com marketdata/>]
Com --codigo, o pacote marketdata vem dessa pasta (um worktree do commit anterior, por exemplo); as regras e os insumos são os mesmos,
lidos da raiz. Para cada rodada (pit, restated), etapa (basic, legacy, current) e companhia de COMPANIES, constrói o serviço da etapa
uma vez (fora da medição), lê as linhas da companhia e mede só o laço de observações (service.transform), como a regeneração faz.
Usa as configurações ativas do piloto de desempenho (C:/motor_execucoes/piloto_desempenho/<rodada>/regeneracao/<etapa>_config.json)
e, na etapa current, o legado da companhia daquele piloto. Grava medicoes/motor_<rótulo>.json: segundos e registros por medição.
"""
import argparse
import json
import sys
import time
from pathlib import Path

ROOT = Path.cwd()
HERE = Path(__file__).resolve().parent
PILOT = Path("C:/motor_execucoes/piloto_desempenho")
COMPANIES = ["BR_CVM_009512", "BR_CVM_000094", "BR_CVM_021393"]


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("rotulo")
    parser.add_argument("--codigo", type=Path)
    parser.add_argument("--repeticoes", type=int, default=1)
    args = parser.parse_args()
    if args.codigo:
        sys.path.insert(0, str(args.codigo.resolve()))
    import marketdata
    import polars as pl
    from marketdata.services.derived_regeneration import ENGINES
    out = {"rotulo": args.rotulo, "codigo": str(Path(marketdata.__file__).resolve().parent), "medicoes": []}
    for run in ("pit", "restated"):
        cfg = json.loads((ROOT / f"data/audits/desempenho_20261016/piloto/run_{run}_piloto.json").read_text("utf8"))
        for stage in cfg["stages"]:
            active = PILOT / run / "regeneracao" / f"{stage['name']}_config.json"
            docs_all = pl.read_parquet(cfg["documents"])
            accounts = pl.read_parquet(stage["accounts"]).filter(pl.col("company_id").is_in(COMPANIES))
            service = None
            for company in COMPANIES:
                preserve = PILOT / run / "regeneracao" / stage["preserve_stage"] / "companies" / f"{company}.parquet" if stage.get("preserve_stage") else None
                if service is None:
                    service = ENGINES[stage["engine"]](active, preserve_source=str(preserve)) if stage["engine"] == "conventions" else ENGINES[stage["engine"]](active)
                elif stage["engine"] == "conventions":
                    service.load_preserved(str(preserve))
                docs = docs_all.filter(pl.col("company_id") == company).to_dicts()
                rows = accounts.filter(pl.col("company_id") == company).to_dicts()
                observations = list(getattr(service, "select_observations", service.observations)(docs))
                for repetition in range(args.repeticoes):
                    started = time.perf_counter()
                    records = sum(len(service.transform(rows, docs, o)) for o in observations)
                    seconds = round(time.perf_counter() - started, 2)
                    out["medicoes"].append(dict(rodada=run, etapa=stage["name"], companhia=company, repeticao=repetition, observacoes=len(observations),
                                                registros=records, segundos=seconds))
                    print(run, stage["name"], company, len(observations), records, seconds, flush=True)
    (HERE / f"motor_{args.rotulo}.json").write_text(json.dumps(out, ensure_ascii=False, indent=2), encoding="utf8")


if __name__ == "__main__":
    main()
