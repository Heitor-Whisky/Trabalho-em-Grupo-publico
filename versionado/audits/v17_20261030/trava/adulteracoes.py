"""Adulterações em cópia temporária de v16.2, contra a v16.1, com a configuração do controle positivo."""
import json, os, shutil, sys
from pathlib import Path
import polars as pl
sys.argv = ["x", "nada"]
ns = {}
exec(Path(os.environ["TEMP"], "claude", "trava_mestra", "controle.py").read_text("utf8"), ns)
config, lock, B, W = ns["config"], ns["lock"], ns["B"], ns["W"]
FILES = ["base_principal.parquet", "limites_winsorizacao.parquet", "limites_winsorizacao_w25.parquet", "dicionario.parquet", "sensibilidade.parquet", "estado_empresa_data.parquet"]
T = W / "adulteradas"
shutil.rmtree(T, ignore_errors=True)
def copy(name):
    d = T / name; d.mkdir(parents=True)
    for f in FILES: shutil.copy2(B / f, d / f)
    return d
R, F = "BR_CVM_005258", pl.datetime(2016, 6, 30, time_unit="ms")
def at(company, date): return (pl.col("company_id") == company) & (pl.col("formation_date").dt.strftime("%Y-%m-%d") == date)
def cell(d, col, expr, company="BR_CVM_005258", date="2016-06-30"):
    b = pl.read_parquet(d / "base_principal.parquet")
    b.with_columns(pl.when(at(company, date)).then(expr).otherwise(pl.col(col)).cast(b.schema[col]).alias(col)).write_parquet(d / "base_principal.parquet")
def t_winsor(d): cell(d, "roa_pct_winsor", pl.col("roa_pct_winsor") * 1.01, "BR_CVM_001520" if False else R, "2016-12-31")
def t_tipo(d):
    b = pl.read_parquet(d / "base_principal.parquet"); b.with_columns(pl.col("filing_version").cast(pl.Int32)).write_parquet(d / "base_principal.parquet")
def t_linha(d):
    b = pl.read_parquet(d / "base_principal.parquet")
    x = b.filter(at(R, "2016-12-31")).with_columns(pl.datetime(2016, 12, 30, time_unit="ms").alias("formation_date"))
    pl.concat([b, x]).write_parquet(d / "base_principal.parquet")
def t_celula_mesma_linha(d): cell(d, "assets", pl.col("assets") * 1.001)
def t_magnitude(d): cell(d, "net_income_total_ttm", pl.col("net_income_total_ttm") * 2)
def t_cenario(d):
    s = pl.read_parquet(d / "sensibilidade.parquet"); s.with_columns(pl.when(pl.col("scenario") == "main").then(pl.col("observations") + 100).otherwise(pl.col("observations")).alias("observations")).write_parquet(d / "sensibilidade.parquet")
def t_cenario_novo(d):
    s = pl.read_parquet(d / "sensibilidade.parquet"); pl.concat([s, s.head(1).with_columns(pl.lit("cenario_oculto").alias("scenario"))]).write_parquet(d / "sensibilidade.parquet")
def t_limite_e_copia(d):
    "o limite superior do ROA numa data sem causa e a cópia movidos juntos: o recálculo passa, o limite não"
    l = pl.read_parquet(d / "limites_winsorizacao.parquet")
    b = pl.read_parquet(d / "base_principal.parquet")
    k = (pl.col("variable") == "roa_pct") & (pl.col("signal_date") == "2020-06-30")
    hi = l.filter(k)["upper"][0]
    l.with_columns(pl.when(k).then(pl.col("upper") * 0.9).otherwise(pl.col("upper")).alias("upper")).write_parquet(d / "limites_winsorizacao.parquet")
    day = pl.col("signal_date").dt.strftime("%Y-%m-%d") == "2020-06-30"
    b.with_columns(pl.when(day & (pl.col("roa_pct_winsor") > hi * 0.9)).then(hi * 0.9).otherwise(pl.col("roa_pct_winsor")).alias("roa_pct_winsor")).write_parquet(d / "base_principal.parquet")
def t_dicionario(d):
    x = pl.read_parquet(d / "dicionario.parquet"); x.with_columns(pl.when(pl.col("variable") == "roa_pct").then(pl.lit("definição trocada")).otherwise(pl.col("definition")).alias("definition")).write_parquet(d / "dicionario.parquet")
def t_historico(d): cell(d, "company_rows_main", pl.col("company_rows_main") + 1)
out = {}
for name, f in [("winsor_mudado", t_winsor), ("tipo_trocado", t_tipo), ("linha_a_mais", t_linha), ("coluna_sem_causa_em_linha_com_causa", t_celula_mesma_linha), ("magnitude_acima_do_limite", t_magnitude),
                ("contagem_cenario", t_cenario), ("cenario_nao_declarado", t_cenario_novo), ("limite_e_copia_juntos", t_limite_e_copia), ("dicionario_alterado", t_dicionario), ("historico_mudado", t_historico)]:
    d = copy(name); f(d)
    r = lock(config("adult_" + name, b=str(d)))
    j = json.loads((W / ("adult_" + name) / "trava_mestra.json").read_text("utf8"))
    print(name, "| exit", r.returncode, "| tudo_ok", j["tudo_ok"], "|", {c["checagem"]: c["situacao"] for c in j["checagens"] if c["situacao"] != "ok"},
          "|", {k: v for c in j["checagens"] if c["checagem"] == "celulas" for k, v in c.items() if k in ("total", "por_situacao")})
    shutil.rmtree(d)
shutil.rmtree(T, ignore_errors=True)
