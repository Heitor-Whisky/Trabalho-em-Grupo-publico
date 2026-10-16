"""v11: correções documentadas de valor do painel (inputs.value_corrections da base didática v11). Só NA; nada é imputado.

Executar da raiz: python data/audits/revisao_v11_20261004/correcoes/montar_correcoes_valor.py
- E06 (d), verificado: Padtec (BR_CVM_018414), referências 2017-03-31 e 2017-06-30 (formações 2017-06-30 e 2017-09-30).
  O TTM da receita mistura o anual de 2016 reapresentado (só operações continuadas) com o acumulado de 2016 na base original:
  revenue_ttm e asset_turnover_ttm negativos, sem significado econômico -> NA (evidência do tema, d_padtec/correcoes_valor.csv).
- Mesmo critério, mesmo defeito (lacuna registrada pelo verificador do E06): o cfo_ttm das mesmas referências mistura as bases
  (PIT -169.945.000 e -174.293.000 contra -199.931.000 e -286.524.000 numa só base; os acumulados de 2016 da DFC foram
  reapresentados nos ITR de 2017) -> NA em cfo_ttm e no seu quociente cfo_assets_ttm. Não há valor numa base só que o painel
  pudesse usar sem informação de outro documento, por isso não se corrige: só se retira.
Saída: correcoes_valor.csv (esquema de VALUE_CORRECTION_COLUMNS mais formation_date, valor_original e evidence_available_date).
"""
import json
from pathlib import Path

import polars as pl

ROOT = Path.cwd()
O = Path(__file__).resolve().parent
E06 = ROOT / "data/audits/revisao_v11_20261004/evidencias/E06_escopo_tenda_rni_schulz"
PANEL = ROOT / "data/audits/formacao_v11_20261004/resultado_v11a_sem_correcoes/painel_formacao.parquet"


def main():
    v = {i["id"]: i for i in json.loads((E06 / "verificacao.json").read_text("utf8"))["itens"]}
    if any(v[i]["decisao_final"] != "NA" or v[i]["veredito"] != "confirmado" for i in ["E06-d-padtec-2017-03-31", "E06-d-padtec-2017-06-30"]):
        raise SystemExit("E06 (d): Padtec sem veredito confirmado para NA")
    base = pl.read_csv(E06 / "d_padtec/correcoes_valor.csv", infer_schema_length=0)
    panel = pl.read_parquet(PANEL).filter(pl.col("company_id") == "BR_CVM_018414").select(
        "formation_date", "reference_date", "cfo_ttm", "cfo_assets_ttm").with_columns(pl.col("formation_date").cast(pl.String))
    single = {"2017-03-31": "-199.931.000", "2017-06-30": "-286.524.000"}
    rows = []
    for x in base.unique(["reference_date", "formation_date", "evidence_available_date"]).sort("reference_date").iter_rows(named=True):
        p = panel.filter(pl.col("reference_date") == x["reference_date"]).row(0, named=True)
        evidence = (f"formação {x['formation_date']} (referência {x['reference_date']}); cfo_ttm PIT = {p['cfo_ttm']:,.0f} contra {single[x['reference_date']]} "
                    "numa só base (acumulados de 2016 da DFC reapresentados nos ITR de 2017: 1T16 de -10.316 para 19.670 mil; 1S16 de -15.625 para "
                    "96.606 mil); lacuna do verificador do tema E06 (verificacao.json)").replace(",", ".")
        for variable in ["cfo_ttm", "cfo_assets_ttm"]:
            rows.append(dict(company_id="BR_CVM_018414", reference_date=x["reference_date"], variable=variable, action="na",
                             reason="TTM do FCO mistura o acumulado de 2016 original com o anual reapresentado (mesmo defeito dos giros, E06 d)"
                                    + ("" if variable == "cfo_ttm" else "; quociente do cfo_ttm"),
                             evidence=evidence, formation_date=x["formation_date"], valor_original=str(p[variable]),
                             evidence_available_date=x["evidence_available_date"]))
    out = pl.concat([base, pl.DataFrame(rows).select(base.columns)]).sort("reference_date", "variable")
    if out.select("company_id", "reference_date", "variable").is_duplicated().any():
        raise SystemExit("correção de valor repetida")
    out.write_csv(O / "correcoes_valor.csv")
    print(out.select("company_id", "reference_date", "variable", "valor_original"))


if __name__ == "__main__":
    main()
