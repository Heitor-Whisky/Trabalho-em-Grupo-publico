from pathlib import Path

ROOT = Path.cwd()
S = Path(__file__).resolve().parent
EXT = {".py", ".json", ".csv", ".md", ".log", ".parquet", ".sh", ".err", ".txt", ".inp"}
SKIP = {"fontes", "textos", "tmp", "__pycache__", "workspace", "saida_conferencia_v11a_sem_correcoes"}
BIG = {"painel_formacao.parquet", "demonstracoes_anteriores.parquet", "candidatos_liquidez.parquet"}
ROOTS = ["data/audits/revisao_v11_1_20261004", "data/audits/formacao_v11_1_20261004", "data/audits/didatico_v11_1_20261004",
         "data/audits/estimacao_v11_20261004/v11_1"]
out, skipped = [], []
for r in ROOTS:
    for p in (ROOT / r).rglob("*"):
        if not p.is_file() or p.suffix.lower() not in EXT or p.name in BIG:
            continue
        rel = p.relative_to(ROOT)
        if set(rel.parts) & SKIP:
            continue
        if p.stat().st_size > 3_000_000:
            skipped.append((rel.as_posix(), round(p.stat().st_size / 1e6, 1)))
            continue
        out.append(rel.as_posix())
base = ROOT / "data/exports/mestrado_didatico_v11_1_20261004"
keep_base = ["LEIA_ME_BASE_DIDATICA_V11_1.md", "abrir_no_gretl.inp", "base_gretl.csv", "base_principal.parquet", "cobertura_empresas.csv",
             "composicao_macrossetor.csv", "config_used.json", "crescimento_extremos.csv", "dicionario.csv", "filtros_perdas.csv", "lacunas_amostra.csv",
             "limites_winsorizacao.csv", "limites_winsorizacao_w25.csv", "manifest.json", "mudancas_winsorizacao.csv", "por_ano.csv", "restricoes_gretl.inp",
             "saida_gretl.txt", "sensibilidade.csv", "sobreposicoes.csv", "summary.json", "universo_amostra.csv", "trava_v11.json", "trava_v11_linhas.csv"]
out += [f"data/exports/mestrado_didatico_v11_1_20261004/{n}" for n in keep_base if (base / n).exists()]
out += ["data/audits/estimacao_v11_20261004/v11_1.log", "data/audits/estimacao_v11_20261004/LEIA_ME.md",
        "examples/prepare_didactic_panel_v11_1.json", "COMECE_AQUI.md", "ENTREGA_FINAL/ATUAL/LEIA_ME.md", "ENTREGA_FINAL/catalogo.json",
        "docs/pesquisa/VERSOES.md", "docs/pesquisa/LEIA_ME.md", "data/audits/README.md",
        "marketdata/services/formation_panel.py", "marketdata/services/estimation_preparation.py",
        "tests/test_formation_panel.py", "tests/test_v9_execute.py", "tests/test_estimation_common_dates.py"]
out = sorted(set(out))
missing = [o for o in out if not (ROOT / o).exists()]
(S / "commit_v11_1.txt").write_text("\n".join(o for o in out if o not in missing) + "\n", encoding="utf8")
print(len(out), "arquivos;", round(sum((ROOT / o).stat().st_size for o in out if o not in missing) / 1e6, 1), "MB; faltando:", missing)
print("acima de 3 MB, fora:", skipped)
