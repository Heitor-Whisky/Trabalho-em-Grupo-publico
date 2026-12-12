"""Correções de valor da base v16: as da v11 (data/audits/revisao_v11_20261004/correcoes/correcoes_valor.csv), sem mudança, mais as três
células das conferências da Fase 1 (data/audits/conferencias_v16_20261028), que viram NA (nenhum valor é imputado):
- Padtec (BR_CVM_018414) 2016-12-31, asset_turnover_ttm (formação 2017-03-31; decisão 2 do pesquisador, 28/10/2026): a receita TTM é a
  anual de 2016 da DFP 2016 (só operações continuadas, a Padtec já descontinuada) e o ativo médio soma o ativo de 2015 com a Padtec
  operacional, a mesma mistura de bases das referências 2017-03-31 e 2017-06-30 (E06 d), que já são NA;
- RJ Capital (BR_CVM_022330) 2013-03-31, cfo_ttm e cfo_assets_ttm (formação 2013-06-30; correção 2 da Fase 1, feita na base e não no
  motor): a rota dos trimestres aceitos soma três trimestres pelo método direto do DFC (2012-06 a 2012-12) com o 1T13 pelo indireto, e
  a companhia está entre os escopos excluídos da invariância do DFC (dfc_invariancia_casos.csv).
valor_original é o do painel contábil v16 (pode ser nulo se a rodada v16 já não tiver o valor). Executar da raiz, depois do release-panel
v16: python data/audits/didatico_v16_20261028/correcoes_valor_v16.py. Saída: correcoes_valor_v16.csv nesta pasta.
"""
import json

import polars as pl

from _v16 import O, PANEL, ROOT

SOURCE = ROOT / "data/audits/revisao_v11_20261004/correcoes/correcoes_valor.csv"
PADTEC = ("A receita TTM de 2016 é a anual da DFP 2016, só de operações continuadas (Padtec descontinuada), e o ativo médio soma o ativo "
          "de 2015 com a Padtec operacional: o giro mistura bases (E06 d, como nas referências 2017-03-31 e 2017-06-30)")
RJ = ("TTM do FCO pela rota dos trimestres aceitos combina métodos do DFC: 2012-06, 2012-09 e 2012-12 pelo direto e 2013-03 pelo "
      "indireto, num escopo excluído da invariância do DFC; cfo_assets_ttm é quociente do cfo_ttm")
NEW = [
    ("BR_CVM_018414", "2016-12-31", "asset_turnover_ttm", PADTEC,
     "formação 2017-03-31; revenue_ttm = 941.000 (anual 2016 da DFP 63713, operações continuadas) e assets_average = 218.518.000 (média de "
     "2015, com a Padtec operacional, e 2016); conferências v16, regras_e06_v15_5.csv (E06 d) e decisão 2 do pesquisador (28/10/2026)",
     "2017-03-31", "2017-03-28"),
    ("BR_CVM_022330", "2013-03-31", "cfo_ttm", RJ,
     "formação 2013-06-30; trimestres aceitos 2012-06-30:DFC_MD, 2012-09-30:DFC_MD, 2012-12-31:DFC_MD e 2013-03-31:DFC_MI "
     "(ITR 27347); conferências v16, dfc_invariancia_casos.csv (falha_da_exclusao, rota_trimestres_aceitos)", "2013-06-30", "2013-05-14"),
    ("BR_CVM_022330", "2013-03-31", "cfo_assets_ttm", RJ,
     "formação 2013-06-30; quociente do cfo_ttm da mesma referência (correção anterior); conferências v16, dfc_invariancia_casos.csv",
     "2013-06-30", "2013-05-14"),
]


def main():
    old = pl.read_csv(SOURCE, infer_schema_length=0)
    panel = pl.read_parquet(PANEL).with_columns(pl.col("reference_date").cast(pl.String).str.slice(0, 10))
    rows = []
    for company, ref, variable, reason, evidence, formation, available in NEW:
        hit = panel.filter((pl.col("company_id") == company) & (pl.col("reference_date") == ref))
        if hit.height != 1:
            raise SystemExit(f"correção sem linha única no painel v16: {company} {ref}")
        value = hit[variable].item()
        rows.append({"company_id": company, "reference_date": ref, "variable": variable, "action": "na", "reason": reason, "evidence": evidence,
                     "formation_date": formation, "valor_original": None if value is None else repr(float(value)),
                     "evidence_available_date": available})
    new = pl.DataFrame(rows, schema={c: pl.String for c in old.columns})
    if new.join(old, on=["company_id", "reference_date", "variable"], how="semi").height:
        raise SystemExit("correção da v16 já está nas da v11")
    out = pl.concat([old, new])
    out.write_csv(O / "correcoes_valor_v16.csv")
    print(json.dumps({"v11": old.height, "v16": out.height, "novas": new.select("company_id", "reference_date", "variable", "valor_original").to_dicts()},
                     ensure_ascii=False))


if __name__ == "__main__":
    main()
