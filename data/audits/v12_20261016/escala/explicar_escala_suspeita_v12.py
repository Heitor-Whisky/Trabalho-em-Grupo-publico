"""Explicação de cada linha do painel v12 com escala suspeita (fase 4): explicacao_escala_suspeita_v12.csv nesta pasta.

Executar da raiz, depois do release-panel v12 e de diagnostico_escala_v12.py:
    python data/audits/v12_20261016/escala/explicar_escala_suspeita_v12.py
O portão de qualidade marca as linhas com ativo mais de 200 vezes acima ou abaixo da mediana da companhia (research_gate.scale_rows). A
v12 corrigiu os erros de escala com evidência (regras V12-SCALE do catálogo v4, item 1.7); cada linha que segue marcada recebe uma das
explicações abaixo, nesta ordem, pelo diagnóstico do documento e escopo da observação (diagnostico_escala_v12.py, mesmas regras do 1.7):
- correcao_datada_depois_do_corte: o documento tem regra V12-SCALE, mas a evidência (republicação) é posterior ao conhecimento da
  observação; o painel PIT mostra o valor conhecido na data, e o reapresentado, o corrigido;
- valor_confirmado_pela_companhia: classe consistente (a própria companhia republicou as mesmas janelas na mesma escala);
- veiculo_pre_operacional: ativo até R$ 1 milhão e igual ao patrimônio líquido (até 1%), ou com todas as observações anteriores da
  companhia no painel também até R$ 1 milhão (holding recém-constituída, só com o capital ou pouco mais, antes da operação);
- evidencia_insuficiente_fase_1: documento entre os não corrigidos do item 1.7 por falta de pares entre escalas (documentos_nao_corrigidos.csv);
- serie_continua_com_os_vizinhos: sem evidência de republicação, mas o ativo varia menos de 2 vezes para o documento anterior e o
  seguinte (o nível é da companhia, não um salto de escala);
- erro_de_escala_sem_regra: classe x1000 ou x0_001 (ou na mesma sequência de documentos de um deles, com o ativo dentro de 2 vezes do
  vizinho com erro) sem regra no catálogo; fica como pendência, com o efeito na base registrado.
Falha se alguma linha ficar sem explicação. A coluna em_formacao_com_instrumento diz se a companhia tem instrumento líquido em alguma
formação perto da data (painel de formação de trava não tem as novas; o efeito na base v12 é conferido na fase 5).
"""
import json
from pathlib import Path

import polars as pl

from marketdata.utils.files import compute_file_sha256

ROOT = Path.cwd()
O = Path(__file__).resolve().parent
EXPORT = ROOT / "data/exports/v12_20261017"
SUSPECT = EXPORT / "qualidade/painel_escala_suspeita.parquet"
DOCS = O / "documentos_v12.csv"
CORRECTED = O / "documentos_corrigidos.csv"
NOT_CORRECTED = O / "documentos_nao_corrigidos.csv"
LIQUIDITY = ROOT / "data/audits/formacao_v12_20261017/resultado_trava/candidatos_liquidez.parquet"


def ratio_ok(x):
    return x is None or 0.5 <= float(x) <= 2.0


def main():
    s = pl.read_parquet(SUSPECT)
    panel = pl.read_parquet(EXPORT / "painel_fundamentos.parquet", columns=["company_id", "reference_date", "source_consolidated", "knowledge_date",
                                                                             "equity_total", "name"])
    s = s.join(panel, on=["company_id", "reference_date"], how="left", validate="1:1")
    docs = pl.read_csv(DOCS, infer_schema_length=0).with_columns((pl.col("consolidated") == "true").alias("_cons"))
    s = s.join(docs.select(pl.col("document_key").alias("observation_document"), "_cons", "classe", "razao_ativo_anterior", "razao_ativo_seguinte"),
               left_on=["observation_document", "source_consolidated"], right_on=["observation_document", "_cons"], how="left")
    corrected = pl.read_csv(CORRECTED, infer_schema_length=0).select("document_key", "evidence_available_date")
    corrected = dict(corrected.iter_rows())
    not_corrected = set(pl.read_csv(NOT_CORRECTED, infer_schema_length=0)["document_key"].to_list())
    liquid = (pl.read_parquet(LIQUIDITY, columns=["company_id", "liquidity_95"]).filter(pl.col("liquidity_95"))["company_id"].unique().to_list()
              if LIQUIDITY.exists() else [])
    rows = s.sort("company_id", "reference_date").to_dicts()
    history = pl.read_parquet(EXPORT / "painel_fundamentos.parquet", columns=["company_id", "reference_date", "assets"])
    tiny_before = {(c, d): bool(h.filter(pl.col("reference_date") < d)["assets"].drop_nulls().le(1e6).all()) and h.filter(pl.col("reference_date") < d).height > 0
                   for c, d in {(r["company_id"], r["reference_date"]) for r in rows}
                   for h in [history.filter(pl.col("company_id") == c)]}
    errors = {(r["company_id"], r["reference_date"]) for r in rows if r["classe"] in ("x1000", "x0_001")}
    out = []
    for i, r in enumerate(rows):
        doc, cls = r["observation_document"], r["classe"]
        known = str(r["knowledge_date"])[:10] if r["knowledge_date"] is not None else None
        neighbours_in_error = [x for x in rows if x["company_id"] == r["company_id"] and (x["company_id"], x["reference_date"]) in errors
                               and x is not r and 0.5 <= x["assets"] / r["assets"] <= 2.0] if r["assets"] else []
        if doc in corrected and (known is None or corrected[doc] > known):
            why = "correcao_datada_depois_do_corte"
            detail = f"regra V12-SCALE com evidência de {corrected[doc]}; observação conhecida em {known}"
        elif cls == "consistente":
            why, detail = "valor_confirmado_pela_companhia", "republicação na mesma escala (diagnóstico do item 1.7)"
        elif r["assets"] is not None and r["assets"] <= 1e6 and (
                (r["equity_total"] is not None and abs(r["assets"] - r["equity_total"]) <= 0.01 * max(abs(r["assets"]), 1))
                or tiny_before[(r["company_id"], r["reference_date"])]):
            why = "veiculo_pre_operacional"
            detail = (f"ativo {r['assets']:,.0f} igual ao patrimônio líquido" if r["equity_total"] is not None
                      and abs(r["assets"] - r["equity_total"]) <= 0.01 * max(abs(r["assets"]), 1)
                      else f"ativo {r['assets']:,.0f}; todas as observações anteriores da companhia até R$ 1 milhão")
        elif doc in not_corrected:
            why, detail = "evidencia_insuficiente_fase_1", "não corrigido no item 1.7 por falta de pares entre escalas"
        elif cls in ("x1000", "x0_001") or neighbours_in_error:
            why = "erro_de_escala_sem_regra"
            detail = f"classe {cls}" if cls in ("x1000", "x0_001") else "na sequência de documentos com erro: " + ", ".join(x["reference_date"] for x in neighbours_in_error)
        elif cls in (None, "sem_evidencia") and ratio_ok(r["razao_ativo_anterior"]) and ratio_ok(r["razao_ativo_seguinte"]) and (
                r["razao_ativo_anterior"] is not None or r["razao_ativo_seguinte"] is not None):
            why, detail = "serie_continua_com_os_vizinhos", f"razão do ativo para o anterior {r['razao_ativo_anterior']}, para o seguinte {r['razao_ativo_seguinte']}"
        else:
            why, detail = None, None
        out.append({"company_id": r["company_id"], "name": r["name"], "reference_date": r["reference_date"], "document_type": r["document_type"],
                    "observation_document": doc, "assets": r["assets"], "company_median_assets": r["company_median_assets"],
                    "ratio_to_median": r["ratio_to_median"], "classe_diagnostico": cls, "explicacao": why, "detalhe": detail,
                    "em_formacao_com_instrumento": r["company_id"] in liquid})
    table = pl.DataFrame(out, infer_schema_length=None)
    table.write_csv(O / "explicacao_escala_suspeita_v12.csv")
    missing = table.filter(pl.col("explicacao").is_null())
    summary = {"linhas": table.height, "companhias": table["company_id"].n_unique(),
               "por_explicacao": dict(table.group_by("explicacao").len().sort("explicacao").iter_rows()),
               "sem_explicacao": missing.select("company_id", "reference_date").to_dicts(),
               "erro_de_escala_sem_regra": table.filter(pl.col("explicacao") == "erro_de_escala_sem_regra").select(
                   "company_id", "name", "reference_date", "em_formacao_com_instrumento").to_dicts(),
               "inputs": {str(p.relative_to(ROOT)): compute_file_sha256(p) for p in [SUSPECT, DOCS, CORRECTED, NOT_CORRECTED] if p.exists()},
               "code_sha256": compute_file_sha256(Path(__file__))}
    (O / "explicacao_escala_suspeita_v12.json").write_text(json.dumps(summary, ensure_ascii=False, indent=1, default=str), encoding="utf8")
    print(json.dumps({k: v for k, v in summary.items() if k != "inputs"}, ensure_ascii=False, indent=1, default=str))
    if missing.height:
        raise SystemExit(f"{missing.height} linhas sem explicação")


if __name__ == "__main__":
    main()
