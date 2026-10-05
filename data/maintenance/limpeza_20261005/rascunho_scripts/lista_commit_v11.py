from pathlib import Path

ROOT = Path.cwd()
S = Path(__file__).resolve().parent
EXT = {".py", ".json", ".csv", ".md", ".log", ".parquet", ".sh", ".err", ".txt", ".inp"}
SKIP = {"fontes", "textos", "tmp", "__pycache__", "trechos", "respostas", "workspace", "anos", "ref", "accounting_released", "pit", "restated", "icpc09",
        "regeneracao", "reintegrado", "lacunas", "lacunas_final", "marco_v11a"}
BIG = {"painel_fundamentos.parquet", "painel_fundamentos.csv", "painel_reapresentado.parquet", "painel_reapresentado.csv", "painel_formacao.parquet",
       "demonstracoes_anteriores.parquet", "volumes_liquidez_v11.parquet", "ipe_companhias_saida.csv"}
ROOTS = ["data/audits/revisao_v11_20261004", "data/audits/formacao_v11_20261004", "data/audits/didatico_v11_20261004", "data/audits/v11_20261004",
         "data/research/round15", "data/maintenance/staging_v11_20261004", "data/audits/estimacao_v11_20261004"]
out = []
for r in ROOTS:
    for p in (ROOT / r).rglob("*"):
        if not p.is_file() or p.suffix.lower() not in EXT or p.name in BIG:
            continue
        rel = p.relative_to(ROOT)
        if set(rel.parts) & SKIP and p.suffix != ".json":
            continue
        if set(rel.parts) & {"pit", "restated", "icpc09", "workspace", "tmp", "__pycache__", "fontes", "textos"} and p.name not in ("fontes.json",):
            continue
        if "contabil_" in str(rel) and p.suffix == ".parquet":
            continue
        if p.name in ("basic_candidate_accounts_v11.parquet", "legacy_candidate_accounts_v11.parquet", "current_candidate_accounts_v11.parquet", "documents_v11.parquet",
                      "account_controls_reviewed_v6.parquet", "controles_alterados_v11.parquet", "documentary_control_rules_v3.json"):
            continue
        if p.stat().st_size > 3_000_000 and not rel.as_posix().endswith(("candidatos/series_b3_formacao_v11.parquet", "metadados_v11.parquet")):
            continue
        out.append(rel.as_posix())
# trava v11a summaries of the internal milestone
for n in ["trava_v9.json", "trava_v9_linhas.csv", "config_used.json", "summary.json", "manifest.json", "sensibilidade.csv"]:
    p = ROOT / "data/audits/didatico_v11_20261004/marco_v11a" / n
    if p.exists():
        out.append(p.relative_to(ROOT).as_posix())
base = ROOT / "data/exports/mestrado_didatico_v11_20261004"
keep_base = ["LEIA_ME_BASE_DIDATICA_V11.md", "abrir_no_gretl.inp", "base_gretl.csv", "base_principal.parquet", "cobertura_empresas.csv", "composicao_macrossetor.csv",
             "config_used.json", "crescimento_extremos.csv", "dicionario.csv", "filtros_perdas.csv", "lacunas_amostra.csv", "limites_winsorizacao.csv",
             "limites_winsorizacao_w25.csv", "manifest.json", "mudancas_winsorizacao.csv", "por_ano.csv", "restricoes_gretl.inp", "saida_gretl.txt",
             "sensibilidade.csv", "summary.json", "universo_amostra.csv", "trava_v11a.json", "trava_v11a_linhas.csv"]
out += [f"data/exports/mestrado_didatico_v11_20261004/{n}" for n in keep_base if (base / n).exists()]
panel = ROOT / "data/exports/v11_20261004"
keep_panel = ["LEIA_ME_V11.md", "cobertura_novas_vs_v10g.csv", "empresas_v11.parquet", "empresas_v11.py", "entregar.py", "entregar_v11.log", "excel_v11.log",
              "exportacao_documentada.json", "manifest.json", "orientacoes.json", "trava_vs_v10g.csv", "mudancas_vs_v10g.csv"]
out += [f"data/exports/v11_20261004/{n}" for n in keep_panel if (panel / n).exists()]
out += ["examples/prepare_didactic_panel_v11.json", "COMECE_AQUI.md", "ENTREGA_FINAL/ATUAL/LEIA_ME.md", "ENTREGA_FINAL/catalogo.json", "docs/pesquisa/VERSOES.md",
        "docs/pesquisa/PLANO_V11.md", "docs/pesquisa/LEIA_ME.md", "data/audits/README.md", "data/audits/desempenho_20261003/locais.json",
        "marketdata/services/formation_panel.py", "marketdata/services/estimation_preparation.py", "tests/test_formation_panel.py", "tests/test_v9_execute.py"]
out = sorted(set(out))
missing = [o for o in out if not (ROOT / o).exists()]
(S / "commit_v11.txt").write_text("\n".join(o for o in out if o not in missing) + "\n", encoding="utf8")
print(len(out), "arquivos;", round(sum((ROOT / o).stat().st_size for o in out if o not in missing) / 1e6, 1), "MB; faltando:", missing)
