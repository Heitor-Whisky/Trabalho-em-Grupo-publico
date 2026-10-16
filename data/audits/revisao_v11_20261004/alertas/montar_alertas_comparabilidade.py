"""Alertas de comparabilidade por linha da v11 (inputs.comparability_alerts da base didática).

Executar da raiz: python data/audits/revisao_v11_20261004/alertas/montar_alertas_comparabilidade.py <v11a|v11> [--provisorio]
- E13 (eventos societários com data_evento_economico por fonte primária): alertas_comparabilidade.csv do tema, mais as linhas que o
  verificador acrescentou (verificacao.json: alertas_corrigidos; a Cosan Logística na incorporação da ALL, EVT023). Sem verificacao.json o script falha, salvo com --provisorio
  (só para testar a preparação; a saída leva o sufixo _provisorio);
- E13b (ampliação da curadoria: aquisições no trimestre de saltos de ativo, reorganizações e desinvestimentos, e as companhias novas
  da v11), com as correções de linha do seu verificador. Uma linha alcançada por mais de um evento fica com as duas bandeiras (ou), a
  data econômica mais recente e todos os eventos, como no E13 (sobreposicoes.csv do E13b);
- E06 (a), verificado: herança do individual na observação com evento societário dentro das janelas de TTM, crescimento ou ativo
  médio: TIM (incorporação da Cozani em 01/04/2023; formação 2024-06-30, só o nível: o ativo de 12 meses antes é o individual
  com a Cozani ainda controlada, 5,5% abaixo do consolidado) e Rio Paranapanema (incorporação da controlada em dez/2023;
  formações de 2024-06-30 a 2025-03-31, nível e crescimento);
- TIM, aquisição da V8.Tech (30/01/2026; registrada pelo verificador do E06): na formação 2026-06-30 o TTM soma os trimestres de
  2025 sem a controlada (rota de trimestres aceitos) com o 1T26 consolidado com ela; nível e crescimento, materialidade não medida.
Só ficam as linhas que existem no painel de formação do marco (as companhias novas só existem no marco v11), e a demonstração de
cada alerta (reference_date) tem de ser a do painel do marco; reference_date e ticker saem da saída porque já são colunas do painel.
Saídas: alertas_comparabilidade_<marco>.csv e resumo_comparabilidade_<marco>.json.
"""
import json
import sys
from pathlib import Path

import polars as pl

from marketdata.utils.files import compute_file_sha256

ROOT = Path.cwd()
O = Path(__file__).resolve().parent
E13 = ROOT / "data/audits/revisao_v11_20261004/evidencias/E13_eventos_comparabilidade"
FORMATIONS = {"v11a": ROOT / "data/audits/formacao_v11_20261004/resultado_v11a", "v11": ROOT / "data/audits/formacao_v11_20261004/resultado"}
KEY = ["company_id", "formation_date"]
E06_ROWS = [
    ("BR_CVM_024929", "2024-06-30", "2024-03-31", False, True, "TIM: incorporação da Cozani (01/04/2023) no ativo de 12 meses antes da observação com o individual herdado (E06-a-136514)",
     "2023-04-01", "2024-05-06", "E06-a-136514"),
    *[("BR_CVM_018368", f, r, True, True, "Rio Paranapanema: incorporação da única controlada (dez/2023) nas janelas de TTM, crescimento e ativo médio com o individual herdado",
       "2023-12-31", k, i) for f, r, k, i in [("2024-06-30", "2024-03-31", "2024-05-07", "E06-a-136629"), ("2024-09-30", "2024-06-30", "2024-08-14", "E06-a-141161"),
                                              ("2024-12-31", "2024-09-30", "2024-11-13", "E06-a-143167"), ("2025-03-31", "2024-12-31", "2025-02-27", "E06-a-145123")]],
    ("BR_CVM_024929", "2026-06-30", "2026-03-31", True, True, "TIM: aquisição da V8.Tech (30/01/2026); TTM com trimestres de 2025 sem a controlada e o 1T26 consolidado com ela",
     "2026-01-30", "2026-01-30", "E06 (lacuna do verificador: ITR 2026 da TIM)"),
]


FLAGS = ["quebra_comparabilidade_crescimento", "quebra_comparabilidade_nivel", "evento_conhecido_na_formacao"]
THEMES = {"E13": E13, "E13b": E13.parent / "E13b_eventos_comparabilidade_ampliacao"}


def theme_rows(theme, provisional):
    """Alert rows of a theme with its verifier's row corrections (acrescentar, retirar, mudar); refuted 'alertar' items fail."""
    folder = THEMES[theme]
    base = pl.read_csv(folder / "alertas_comparabilidade.csv", infer_schema_length=0).with_columns(pl.col("origem").fill_null(theme))
    verification = folder / "verificacao.json"
    if not verification.exists():
        if provisional:
            return base, False
        raise SystemExit(f"{theme} sem verificacao.json; use --provisorio só para testar")
    v = json.loads(verification.read_text("utf8"))
    refuted = [i["id"] for i in v["itens"] if i["veredito"] == "refutado" and i["decisao_final"] == "alertar"]
    if refuted:
        raise SystemExit(f"{theme}: item refutado marcado para alertar: {refuted}")
    for c in v.get("alertas_corrigidos", []):
        key = (pl.col("company_id") == c["company_id"]) & (pl.col("formation_date") == c["formation_date"])
        values = {k: (str(x) if isinstance(x, bool) else x) for k, x in c.items() if k in base.columns}
        if c["acao"] == "acrescentar":
            if base.filter(key).height:
                raise SystemExit(f"{theme}: linha acrescentada pelo verificador já existe: {c['company_id']} {c['formation_date']}")
            base = pl.concat([base, pl.DataFrame([values | {"origem": f"{theme}_verificador"}]).with_columns(pl.all().cast(pl.String))], how="diagonal_relaxed")
        elif c["acao"] == "retirar":
            if base.filter(key).height != 1:
                raise SystemExit(f"{theme}: linha a retirar ausente: {c['company_id']} {c['formation_date']}")
            base = base.filter(~key)
        elif c["acao"] == "mudar":
            if base.filter(key).height != 1 and theme == "E13b" and (c["company_id"], c["formation_date"]) in overlaps():
                continue  # row of E13 reached by an E13b event: joined by merge_overlaps through sobreposicoes.csv
            if base.filter(key).height != 1:
                raise SystemExit(f"{theme}: linha a mudar ausente: {c['company_id']} {c['formation_date']}")
            base = base.with_columns([pl.when(key).then(pl.lit(None if x is None else str(x), pl.String)).otherwise(pl.col(k)).alias(k)
                                      for k, x in values.items() if k not in KEY + ["origem"]] + [pl.when(key).then(pl.lit(f"{theme}_verificador")).otherwise(pl.col("origem")).alias("origem")])
        else:
            raise SystemExit(f"{theme}: ação desconhecida {c['acao']}")
    return base, True


def overlaps():
    o = pl.read_csv(THEMES["E13b"] / "sobreposicoes.csv", infer_schema_length=0)
    return set(zip(o["company_id"], o["formation_date"]))


def merge_overlaps(alerts):
    """A row reached by more than one event keeps both flags (or), the latest economic date and every event, as in E13."""
    text = [c for c in alerts.columns if c not in KEY + FLAGS + ["data_evento_economico"]]
    return alerts.sort(KEY + ["data_evento_economico"]).group_by(KEY, maintain_order=True).agg(
        *[pl.col(c).any() for c in FLAGS], pl.col("data_evento_economico").max(),
        *[pl.col(c).drop_nulls().unique(maintain_order=True).str.join(" | ").alias(c) for c in text],
        pl.len().alias("_n"))


def main():
    marco, provisional = sys.argv[1], "--provisorio" in sys.argv[2:]
    parts, verified = [], {}
    for theme in THEMES:
        rows, verified[theme] = theme_rows(theme, provisional)
        parts.append(rows)
    e06 = pl.DataFrame([dict(company_id=c, formation_date=f, quebra_comparabilidade_crescimento=str(g), quebra_comparabilidade_nivel=str(n),
                             evento_societario=t, data_evento_economico=d, reference_date=r, evento_ids=i, datas_eventos_economicos=d,
                             data_conhecimento_evento=k, evento_conhecido_na_formacao="True", origem="E06_v11")
                        for c, f, r, g, n, t, d, k, i in E06_ROWS])
    # Events of E13b that reach a row E13 already alerts (sobreposicoes.csv): joined to that row by merge_overlaps.
    over = pl.read_csv(THEMES["E13b"] / "sobreposicoes.csv", infer_schema_length=0)
    refs = parts[0].select(KEY + ["reference_date"])
    over = over.join(refs, on=KEY, how="left").select(
        KEY + ["quebra_comparabilidade_crescimento", "quebra_comparabilidade_nivel", "evento_societario", "data_evento_economico", "reference_date",
               pl.col("evento_id").alias("evento_ids"), pl.col("data_evento_economico").alias("datas_eventos_economicos"),
               pl.lit("True").alias("evento_conhecido_na_formacao"), pl.lit("E13b_sobreposicao").alias("origem")])
    if over["reference_date"].null_count():
        raise SystemExit("sobreposição do E13b sem a linha correspondente do E13")
    alerts = pl.concat(parts + [over, e06], how="diagonal_relaxed").with_columns(*[pl.col(c).str.to_lowercase().eq("true") for c in FLAGS])
    references = alerts.group_by(KEY).agg(pl.col("reference_date").n_unique().alias("_r")).filter(pl.col("_r") > 1)
    if references.height:
        raise SystemExit(f"eventos da mesma linha com demonstrações diferentes: {references.select(KEY).rows()[:5]}")
    overlaps = alerts.filter(alerts.select(KEY).is_duplicated()).select(KEY).unique().height
    alerts = merge_overlaps(alerts).drop("_n")
    provisional = provisional and not all(verified.values())
    panel = pl.read_parquet(FORMATIONS[marco] / "painel_formacao.parquet", columns=KEY + ["reference_date"]).with_columns(
        pl.col("formation_date").cast(pl.String), pl.col("reference_date").cast(pl.String).alias("_panel_reference"))
    kept = alerts.join(panel.drop("reference_date"), on=KEY, how="inner").sort(KEY)
    if kept.select(KEY).is_duplicated().any():
        raise SystemExit("alerta de comparabilidade repetido")
    # The alert was built for the statement of the row: the panel of the milestone must use the same one.
    other = kept.filter(pl.col("_panel_reference").is_not_null() & (pl.col("reference_date") != pl.col("_panel_reference")))
    if other.height:
        raise SystemExit(f"alerta para outra demonstração que a do painel do marco: {other.select(KEY + ['reference_date', '_panel_reference']).rows()[:5]}")
    kept = kept.drop("_panel_reference", "reference_date", "ticker", "included_main_v9", strict=False)  # panel columns or v9-only notes
    suffix = "_provisorio" if provisional else ""
    target = O / f"alertas_comparabilidade_{marco}{suffix}.csv"
    kept.write_csv(target)
    summary = {"marco": marco, "provisorio": bool(suffix), "temas_verificados": verified, "linhas": kept.height, "linhas_com_mais_de_um_evento": overlaps,
               "fora_do_painel_do_marco": alerts.height - kept.height,
               "por_origem": {r["origem"]: r["len"] for r in kept.group_by("origem").len().sort("origem").iter_rows(named=True)},
               "crescimento": int(kept["quebra_comparabilidade_crescimento"].sum()), "nivel": int(kept["quebra_comparabilidade_nivel"].sum()),
               "inputs": {str(p.relative_to(ROOT)): compute_file_sha256(p) for p in [FORMATIONS[marco] / "painel_formacao.parquet"]
                          + [f / n for f in THEMES.values() for n in ["alertas_comparabilidade.csv", "verificacao.json"] if (f / n).exists()]},
               "output_sha256": compute_file_sha256(target), "code": compute_file_sha256(Path(__file__))}
    (O / f"resumo_comparabilidade_{marco}{suffix}.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf8")
    print(json.dumps({k: v for k, v in summary.items() if k != "inputs"}, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
