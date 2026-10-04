"""Alertas de comparabilidade por linha da v11 (inputs.comparability_alerts da base didática).

Executar da raiz: python data/audits/revisao_v11_20261004/alertas/montar_alertas_comparabilidade.py <v11a|v11> [--provisorio]
- E13 (eventos societários com data_evento_economico por fonte primária): alertas_comparabilidade.csv do tema, mais as linhas que o
  verificador acrescentou (verificacao.json: alertas_corrigidos; a Cosan Logística na incorporação da ALL, EVT023). Sem verificacao.json o script falha, salvo com --provisorio
  (só para testar a preparação; a saída leva o sufixo _provisorio);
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


def main():
    marco, provisional = sys.argv[1], "--provisorio" in sys.argv[2:]
    base = pl.read_csv(E13 / "alertas_comparabilidade.csv", infer_schema_length=0)
    verification = E13 / "verificacao.json"
    corrections = []
    if verification.exists():
        v = json.loads(verification.read_text("utf8"))
        corrections = v.get("alertas_corrigidos", [])
        refuted = [i["id"] for i in v["itens"] if i["veredito"] == "refutado" and i["decisao_final"] == "alertar"]
        if refuted:
            raise SystemExit(f"E13: item refutado marcado para alertar: {refuted}")
    elif not provisional:
        raise SystemExit("E13 sem verificacao.json; use --provisorio só para testar")
    if any(c["acao"] != "acrescentar" for c in corrections):
        raise SystemExit("E13: correção de linha do verificador que não é acréscimo (retirar/mudar): tratar à mão")
    if corrections:  # rows the verifier added (E13: Cosan Logística, EVT023)
        added = pl.DataFrame([{k: (str(v) if isinstance(v, bool) else v) for k, v in c.items() if k in base.columns} | {"origem": "E13_verificador"}
                              for c in corrections], infer_schema_length=None).with_columns(pl.all().cast(pl.String))
        if added.join(base, on=KEY, how="semi").height:
            raise SystemExit("E13: linha acrescentada pelo verificador já existe")
        base = pl.concat([base, added], how="diagonal_relaxed")
    e06 = pl.DataFrame([dict(company_id=c, formation_date=f, quebra_comparabilidade_crescimento=str(g), quebra_comparabilidade_nivel=str(n),
                             evento_societario=t, data_evento_economico=d, reference_date=r, evento_ids=i, datas_eventos_economicos=d,
                             data_conhecimento_evento=k, evento_conhecido_na_formacao="True", origem="E06_v11")
                        for c, f, r, g, n, t, d, k, i in E06_ROWS])
    clash = base.join(e06.select(KEY), on=KEY, how="semi")
    if clash.height:
        raise SystemExit(f"linha de alerta do E06 já está no E13: {clash.select(KEY).rows()}")
    alerts = pl.concat([base, e06], how="diagonal_relaxed").with_columns(
        *[pl.col(c).str.to_lowercase().eq("true") for c in ["quebra_comparabilidade_crescimento", "quebra_comparabilidade_nivel", "evento_conhecido_na_formacao"]])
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
    suffix = "_provisorio" if provisional and not verification.exists() else ""
    target = O / f"alertas_comparabilidade_{marco}{suffix}.csv"
    kept.write_csv(target)
    summary = {"marco": marco, "provisorio": bool(suffix), "linhas": kept.height, "fora_do_painel_do_marco": alerts.height - kept.height,
               "por_origem": {r["origem"]: r["len"] for r in kept.group_by("origem").len().sort("origem").iter_rows(named=True)},
               "crescimento": int(kept["quebra_comparabilidade_crescimento"].sum()), "nivel": int(kept["quebra_comparabilidade_nivel"].sum()),
               "inputs": {str(p.relative_to(ROOT)): compute_file_sha256(p) for p in [E13 / "alertas_comparabilidade.csv", FORMATIONS[marco] / "painel_formacao.parquet"]
                          + ([verification] if verification.exists() else [])},
               "output_sha256": compute_file_sha256(target), "code": compute_file_sha256(Path(__file__))}
    (O / f"resumo_comparabilidade_{marco}{suffix}.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf8")
    print(json.dumps({k: v for k, v in summary.items() if k != "inputs"}, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
