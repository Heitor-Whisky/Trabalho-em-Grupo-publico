"""Capitalização documental do FF3 com uma correção documentada (v12.2, 17/10/2026): a dupla contagem das PN convertidas da Copel.

Executar da raiz: python data/research/ff3_capitalizacao_v12_2_20261017/corrigir.py
Origem: a cópia congelada data/research/ff3_capitalizacao_20261016/capitalizacao_documental_contemporanea.parquet (não é alterada).
Achado (item 2 da revisão da auditoria independente da v12.1): na Copel (BR_CVM_014311), em 02 e 03/2026 (com o documento de 31/12/2025 já vigente), o FF3 soma as ON do documento de
31/12/2025 (2.982.810.590 emitidas, que já incluem as PNA e PNB convertidas: 1.300.347.300 ON + 1.682.463.291 PN do ITR de 30/09/2025) com as
PN do documento de 30/09/2025 (1.679.335.290 PNB e 3.128.000 PNA), valoradas ao preço da ON. As PN deixam de negociar na COTAHIST em 2025
(CPLE6 até 07/11/2025 e CPLE5 até 19/12/2025), e em 04/2026 o próprio FF3 passa a só ON. Correção: nesses dois meses, as PN saem
(q, me = 0) e me_documental = me_ON. Em 01/2026 o FF3 ainda usa o ITR de 30/09/2025 nas duas classes (sem dupla contagem; PN ao
preço defasado, como em 12/2025) e fica como está. Nenhuma outra linha muda.
Saídas: capitalizacao_documental_contemporanea.parquet (mesmo esquema), correcoes.csv (antes e depois) e manifest.json.
"""
import json
from pathlib import Path

import polars as pl

from marketdata.utils.files import compute_file_sha256

ROOT = Path.cwd()
O = Path(__file__).resolve().parent
SRC = ROOT / "data/research/ff3_capitalizacao_20261016/capitalizacao_documental_contemporanea.parquet"
COMPANY, MONTHS = "BR_CVM_014311", ["2026-02", "2026-03"]
PN = ["PN", "PNA", "PNB", "PNC", "PND"]


def main():
    c = pl.read_parquet(SRC)
    hit = (pl.col("company_id") == COMPANY) & pl.col("ano_mes").is_in(MONTHS)
    before = c.filter(hit)
    if before.filter(pl.col("finalidade") == "mensal").height != len(MONTHS):
        raise SystemExit("linhas mensais da Copel diferentes das esperadas")
    if not (before["emitidas_ON"] == 2982810590).all() or not (before["emitidas_PN"] == 1682463291).all():
        raise SystemExit("documentos da Copel diferentes dos conferidos")
    fix = [pl.when(hit).then(0.0).otherwise(pl.col(f"q_{k}")).alias(f"q_{k}") for k in PN if f"q_{k}" in c.columns]
    fix += [pl.when(hit).then(0.0).otherwise(pl.col(f"me_{k}")).alias(f"me_{k}") for k in PN if f"me_{k}" in c.columns]
    fix += [pl.when(hit).then(0.0).otherwise(pl.col("q_PN_total")).alias("q_PN_total")] if "q_PN_total" in c.columns else []
    out = c.with_columns(fix).with_columns(pl.when(hit).then(pl.col("me_ON")).otherwise(pl.col("me_documental")).alias("me_documental"))
    if not out.filter(~hit).equals(c.filter(~hit)) or out.columns != c.columns:
        raise SystemExit("outras linhas alteradas")
    out.write_parquet(O / "capitalizacao_documental_contemporanea.parquet", compression="zstd")
    after = out.filter(hit)
    log = before.select("company_id", "ano_mes", "finalidade", pl.col("me_documental").alias("me_antes"), "q_ON", pl.col("q_PNB").alias("q_PNB_antes"),
                        pl.col("q_PNA").alias("q_PNA_antes")).with_columns(after["me_documental"].alias("me_depois"))
    log = log.with_columns((pl.col("me_depois") / pl.col("me_antes")).log().alias("dif_ln_me"))
    log.write_csv(O / "correcoes.csv")
    manifest = {"origem": {str(SRC.relative_to(ROOT)): compute_file_sha256(SRC)}, "linhas_alteradas": before.height,
                "correcoes": log.to_dicts(), "code_sha256": compute_file_sha256(Path(__file__)),
                "saida_sha256": compute_file_sha256(O / "capitalizacao_documental_contemporanea.parquet")}
    (O / "manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2, default=str), encoding="utf8")
    print(json.dumps(manifest, ensure_ascii=False, indent=1, default=str))


if __name__ == "__main__":
    main()
