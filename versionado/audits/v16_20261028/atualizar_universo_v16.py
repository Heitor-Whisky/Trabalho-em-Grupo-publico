"""Regera o universo v16 (data/research/round19/montar_universo_v16.py) com o motivo da Rumo Logística atualizado: a conversão RUMO3 ->
RAIL3 ficou documentada no IPE da CVM depois que o universo foi montado (Fase 4). Só o texto de review_reason muda.

Executar da raiz, depois da rodada contábil (que lê selecao_v16.parquet) e antes do release-panel:
    python data/audits/v16_20261028/atualizar_universo_v16.py
Trava: selecao_v16.parquet, companies_reference_v16.parquet e janelas_ticker_v16.csv saem byte a byte iguais (a rodada usou a seleção);
em universo_v16.parquet muda só review_reason da Rumo Logística. Saída: atualizacao_universo_v16.json nesta pasta.
"""
import json
import subprocess
import sys
from pathlib import Path

import polars as pl

from marketdata.utils.files import compute_file_sha256

ROOT = Path.cwd()
O = Path(__file__).resolve().parent
R19 = ROOT / "data/research/round19"
SAME = ["selecao_v16.parquet", "companies_reference_v16.parquet", "janelas_ticker_v16.csv"]
RUMO = "BR_CVM_023450"


def main():
    before = {n: compute_file_sha256(R19 / n) for n in SAME + ["universo_v16.parquet"]}
    old = pl.read_parquet(R19 / "universo_v16.parquet")
    run = subprocess.run([sys.executable, str(R19 / "montar_universo_v16.py")], capture_output=True, text=True)
    if run.returncode:
        raise SystemExit(run.stderr[-2000:])
    after = {n: compute_file_sha256(R19 / n) for n in before}
    new = pl.read_parquet(R19 / "universo_v16.parquet")
    changed = [c for c in old.columns if not old[c].equals(new[c])] if old.columns == new.columns and old.height == new.height else ["estrutura"]
    rows = old.with_row_index().filter(pl.col("review_reason").ne_missing(new["review_reason"]))["company_id"].to_list() if changed == ["review_reason"] else []
    res = {"iguais": {n: before[n] == after[n] for n in SAME}, "colunas_alteradas": changed, "linhas_alteradas": rows,
           "review_reason_rumo": new.filter(pl.col("company_id") == RUMO)["review_reason"].item(), "sha256": after}
    (O / "atualizacao_universo_v16.json").write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf8")
    print(json.dumps({k: v for k, v in res.items() if k != "sha256"}, ensure_ascii=False))
    if not all(res["iguais"].values()) or changed not in ([], ["review_reason"]) or rows not in ([], [RUMO]):
        raise SystemExit("a regeração do universo mudou mais que o motivo da Rumo Logística")


if __name__ == "__main__":
    main()
