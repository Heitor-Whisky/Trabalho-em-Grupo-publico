"""Marcas por linha da base v12.2 (inputs.row_flags): as da v12.1, mais duas.

Executar da raiz, depois da formação v12.2: python data/audits/didatico_v12_2_20261017/montar_marcas_v12_2.py
As marcas da v12.1 (data/audits/didatico_v12_1_20261017/marcas_v12_1.csv) não mudam: a contabilidade, as janelas de retorno e as marcas de
cenário da formação v12.2 são as da v12.1 (trava da formação v12.2). Acrescenta:
1. sinal_mercado_ajustado: o momento ou o beta da linha mudou pela propagação das correções de eventos (signal_adjusted da formação v12.2:
   mês reconstruído pela série B3, mês excluído do beta ou momento ajustado ou restrito). Só marca e cenário sem_sinal_mercado_ajustado.
2. capitalizacao_pos_documento: o valor de mercado do FF3 inclui um evento de capital posterior ao documento da CVM da classe (conciliação da
   v12.2, ff3_capitalizacao/conciliacao.csv): Telefônica 31/12/2020 (PN convertidas em ON; VIVT4 até 20/11/2020), Eletrobras/AXIA 31/12/2025
   (classe PNC, AXIA7 desde 22/12/2025), Copel 31/12/2025 (PNB convertidas, preço defasado do CPLE6 até 07/11/2025), Localiza 31/12/2025 (PN
   nova, RENT4 desde 30/12/2025) e Cyrela 31/03/2026 (PN nova, CYRE4 desde 02/01/2026). São diferenças explicadas; a marca só alimenta o
   cenário sem_capitalizacao_pos_documento.
Saídas: marcas_v12_2.csv e resumo_marcas_v12_2.json.
"""
import json
from pathlib import Path

import polars as pl

from marketdata.utils.files import compute_file_sha256

ROOT = Path.cwd()
O = Path(__file__).resolve().parent
V121 = ROOT / "data/audits/didatico_v12_1_20261017/marcas_v12_1.csv"
FORMATION = ROOT / "data/audits/formacao_v12_2_20261017/resultado/painel_formacao.parquet"
KEY = ["company_id", "formation_date"]
CAP = [("BR_CVM_017671", "2020-12-31"), ("BR_CVM_002437", "2025-12-31"), ("BR_CVM_014311", "2025-12-31"), ("BR_CVM_019739", "2025-12-31"),
       ("BR_CVM_014460", "2026-03-31")]


def main():
    marks = pl.read_csv(V121, infer_schema_length=0)
    flags = [c for c in marks.columns if c not in KEY]
    sig = (pl.read_parquet(FORMATION, columns=KEY + ["signal_adjusted"]).filter(pl.col("signal_adjusted").fill_null(False))
           .select(pl.col("company_id"), pl.col("formation_date").cast(pl.String), pl.lit("true").alias("sinal_mercado_ajustado")))
    cap = pl.DataFrame({"company_id": [c for c, _ in CAP], "formation_date": [d for _, d in CAP], "capitalizacao_pos_documento": ["true"] * len(CAP)})
    out = marks.join(sig, on=KEY, how="full", coalesce=True).join(cap, on=KEY, how="full", coalesce=True)
    out = out.with_columns([pl.col(c).fill_null("false") for c in flags + ["sinal_mercado_ajustado", "capitalizacao_pos_documento"]]).sort(KEY)
    if out.select(KEY).is_duplicated().any():
        raise SystemExit("chave repetida")
    same = out.select(marks.columns).join(marks, on=marks.columns, how="semi").height
    target = O / "marcas_v12_2.csv"
    out.write_csv(target)
    summary = {"linhas": out.height, "linhas_v12_1": marks.height, "linhas_v12_1_intactas": same,
               "sinal_mercado_ajustado": sig.height, "capitalizacao_pos_documento": len(CAP),
               "inputs": {str(p.relative_to(ROOT)): compute_file_sha256(p) for p in [V121, FORMATION]}, "code_sha256": compute_file_sha256(Path(__file__)),
               "output_sha256": compute_file_sha256(target)}
    (O / "resumo_marcas_v12_2.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf8")
    print(json.dumps({k: v for k, v in summary.items() if k != "inputs"}, ensure_ascii=False, indent=1))
    if same != marks.height:
        raise SystemExit("marcas da v12.1 alteradas")


if __name__ == "__main__":
    main()
