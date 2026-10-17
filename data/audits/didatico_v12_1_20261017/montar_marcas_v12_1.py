"""Marcas por linha da base v12.1 (inputs.row_flags): as da v12 sobre a formação v12.1, mais duas.

Executar da raiz, depois da formação v12.1 e de cenarios/montar_cenarios_v12_1.py: python data/audits/didatico_v12_1_20261017/montar_marcas_v12_1.py
1. As marcas da v12: importa data/audits/didatico_v12_20261017/montar_marcas_v12.py sem mudança de regra, com a formação v12.1 e as marcas
   de cenário v12.1 (cenarios/marcas_cenarios.csv); a linhagem PIT, os metadados v12 e as regressoras da configuração v12 (as mesmas da
   v12.1) não mudam.
2. transicao_ifrs16 (decisão do pesquisador, 17/10/2026): a linha cuja demonstração da formação e a demonstração de 12 meses antes da
   mesma companhia estão em regimes de arrendamento diferentes (lease_regime do painel v12: cpc06_r1_arrendamento_financeiro antes do
   CPC 06 (R2)/IFRS 16 e ifrs16_todos_arrendamentos depois). Nessas linhas o ativo médio e o ativo de 12 meses antes misturam as duas
   bases. A regra é a mesma para todas as companhias; só alimenta o cenário sem_transicao_ifrs16.
3. direito_no_preco_minimo_ate_1pp também na Contax 31/12/2019: a correção da v12.1 (succession_documental_rights) avalia os direitos
   LIQO1 a R$ 0,01, o preço mínimo, com banda de um tique de 0,82 pp (pendencias/ff3_conferencias da formação v12), a definição da marca.
Saídas: marcas_v12_1.csv e resumo_marcas_v12_1.json.
"""
import importlib.util
import json
from pathlib import Path

import polars as pl

from marketdata.utils.files import compute_file_sha256

ROOT = Path.cwd()
O = Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location("marcas_v12", ROOT / "data/audits/didatico_v12_20261017/montar_marcas_v12.py")
M = importlib.util.module_from_spec(spec)
spec.loader.exec_module(M)
FORMATION = ROOT / "data/audits/formacao_v12_1_20261017/resultado/painel_formacao.parquet"
PANEL = ROOT / "data/exports/v12_20261017/painel_fundamentos.parquet"
KEY = ["company_id", "formation_date"]
CONTAX = ("BR_CVM_019100", "2019-12-31")


def ifrs16_rows():
    regime = pl.read_parquet(PANEL, columns=["company_id", "reference_date", "lease_regime"]).with_columns(pl.col("reference_date").cast(pl.String).str.to_date())
    f = (pl.read_parquet(FORMATION, columns=KEY + ["reference_date"]).filter(pl.col("reference_date").is_not_null())
         .with_columns(pl.col("reference_date").cast(pl.String).str.to_date()).with_columns(pl.col("reference_date").dt.offset_by("-1y").alias("prior")))
    x = (f.join(regime.rename({"lease_regime": "now"}), on=["company_id", "reference_date"], how="left")
         .join(regime.rename({"reference_date": "prior", "lease_regime": "before"}), on=["company_id", "prior"], how="left"))
    hit = x.filter((pl.col("now") != pl.col("before")).fill_null(False))
    if set(hit["now"].unique().to_list()) != {"ifrs16_todos_arrendamentos"}:
        raise ValueError(f"transição de regime fora da adoção do IFRS 16: {hit.group_by('now', 'before').len().to_dicts()}")
    return hit.select(KEY + [pl.lit(True).alias("transicao_ifrs16")]), {
        "linhas_da_formacao": hit.height, "companhias": hit["company_id"].n_unique(),
        "por_ano_da_referencia": dict(hit.group_by(pl.col("reference_date").dt.year().alias("ano")).len().sort("ano").iter_rows()),
        "sem_regime_de_12_meses_antes": int(x.filter(pl.col("now").is_not_null() & pl.col("before").is_null()).height)}


def main():
    M.O = O
    M.FORMATION = FORMATION
    M.SCENARIOS = O / "cenarios/marcas_cenarios.csv"
    M.META_V12 = ROOT / "data/audits/didatico_v12_20261017/metadados_v12.parquet"
    M.main()
    v12_out, v12_summary = O / "marcas_v12.csv", O / "resumo_marcas_v12.json"
    marks = pl.read_csv(v12_out, infer_schema_length=0)
    summary = json.loads(v12_summary.read_text("utf8"))
    v12_out.unlink()
    v12_summary.unlink()
    ifrs, ifrs_summary = ifrs16_rows()
    ifrs = ifrs.with_columns(pl.col("formation_date").cast(pl.String), pl.col("transicao_ifrs16").cast(pl.String).str.to_lowercase())
    flags = [c for c in marks.columns if c not in KEY]
    out = marks.join(ifrs, on=KEY, how="full", coalesce=True)
    contax = (pl.col("company_id") == CONTAX[0]) & (pl.col("formation_date") == CONTAX[1])
    if not out.filter(contax).height:
        out = pl.concat([out, pl.DataFrame({"company_id": [CONTAX[0]], "formation_date": [CONTAX[1]]})], how="diagonal")
    out = out.with_columns(pl.when(contax).then(pl.lit("true")).otherwise(pl.col("direito_no_preco_minimo_ate_1pp")).alias("direito_no_preco_minimo_ate_1pp"))
    out = out.with_columns([pl.col(c).fill_null("false") for c in flags + ["transicao_ifrs16"]]).sort(KEY)
    target = O / "marcas_v12_1.csv"
    out.write_csv(target)
    summary.update({"v12_1": {"linhas": out.height, "transicao_ifrs16": ifrs_summary,
                              "direito_no_preco_minimo_ate_1pp": int((out["direito_no_preco_minimo_ate_1pp"] == "true").sum()),
                              "contax_20191231": "direito_no_preco_minimo_ate_1pp"},
                    "inputs_v12_1": {str(p.relative_to(ROOT)): compute_file_sha256(p) for p in [FORMATION, PANEL, M.SCENARIOS]},
                    "code_v12_1": compute_file_sha256(Path(__file__)), "output_sha256": compute_file_sha256(target)})
    (O / "resumo_marcas_v12_1.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2, default=str), encoding="utf8")
    print(json.dumps(summary["v12_1"], ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
